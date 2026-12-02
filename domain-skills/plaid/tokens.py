"""tokens — the linked-Item store for the `plaid` finance domain.

A Plaid access_token grants ongoing read access to a real bank account. It
is a secret, it is per-user, and it is minted dynamically when you link a
bank — so it cannot live in the shared (committable) domain-skills/ tree and
it cannot be pre-set in `.env`. It lives here instead:

    $DH_SCRATCH_DIR/plaid/items.json        (default ~/.data-harness/plaid/)

That path is outside the repo, never committed, and chmod 0600. `.env` holds
the three app credentials another user swaps; this store holds the banks
*they* link. The split is what keeps the domain genuinely shareable.

Item record schema (one per linked institution):
    item_id              Plaid Item id (stable, the primary key here)
    access_token         secret — Plaid API credential for this Item
    environment          "sandbox" | "production"
    institution_id       Plaid institution id, e.g. "ins_109508"
    institution_name     human name, e.g. "Chase"
    nickname             user label, e.g. "Chase Business Checking"
    category             "personal" | "business"  — for splitting questions
    products             products consented at link time
    linked_at            ISO-8601 UTC
    last_refreshed       ISO-8601 UTC (set by finance.refresh)
    transactions_cursor  /transactions/sync cursor (advances each sync)
    accounts             [{account_id, name, mask, type, subtype}] snapshot
"""
from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def store_dir() -> Path:
    """$DH_SCRATCH_DIR/plaid (default ~/.data-harness/plaid), created 0700."""
    root = Path(os.environ.get("DH_SCRATCH_DIR", "~/.data-harness")).expanduser()
    d = root / "plaid"
    d.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(d, 0o700)
    except OSError:
        pass
    return d


def _items_path() -> Path:
    return store_dir() / "items.json"


def load_items(environment: Optional[str] = None) -> list:
    """All linked Items, optionally filtered to one environment."""
    p = _items_path()
    if not p.is_file():
        return []
    try:
        data = json.loads(p.read_text() or "{}")
    except json.JSONDecodeError:
        return []
    items = data.get("items", []) if isinstance(data, dict) else (data or [])
    if environment:
        items = [i for i in items if i.get("environment") == environment]
    return items


def save_items(items: list) -> None:
    """Persist the whole Item list, 0600."""
    p = _items_path()
    p.write_text(json.dumps({"items": items, "updated_utc": _now()}, indent=2))
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass


def add_item(item: dict) -> list:
    """Upsert by item_id (re-linking the same bank replaces the old record)."""
    item.setdefault("linked_at", _now())
    items = [i for i in load_items() if i.get("item_id") != item.get("item_id")]
    items.append(item)
    save_items(items)
    return items


def remove_item(item_id: str) -> list:
    items = [i for i in load_items() if i.get("item_id") != item_id]
    save_items(items)
    return items


def get_item(item_id: str) -> Optional[dict]:
    return next((i for i in load_items() if i.get("item_id") == item_id), None)


def update_item(item_id: str, **fields) -> None:
    """Patch fields on one Item (e.g. transactions_cursor, last_refreshed)."""
    items = load_items()
    for i in items:
        if i.get("item_id") == item_id:
            i.update(fields)
    save_items(items)


def client_user_id() -> str:
    """A stable per-install user id for Plaid link tokens. Created once."""
    p = store_dir() / "profile.json"
    if p.is_file():
        try:
            cuid = json.loads(p.read_text()).get("client_user_id")
            if cuid:
                return cuid
        except json.JSONDecodeError:
            pass
    cuid = "dh-" + uuid.uuid4().hex[:20]
    p.write_text(json.dumps({"client_user_id": cuid, "created_utc": _now()}, indent=2))
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass
    return cuid


def summary() -> dict:
    """Non-secret overview of the store — safe to print."""
    items = load_items()
    return {
        "store": str(_items_path()),
        "n_items": len(items),
        "items": [
            {"nickname": i.get("nickname", ""),
             "institution": i.get("institution_name", ""),
             "category": i.get("category", ""),
             "environment": i.get("environment", ""),
             "n_accounts": len(i.get("accounts", [])),
             "linked_at": i.get("linked_at", "")}
            for i in items
        ],
    }


if __name__ == "__main__":
    print(json.dumps(summary(), indent=2))
