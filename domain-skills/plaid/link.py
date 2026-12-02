"""link — connect a real bank to the token store via Plaid Hosted Link.

Hosted Link (Plaid-hosted) is used instead of an embedded local Link widget
on purpose:

  • No HTTPS / self-signed-cert setup. An embedded widget that needs OAuth
    would require a registered https redirect URI; Hosted Link does not.
  • OAuth banks (Chase, Wells Fargo, Capital One, Bank of America, ...) work
    natively — the bank's OAuth redirect goes to Plaid, not to a localhost
    URL you would otherwise have to register in the Plaid dashboard.

You open one URL, log in to your bank on the bank's own site, and we poll
Plaid for the result. Bank credentials are entered on the bank's site and
are never seen here.

Flow:
    create_hosted_link(env, profile)  -> {hosted_link_url, link_token, ...}
    # user opens hosted_link_url, logs in, finishes
    poll_link(link_token, env)        -> {public_token, ...}  once finished
    complete_link(public_token, ...)  -> exchange + save to the token store

link_bank() runs all three in one call. relink() handles a broken Item
(ITEM_LOGIN_REQUIRED) via Link update mode. complete_link() also accepts a
public_token minted by sandbox_public_token_create, so sandbox tests reuse
the exact same save path as production.

Link-token product profiles — keep the *required* product set minimal so
Link shows the widest set of institutions; everything else is consented via
additional_consented_products and called opportunistically afterwards:

    all    products=[transactions]  consented=[investments, liabilities]
    bank   products=[transactions]  consented=[liabilities]
    invest products=[investments]   consented=[transactions]   (brokerages)
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import plaid_api
import tokens

LINK_PROFILES = {
    "all": (["transactions"], ["investments", "liabilities"]),
    "bank": (["transactions"], ["liabilities"]),
    "invest": (["investments"], ["transactions"]),
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _pending_path() -> Path:
    return tokens.store_dir() / "pending_link.json"


def create_hosted_link(env: str = "production", profile: str = "all", *,
                       redirect_uri: Optional[str] = None,
                       url_lifetime_seconds: int = 7200) -> dict:
    """Create a Hosted Link token. Returns the hosted_link_url to open in a
    browser. The pending link_token is stashed so poll_link can find it.

    url_lifetime_seconds sets how long the URL stays openable — default 2h,
    so a user who steps away part-way through linking a bank does not have
    to start over."""
    if profile not in LINK_PROFILES:
        raise ValueError(f"profile must be one of {list(LINK_PROFILES)}")
    products, additional = LINK_PROFILES[profile]
    client = plaid_api.PlaidClient(env)
    resp = client.link_token_create(
        products=products, additional_consented_products=additional,
        client_user_id=tokens.client_user_id(),
        client_name="data-harness finance",
        hosted_link={"url_lifetime_seconds": url_lifetime_seconds},
        redirect_uri=redirect_uri)
    pending = {
        "link_token": resp.get("link_token", ""),
        "hosted_link_url": resp.get("hosted_link_url", ""),
        "environment": env, "profile": profile,
        "products": products + additional,
        "expiration": resp.get("expiration", ""),
        "created_utc": _now(),
    }
    _pending_path().write_text(json.dumps(pending, indent=2))
    if not pending["hosted_link_url"]:
        raise plaid_api.PlaidError(0, {
            "error_code": "NO_HOSTED_LINK_URL",
            "error_message": "link/token/create returned no hosted_link_url — "
                             "confirm Hosted Link is enabled for this Plaid account.",
        })
    return pending


def _extract_public_token(link_get_resp: dict) -> Optional[dict]:
    """Dig the public_token out of a /link/token/get response. Hosted Link
    results arrive under link_sessions[].results.item_add_results[]."""
    for session in link_get_resp.get("link_sessions") or []:
        results = session.get("results") or {}
        for r in results.get("item_add_results") or []:
            pt = r.get("public_token")
            if pt:
                inst = r.get("institution") or {}
                return {
                    "public_token": pt,
                    "institution_id": inst.get("institution_id", "") or r.get("institution_id", ""),
                    "institution_name": inst.get("name", ""),
                    "accounts": r.get("accounts") or [],
                }
    return None


def poll_link(link_token: str, env: str = "production", *,
              timeout: float = 600, interval: float = 4) -> Optional[dict]:
    """Poll /link/token/get until the user finishes Hosted Link. Returns the
    public_token payload, or None on timeout (safe to call again)."""
    client = plaid_api.PlaidClient(env)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            found = _extract_public_token(client.link_token_get(link_token))
        except plaid_api.PlaidError:
            found = None
        if found:
            return found
        time.sleep(interval)
    return None


def complete_link(public_token: str, env: str, *, nickname: str,
                  category: str = "personal", products: Optional[list] = None) -> dict:
    """Exchange a public_token for an access_token and save the Item to the
    token store. Works for Hosted Link and for sandbox_public_token_create."""
    client = plaid_api.PlaidClient(env)
    ex = client.item_public_token_exchange(public_token)
    access_token, item_id = ex["access_token"], ex["item_id"]

    institution_id, institution_name = "", ""
    try:
        institution_id = client.item_get(access_token).get("item", {}).get("institution_id", "") or ""
    except plaid_api.PlaidError:
        pass
    if institution_id:
        try:
            institution_name = (client.institutions_get_by_id(institution_id)
                                .get("institution", {}).get("name", ""))
        except plaid_api.PlaidError:
            pass
    accts = []
    try:
        accts = client.accounts_get(access_token).get("accounts", [])
    except plaid_api.PlaidError:
        pass

    item = {
        "item_id": item_id, "access_token": access_token, "environment": env,
        "institution_id": institution_id, "institution_name": institution_name,
        "nickname": nickname or institution_name or item_id,
        "category": category if category in ("personal", "business") else "personal",
        "products": products or [], "linked_at": _now(), "transactions_cursor": "",
        "accounts": [{"account_id": a.get("account_id", ""), "name": a.get("name", ""),
                      "mask": a.get("mask", ""), "type": a.get("type", ""),
                      "subtype": a.get("subtype", "")} for a in accts],
    }
    tokens.add_item(item)
    return {
        "status": "linked", "item_id": item_id, "environment": env,
        "institution_name": institution_name, "nickname": item["nickname"],
        "category": item["category"], "n_accounts": len(accts),
        "accounts": [a["name"] for a in item["accounts"]],
    }


def link_bank(nickname: str, *, category: str = "personal", profile: str = "all",
              env: str = "production", timeout: float = 600) -> dict:
    """One-call link: create the Hosted Link URL, print it, wait for the user
    to finish, then exchange and save. Returns the saved Item summary."""
    pending = create_hosted_link(env=env, profile=profile)
    print("Open this URL, sign in to your bank, and finish — then I'll detect it:")
    print("  " + pending["hosted_link_url"])
    found = poll_link(pending["link_token"], env=env, timeout=timeout)
    if not found:
        return {"status": "timeout", "hosted_link_url": pending["hosted_link_url"],
                "link_token": pending["link_token"], "environment": env,
                "note": "user did not finish in time — poll_link() again with this link_token"}
    res = complete_link(found["public_token"], env, nickname=nickname,
                        category=category, products=pending["products"])
    return res


def relink(item_id: str, env: Optional[str] = None) -> dict:
    """Repair a broken Item (ITEM_LOGIN_REQUIRED) via Link update mode.
    Returns a hosted_link_url to open; the access_token stays the same."""
    item = tokens.get_item(item_id)
    if not item:
        raise ValueError(f"no Item with item_id={item_id} in the token store")
    env = env or item.get("environment", "production")
    client = plaid_api.PlaidClient(env)
    resp = client.link_token_create(
        products=[], client_user_id=tokens.client_user_id(),
        client_name="data-harness finance", hosted_link={},
        access_token=item["access_token"])
    pending = {"link_token": resp.get("link_token", ""),
               "hosted_link_url": resp.get("hosted_link_url", ""),
               "environment": env, "mode": "update", "item_id": item_id,
               "created_utc": _now()}
    _pending_path().write_text(json.dumps(pending, indent=2))
    return pending


if __name__ == "__main__":
    import sys as _sys
    args = _sys.argv[1:]
    nickname = args[0] if args else "My Bank"
    category = args[1] if len(args) > 1 else "personal"
    profile = args[2] if len(args) > 2 else "all"
    print(json.dumps(link_bank(nickname, category=category, profile=profile), indent=2))
