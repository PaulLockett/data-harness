"""finance — the live runtime for the `plaid` finance domain.

Drives plaid_api + tokens + skill.normalize_* to pull real data for every
linked Item and shape it for questions. Flow at question time:

    refresh(env)          hit Plaid for every linked Item, normalize, cache
    snapshot(env)         net-worth + per-category + per-institution rollup
    transactions_df(env)  Polars frame of every transaction (query with SQL)
    accounts_df(env) / holdings_df(env)

env defaults to PLAID_ENV from .env — `production` for real questions,
`sandbox` for testing. The on-disk cache lets follow-up questions in a
session skip Plaid entirely: refresh() once, then read the cache as often
as you like.

    cache: $DH_SCRATCH_DIR/plaid/cache/cache_<env>.json

Analysis is done in SQL on top of these frames via the harness `query()`
helper, e.g.:

    import finance
    finance.refresh("production")
    tx = finance.transactions_df("production")
    query("SELECT category_primary, ROUND(SUM(amount),2) spent "
          "FROM tx WHERE amount > 0 GROUP BY 1 ORDER BY 2 DESC", tx=tx)

Sign reminder (Plaid convention, enforced nowhere but here): a transaction
`amount` is POSITIVE when money LEAVES the account (spending) and NEGATIVE
when money comes IN (income, refunds).
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import plaid_api
import tokens
import skill

# Optional-product error codes that just mean "this institution doesn't offer
# this product" — expected, not a failure. Skipped silently per Item.
_SOFT_PRODUCT_ERRORS = {
    "PRODUCTS_NOT_SUPPORTED", "NO_INVESTMENT_ACCOUNTS", "NO_LIABILITY_ACCOUNTS",
    "NO_AUTH_ACCOUNTS", "NO_ACCOUNTS",
}
# Error codes that mean the bank connection is broken and must be re-linked.
_RELINK_CODES = {
    "ITEM_LOGIN_REQUIRED": "re-link this bank — its login expired (link.relink)",
    "PENDING_EXPIRATION": "re-link this bank soon — access is expiring (link.relink)",
    "ITEM_LOCKED": "re-link this bank — the account is locked at the institution",
    "INSUFFICIENT_CREDENTIALS": "re-link this bank — credentials changed",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _resolve_env(env: Optional[str]) -> str:
    return (env or plaid_api.load_config().get("PLAID_ENV") or "sandbox").strip().lower()


def _cache_dir() -> Path:
    d = tokens.store_dir() / "cache"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _cache_path(env: str) -> Path:
    return _cache_dir() / f"cache_{env}.json"


def load_cache(env: Optional[str] = None) -> Optional[dict]:
    env = _resolve_env(env)
    p = _cache_path(env)
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text())
    except json.JSONDecodeError:
        return None


def _items_for(env: str) -> list:
    """Linked Items for this environment. Also honors a single ad-hoc Item
    set directly in .env as PLAID_ACCESS_TOKEN — handy for one-account setups
    that skip the link flow."""
    items = list(tokens.load_items(environment=env))
    cfg = plaid_api.load_config()
    adhoc = cfg.get("PLAID_ACCESS_TOKEN")
    if adhoc and not any(i.get("access_token") == adhoc for i in items):
        items.append({
            "item_id": "env-access-token", "access_token": adhoc, "environment": env,
            "institution_id": "", "institution_name": cfg.get("PLAID_INSTITUTION_NAME", ".env"),
            "nickname": cfg.get("PLAID_NICKNAME", "env-access-token"),
            "category": cfg.get("PLAID_CATEGORY", "personal"),
        })
    return items


def _item_error(item: dict, e: "plaid_api.PlaidError", product: str = "core") -> dict:
    return {
        "item_id": item.get("item_id", ""),
        "nickname": item.get("nickname", ""),
        "institution_name": item.get("institution_name", ""),
        "product": product,
        "error_type": e.error_type,
        "error_code": e.error_code,
        "error_message": e.error_message,
        "action": _RELINK_CODES.get(e.error_code, "investigate — see error_message"),
    }


def refresh(env: Optional[str] = None, *, verbose: bool = True) -> dict:
    """Pull fresh data for every linked Item, normalize, and write the cache.
    One Item failing (e.g. ITEM_LOGIN_REQUIRED) does not stop the others —
    failures land in the returned `errors` list with a recommended action."""
    env = _resolve_env(env)
    items = _items_for(env)
    if not items:
        return {"environment": env, "n_items": 0, "n_accounts": 0,
                "error": f"no linked Items for env={env} — link a bank first "
                         f"(link.link_bank or link.create_hosted_link)",
                "cache": str(_cache_path(env))}

    client = plaid_api.PlaidClient(env)
    accounts, transactions, holdings = [], [], []
    liabilities = {"credit": [], "student": [], "mortgage": []}
    recurring = {"inflow_streams": [], "outflow_streams": []}
    errors, items_meta = [], []
    saved = tokens.load_items()  # full list — modify matching Items, save back

    for item in items:
        tok = item.get("access_token", "")
        iid = item.get("item_id", "")
        nick = item.get("nickname", "")
        cat = item.get("category", "personal")
        inst = item.get("institution_name", "")
        if verbose:
            print(f"  refresh: {nick or inst or iid} ...")
        meta = {"item_id": iid, "nickname": nick, "institution_name": inst,
                "category": cat, "ok": False, "n_accounts": 0, "n_transactions": 0}

        try:
            bal = client.accounts_balance_get(tok)
        except plaid_api.PlaidError as e:
            errors.append(_item_error(item, e))
            items_meta.append(meta)
            continue

        accts = skill.normalize_accounts(
            bal.get("accounts"), item_id=iid, institution_id=item.get("institution_id", ""),
            institution_name=inst, category=cat, nickname=nick)
        id2meta = {a["account_id"]: (a.get("category", cat), a.get("nickname", nick),
                                     a.get("institution_name", inst)) for a in accts}

        # transactions — full sync (cursor=None); cursor stored for future incremental use
        try:
            sync = client.transactions_sync(tok, cursor=None)
            txns = skill.normalize_transactions(sync.get("added"), item_id=iid)
            for t in txns:
                c, n, ins = id2meta.get(t["account_id"], (cat, nick, inst))
                t["category"], t["nickname"], t["institution_name"] = c, n, ins
            for it in saved:
                if it.get("item_id") == iid:
                    it["transactions_cursor"] = sync.get("next_cursor", "")
        except plaid_api.PlaidError as e:
            txns = []
            errors.append(_item_error(item, e, "transactions"))

        def _optional(label, call):
            try:
                return call(), None
            except plaid_api.PlaidError as e:
                if e.error_code not in _SOFT_PRODUCT_ERRORS:
                    errors.append(_item_error(item, e, label))
                return None, e

        liab_resp, _ = _optional("liabilities", lambda: client.liabilities_get(tok))
        liab = skill.normalize_liabilities((liab_resp or {}).get("liabilities"))
        hold_resp, _ = _optional("investments", lambda: client.investments_holdings_get(tok))
        holds = skill.normalize_holdings(hold_resp or {})
        for h in holds:
            c, n, ins = id2meta.get(h["account_id"], (cat, nick, inst))
            h["category"], h["nickname"], h["institution_name"] = c, n, ins
        rec_resp, _ = _optional("recurring", lambda: client.transactions_recurring_get(tok))
        rec = skill.normalize_recurring(rec_resp or {})

        accounts += accts
        transactions += txns
        holdings += holds
        for k in liabilities:
            liabilities[k] += liab.get(k, [])
        for k in recurring:
            recurring[k] += rec.get(k, [])
        meta.update(ok=True, n_accounts=len(accts), n_transactions=len(txns))
        items_meta.append(meta)

        for it in saved:
            if it.get("item_id") == iid:
                it["last_refreshed"] = _now()
                it["accounts"] = [{"account_id": a["account_id"], "name": a["name"],
                                   "mask": a["mask"], "type": a["type"],
                                   "subtype": a["subtype"]} for a in accts]

    tokens.save_items(saved)
    cache = {
        "environment": env, "refreshed_utc": _now(),
        "accounts": accounts, "transactions": transactions, "holdings": holdings,
        "liabilities": liabilities, "recurring": recurring,
        "items_meta": items_meta, "errors": errors,
    }
    _cache_path(env).write_text(json.dumps(cache, indent=2, default=str))
    return {
        "environment": env, "refreshed_utc": cache["refreshed_utc"],
        "n_items": len(items), "n_items_ok": sum(1 for m in items_meta if m["ok"]),
        "n_accounts": len(accounts), "n_transactions": len(transactions),
        "n_holdings": len(holdings),
        "n_liabilities": sum(len(v) for v in liabilities.values()),
        "n_recurring": sum(len(v) for v in recurring.values()),
        "errors": errors, "cache": str(_cache_path(env)),
    }


def snapshot(env: Optional[str] = None, *, refresh_first: bool = False) -> dict:
    """Net-worth snapshot across every linked Item, split by personal/business
    and by institution. Reads the cache; pass refresh_first=True to pull fresh."""
    env = _resolve_env(env)
    if refresh_first or load_cache(env) is None:
        refresh(env, verbose=False)
    cache = load_cache(env) or {}
    accounts = cache.get("accounts", [])
    snap = skill.build_snapshot(accounts)
    keys = ("net_worth", "total_assets", "total_liabilities", "total_cash",
            "total_investment_value", "total_credit_balance", "total_loan_balance",
            "currency", "n_accounts")
    out = {
        "environment": env,
        "as_of_utc": cache.get("refreshed_utc", ""),
        **{k: snap[k] for k in keys},
        "n_items": len({a.get("item_id", "") for a in accounts}),
        "n_transactions": len(cache.get("transactions", [])),
        "by_category": {},
        "by_institution": [],
        "accounts": accounts,
        "errors": cache.get("errors", []),
    }
    for cat in ("personal", "business"):
        subset = [a for a in accounts if a.get("category") == cat]
        if subset:
            s = skill.build_snapshot(subset)
            out["by_category"][cat] = {k: s[k] for k in keys if k != "currency"}
    by_item: dict = {}
    for a in accounts:
        by_item.setdefault(a.get("item_id", ""), []).append(a)
    for accts in by_item.values():
        s = skill.build_snapshot(accts)
        out["by_institution"].append({
            "nickname": accts[0].get("nickname", ""),
            "institution_name": accts[0].get("institution_name", ""),
            "category": accts[0].get("category", ""),
            "net_worth": s["net_worth"], "total_assets": s["total_assets"],
            "total_liabilities": s["total_liabilities"], "n_accounts": s["n_accounts"],
        })
    return out


def _df(rows: list):
    import polars as pl
    return pl.DataFrame(rows) if rows else pl.DataFrame()


def transactions_df(env: Optional[str] = None):
    """Every transaction as a Polars DataFrame — the frame to run SQL against."""
    return _df((load_cache(env) or {}).get("transactions", []))


def accounts_df(env: Optional[str] = None):
    return _df((load_cache(env) or {}).get("accounts", []))


def holdings_df(env: Optional[str] = None):
    return _df((load_cache(env) or {}).get("holdings", []))


def status(env: Optional[str] = None) -> dict:
    """Non-secret overview — linked Items, cache freshness, outstanding errors."""
    env = _resolve_env(env)
    cache = load_cache(env) or {}
    return {
        "environment": env,
        "linked_items": [
            {"nickname": i.get("nickname", ""), "institution": i.get("institution_name", ""),
             "category": i.get("category", ""), "n_accounts": len(i.get("accounts", [])),
             "last_refreshed": i.get("last_refreshed", "never")}
            for i in tokens.load_items(environment=env)
        ],
        "cache_refreshed_utc": cache.get("refreshed_utc", "never"),
        "cached_accounts": len(cache.get("accounts", [])),
        "cached_transactions": len(cache.get("transactions", [])),
        "errors": cache.get("errors", []),
    }


if __name__ == "__main__":
    print(json.dumps(status(), indent=2))
