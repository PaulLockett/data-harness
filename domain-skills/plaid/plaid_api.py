"""plaid_api — minimal Plaid REST client for the data-harness `plaid` finance domain.

No SDK, no new dependencies: Plaid is a plain JSON-over-HTTPS API and httpx
(already a harness dependency) covers it. This keeps the domain generalized —
another user only edits `.env`, nothing is pinned to an SDK version.

Credentials come from a `.env` file. By default it is the first `.env` found
walking up from this file that defines PLAID_CLIENT_ID, so a `.env` in a
parent folder is picked up automatically and the data-harness's own `.env`
(no Plaid keys) is skipped. Override with PLAID_ENV_FILE.

Environments: `sandbox` (fake data, free, instant) and `production` (real
data). Plaid retired `development`. The client_id is shared across
environments; only the secret differs, so the secret is resolved per
environment — PLAID_SANDBOX_SECRET / PLAID_PRODUCTION_SECRET (either naming
order works) with a fall-back to the generic PLAID_SECRET.

Nothing here is logged with secrets in it; `_post` never prints the body.
"""
from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Optional

import httpx

PLAID_API_VERSION = "2020-09-14"          # current stable Plaid-Version header
_HOSTS = {
    "sandbox": "https://sandbox.plaid.com",
    "production": "https://production.plaid.com",
}


# ── .env handling ────────────────────────────────────────────────────────────

def _parse_env_file(path: Path) -> dict:
    """Tiny .env parser — KEY=VALUE, optional `export` prefix, # comments,
    optional surrounding quotes. No dependency on python-dotenv."""
    out: dict = {}
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):]
        if "=" not in line:
            continue
        key, _, val = line.partition("=")
        key, val = key.strip(), val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        out[key] = val
    return out


def find_env_file() -> Optional[Path]:
    """Locate the .env carrying Plaid keys: PLAID_ENV_FILE, else the nearest
    ancestor `.env` that defines PLAID_CLIENT_ID."""
    override = os.environ.get("PLAID_ENV_FILE")
    if override:
        p = Path(override).expanduser()
        if p.is_file():
            return p
    here = Path(__file__).resolve()
    for parent in [here.parent, *here.parents]:
        cand = parent / ".env"
        if cand.is_file():
            try:
                if "PLAID_CLIENT_ID" in _parse_env_file(cand):
                    return cand
            except Exception:
                pass
    return None


_CONFIG: Optional[dict] = None


def load_config(*, reload: bool = False) -> dict:
    """Plaid config: the .env file overlaid by any PLAID_* / SIGNAL_* process
    env vars (so CI or a shell export can override the file). Cached."""
    global _CONFIG
    if _CONFIG is not None and not reload:
        return _CONFIG
    merged: dict = {}
    envf = find_env_file()
    if envf:
        merged.update(_parse_env_file(envf))
    for k, v in os.environ.items():
        if k.startswith("PLAID_") or k.startswith("SIGNAL_"):
            merged[k] = v
    merged["_env_file"] = str(envf) if envf else ""
    _CONFIG = merged
    return merged


# ── errors ───────────────────────────────────────────────────────────────────

class PlaidError(RuntimeError):
    """A Plaid API error. Plaid returns errors as JSON (even on HTTP 400),
    carrying a stable error_code worth branching on — e.g. PRODUCT_NOT_READY,
    ITEM_LOGIN_REQUIRED, PRODUCTS_NOT_SUPPORTED, NO_INVESTMENT_ACCOUNTS."""

    def __init__(self, status: int, body: Optional[dict]):
        body = body or {}
        self.status = status
        self.error_type = body.get("error_type", "")
        self.error_code = body.get("error_code", "")
        self.error_message = body.get("error_message", "")
        self.request_id = body.get("request_id", "")
        super().__init__(
            f"[HTTP {status}] {self.error_type or '?'}/{self.error_code or '?'}: "
            f"{self.error_message or '(no message)'}"
        )


def _secret_for(env: str, cfg: dict) -> str:
    """Resolve the per-environment secret, with a generic fall-back."""
    candidates = {
        "sandbox": ("PLAID_SANDBOX_SECRET", "PLAID_SECRET_SANDBOX"),
        "production": ("PLAID_PRODUCTION_SECRET", "PLAID_SECRET_PRODUCTION"),
    }.get(env, ())
    for name in candidates:
        if cfg.get(name):
            return cfg[name]
    return cfg.get("PLAID_SECRET", "")


# ── client ───────────────────────────────────────────────────────────────────

class PlaidClient:
    """One client = one environment. Construct PlaidClient("sandbox") or
    PlaidClient("production"); env defaults to PLAID_ENV from `.env`."""

    def __init__(self, env: Optional[str] = None, *, timeout: float = 60.0):
        cfg = load_config()
        self.env = (env or cfg.get("PLAID_ENV") or "sandbox").strip().lower()
        if self.env not in _HOSTS:
            raise ValueError(f"PLAID_ENV must be sandbox|production, got {self.env!r}")
        self.host = _HOSTS[self.env]
        self.timeout = timeout
        self.client_id = (cfg.get("PLAID_CLIENT_ID") or "").strip()
        self.secret = (_secret_for(self.env, cfg) or "").strip()
        self.country_codes = [
            c.strip() for c in (cfg.get("PLAID_COUNTRY_CODES") or "US").split(",") if c.strip()
        ]
        self.cfg = cfg
        if not self.client_id or not self.secret:
            where = cfg.get("_env_file") or "no .env with PLAID_CLIENT_ID found"
            raise PlaidError(0, {
                "error_type": "CONFIG",
                "error_code": "MISSING_CREDENTIALS",
                "error_message": (
                    f"PLAID_CLIENT_ID and the {self.env} secret must both be set. "
                    f"Checked: {where}. For sandbox, set PLAID_SANDBOX_SECRET."
                ),
            })

    # ── transport ──
    def _post(self, path: str, payload: dict) -> dict:
        body = {"client_id": self.client_id, "secret": self.secret, **payload}
        headers = {"Content-Type": "application/json", "Plaid-Version": PLAID_API_VERSION}
        resp = httpx.post(self.host + path, json=body, headers=headers, timeout=self.timeout)
        try:
            data = resp.json()
        except Exception:
            raise PlaidError(resp.status_code, {"error_message": (resp.text or "")[:500]})
        if resp.status_code >= 400 or (isinstance(data, dict) and data.get("error_code")):
            raise PlaidError(resp.status_code, data if isinstance(data, dict) else None)
        return data

    # ── Link / token lifecycle ──
    def link_token_create(self, *, products, client_user_id: str,
                          client_name: str = "data-harness finance",
                          additional_consented_products=None, redirect_uri=None,
                          access_token: Optional[str] = None, hosted_link=None,
                          webhook: Optional[str] = None) -> dict:
        """Create a link_token. Pass `hosted_link={}` for Plaid Hosted Link.
        Pass `access_token` for update mode (re-auth a broken Item)."""
        payload: dict = {
            "user": {"client_user_id": client_user_id},
            "client_name": client_name,
            "language": "en",
            "country_codes": self.country_codes,
            "products": list(products),
        }
        if additional_consented_products:
            payload["additional_consented_products"] = list(additional_consented_products)
        if redirect_uri:
            payload["redirect_uri"] = redirect_uri
        if webhook:
            payload["webhook"] = webhook
        if hosted_link is not None:
            payload["hosted_link"] = hosted_link
        if access_token:  # update mode — products must not be sent
            payload["access_token"] = access_token
            payload.pop("products", None)
            payload.pop("additional_consented_products", None)
        return self._post("/link/token/create", payload)

    def link_token_get(self, link_token: str) -> dict:
        """Poll a link_token — for Hosted Link, this is how the public_token
        is retrieved once the user finishes (link_sessions[].results)."""
        return self._post("/link/token/get", {"link_token": link_token})

    def item_public_token_exchange(self, public_token: str) -> dict:
        """Exchange a Link public_token for a permanent access_token + item_id."""
        return self._post("/item/public_token/exchange", {"public_token": public_token})

    def sandbox_public_token_create(self, institution_id: str, initial_products,
                                    options: Optional[dict] = None) -> dict:
        """Sandbox-only: mint a public_token with no Link UI. The institution
        must support every product in initial_products."""
        if self.env != "sandbox":
            raise ValueError("sandbox_public_token_create is sandbox-only")
        payload: dict = {"institution_id": institution_id,
                         "initial_products": list(initial_products)}
        if options:
            payload["options"] = options
        return self._post("/sandbox/public_token/create", payload)

    # ── Item / institution ──
    def item_get(self, access_token: str) -> dict:
        return self._post("/item/get", {"access_token": access_token})

    def item_remove(self, access_token: str) -> dict:
        """Unlink an Item — invalidates the access_token, stops billing."""
        return self._post("/item/remove", {"access_token": access_token})

    def institutions_get_by_id(self, institution_id: str) -> dict:
        return self._post("/institutions/get_by_id", {
            "institution_id": institution_id,
            "country_codes": self.country_codes,
            "options": {"include_optional_metadata": True},
        })

    # ── Accounts / balances ──
    def accounts_get(self, access_token: str) -> dict:
        """Accounts with cached balances."""
        return self._post("/accounts/get", {"access_token": access_token})

    def accounts_balance_get(self, access_token: str) -> dict:
        """Accounts with balances refreshed live from the institution."""
        return self._post("/accounts/balance/get", {"access_token": access_token})

    # ── Transactions ──
    def transactions_sync(self, access_token: str, *, cursor: Optional[str] = None,
                          count: int = 500, max_polls: int = 10,
                          poll_wait: float = 2.0) -> dict:
        """Full /transactions/sync loop. Aggregates every page into one
        {added, modified, removed, next_cursor}. Handles the Plaid quirk
        where, right after an Item is created, the initial transaction pull
        is still running and `next_cursor` comes back empty — in that case
        we wait and re-poll instead of treating it as 'done'."""
        added, modified, removed = [], [], []
        has_more, polls = True, 0
        while has_more:
            payload: dict = {"access_token": access_token, "count": count}
            if cursor:
                payload["cursor"] = cursor
            data = self._post("/transactions/sync", payload)
            next_cursor = data.get("next_cursor") or ""
            if not next_cursor:                       # initial pull not ready yet
                polls += 1
                if polls >= max_polls:
                    break
                time.sleep(poll_wait)
                continue
            added += data.get("added", [])
            modified += data.get("modified", [])
            removed += data.get("removed", [])
            cursor = next_cursor
            has_more = bool(data.get("has_more"))
        return {"added": added, "modified": modified, "removed": removed,
                "next_cursor": cursor or ""}

    def transactions_recurring_get(self, access_token: str, *, account_ids=None,
                                   max_polls: int = 6, poll_wait: float = 2.0) -> dict:
        """Recurring (subscriptions / paychecks). Retries PRODUCT_NOT_READY,
        which Plaid returns while it builds the recurring model."""
        payload: dict = {"access_token": access_token}
        if account_ids:
            payload["account_ids"] = list(account_ids)
        last: Optional[PlaidError] = None
        for _ in range(max_polls):
            try:
                return self._post("/transactions/recurring/get", payload)
            except PlaidError as e:
                if e.error_code == "PRODUCT_NOT_READY":
                    last = e
                    time.sleep(poll_wait)
                    continue
                raise
        if last:
            raise last
        return {}

    # ── Liabilities / investments ──
    def liabilities_get(self, access_token: str) -> dict:
        """Credit cards, student loans, mortgages."""
        return self._post("/liabilities/get", {"access_token": access_token})

    def investments_holdings_get(self, access_token: str) -> dict:
        """Brokerage / retirement holdings + the securities they reference."""
        return self._post("/investments/holdings/get", {"access_token": access_token})


def health() -> dict:
    """Config status — no network. Safe to print: secrets are reported as set/unset."""
    cfg = load_config()
    return {
        "env_file": cfg.get("_env_file") or "(none found)",
        "plaid_env": cfg.get("PLAID_ENV") or "(unset → sandbox)",
        "client_id_set": bool(cfg.get("PLAID_CLIENT_ID")),
        "production_secret_set": bool(_secret_for("production", cfg)),
        "sandbox_secret_set": bool(_secret_for("sandbox", cfg)),
        "country_codes": cfg.get("PLAID_COUNTRY_CODES") or "US",
        "products": cfg.get("PLAID_PRODUCTS") or "(unset)",
    }


if __name__ == "__main__":
    import json as _json
    print(_json.dumps(health(), indent=2))
