"""plaid — normalize captured Plaid API responses into one canonical finance snapshot.

Contract: run(inputs_dir: Path) -> dict. Hermetic — run() reads only the
captured JSON under inputs_dir and is stdlib-only (no network, no SDK), so
`dh check-skill` replays it forever without touching Plaid. The same
normalize_* / build_snapshot functions are reused live by finance.py, so the
shape `dh check-skill` validates is exactly the shape questions are answered
against.

Inputs (capture-time, see capture flow in SKILL.md):
    inputs/_provenance.json          capture metadata (environment, target)
    inputs/item.json                 {item, institution}  (item/get + institutions/get_by_id)
    inputs/accounts_balance.json     /accounts/balance/get response
    inputs/transactions_sync.json    aggregated /transactions/sync {added,modified,removed,next_cursor}
    inputs/liabilities.json          /liabilities/get response       (optional)
    inputs/investments_holdings.json /investments/holdings/get response (optional)
    inputs/recurring.json            /transactions/recurring/get response (optional)

TRAPS this normalization encodes (also in SKILL.md):
  • Transaction amount sign — Plaid uses POSITIVE = money OUT of the account
    (spending), NEGATIVE = money IN (income, refunds). Spending queries must
    filter amount > 0; income is amount < 0.
  • Balance sign by account type — for `depository`/`investment` the current
    balance is an ASSET; for `credit`/`loan` the current balance is the DEBT
    OWED (Plaid reports it as a positive number). build_snapshot() applies
    the right sign per type so net_worth is correct.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Optional

# Plaid's documented personal_finance_category PRIMARY taxonomy — 16 values.
# Externally citable: https://plaid.com/docs/api/products/transactions/
# (and the downloadable PFC taxonomy CSV linked there).
PFC_PRIMARY = [
    "INCOME", "TRANSFER_IN", "TRANSFER_OUT", "LOAN_PAYMENTS", "BANK_FEES",
    "ENTERTAINMENT", "FOOD_AND_DRINK", "GENERAL_MERCHANDISE", "HOME_IMPROVEMENT",
    "MEDICAL", "PERSONAL_CARE", "GENERAL_SERVICES", "GOVERNMENT_AND_NON_PROFIT",
    "TRANSPORTATION", "TRAVEL", "RENT_AND_UTILITIES",
]

# Plaid's documented account `type` enum.
# https://plaid.com/docs/api/accounts/#accounts-get-response-accounts-type
ACCOUNT_TYPES = ["depository", "credit", "loan", "investment", "brokerage", "other"]
_ASSET_TYPES = {"depository", "investment", "brokerage"}
_DEBT_TYPES = {"credit", "loan"}

_ISO4217 = re.compile(r"^[A-Z]{3}$")

# Stable column order for the transactions frame finance.py builds.
TXN_COLUMNS = [
    "transaction_id", "account_id", "date", "datetime", "name", "merchant_name",
    "amount", "iso_currency_code", "pending", "payment_channel",
    "category_primary", "category_detailed",
]


def _num(x: Any) -> Optional[float]:
    """Keep numbers, drop everything else (Plaid balances can be null)."""
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def _read(path: Path, default: Any) -> Any:
    p = Path(path)
    if not p.is_file():
        return default
    try:
        return json.loads(p.read_text())
    except Exception:
        return default


# ── normalizers (pure; reused live by finance.py) ────────────────────────────

def normalize_accounts(accounts, *, item_id: str = "", institution_id: str = "",
                       institution_name: str = "", category: str = "",
                       nickname: str = "") -> list:
    out = []
    for a in accounts or []:
        bal = a.get("balances") or {}
        out.append({
            "account_id": a.get("account_id", ""),
            "item_id": item_id,
            "institution_id": institution_id,
            "institution_name": institution_name,
            "nickname": nickname,
            "category": category,
            "name": a.get("name", ""),
            "official_name": a.get("official_name") or "",
            "mask": a.get("mask") or "",
            "type": a.get("type", ""),
            "subtype": a.get("subtype") or "",
            "balance_current": _num(bal.get("current")),
            "balance_available": _num(bal.get("available")),
            "balance_limit": _num(bal.get("limit")),
            "iso_currency_code": (bal.get("iso_currency_code")
                                  or bal.get("unofficial_currency_code") or ""),
        })
    return out


def normalize_transactions(txns, *, item_id: str = "", category: str = "") -> list:
    out = []
    for t in txns or []:
        pfc = t.get("personal_finance_category") or {}
        out.append({
            "transaction_id": t.get("transaction_id", ""),
            "account_id": t.get("account_id", ""),
            "date": t.get("date", ""),
            "datetime": t.get("datetime") or "",
            "name": t.get("name", ""),
            "merchant_name": t.get("merchant_name") or "",
            "amount": _num(t.get("amount")),
            "iso_currency_code": (t.get("iso_currency_code")
                                  or t.get("unofficial_currency_code") or ""),
            "pending": bool(t.get("pending", False)),
            "payment_channel": t.get("payment_channel") or "",
            "category_primary": pfc.get("primary") or "",
            "category_detailed": pfc.get("detailed") or "",
        })
    return out


def normalize_holdings(holdings_resp) -> list:
    """Join holdings to their securities so each row is self-describing."""
    holdings_resp = holdings_resp or {}
    secs = {s.get("security_id"): s for s in (holdings_resp.get("securities") or [])}
    out = []
    for h in holdings_resp.get("holdings") or []:
        s = secs.get(h.get("security_id"), {})
        out.append({
            "account_id": h.get("account_id", ""),
            "security_id": h.get("security_id", ""),
            "ticker_symbol": s.get("ticker_symbol") or "",
            "security_name": s.get("name") or "",
            "security_type": s.get("type") or "",
            "quantity": _num(h.get("quantity")),
            "institution_price": _num(h.get("institution_price")),
            "institution_value": _num(h.get("institution_value")),
            "cost_basis": _num(h.get("cost_basis")),
            "iso_currency_code": (h.get("iso_currency_code")
                                  or h.get("unofficial_currency_code") or ""),
        })
    return out


def normalize_liabilities(liab) -> dict:
    liab = liab or {}

    def credit(c):
        return {
            "account_id": c.get("account_id", ""),
            "last_statement_balance": _num(c.get("last_statement_balance")),
            "last_statement_issue_date": c.get("last_statement_issue_date") or "",
            "last_payment_amount": _num(c.get("last_payment_amount")),
            "last_payment_date": c.get("last_payment_date") or "",
            "minimum_payment_amount": _num(c.get("minimum_payment_amount")),
            "next_payment_due_date": c.get("next_payment_due_date") or "",
            "is_overdue": c.get("is_overdue"),
            "aprs": [{"apr_type": a.get("apr_type") or "",
                      "apr_percentage": _num(a.get("apr_percentage"))}
                     for a in (c.get("aprs") or [])],
        }

    def student(s):
        return {
            "account_id": s.get("account_id", ""),
            "loan_name": s.get("loan_name") or "",
            "interest_rate_percentage": _num(s.get("interest_rate_percentage")),
            "outstanding_interest_amount": _num(s.get("outstanding_interest_amount")),
            "minimum_payment_amount": _num(s.get("minimum_payment_amount")),
            "next_payment_due_date": s.get("next_payment_due_date") or "",
            "last_payment_amount": _num(s.get("last_payment_amount")),
            "last_statement_balance": _num(s.get("last_statement_balance")),
            "origination_principal_amount": _num(s.get("origination_principal_amount")),
            "expected_payoff_date": s.get("expected_payoff_date") or "",
            "loan_status": (s.get("loan_status") or {}).get("type") or "",
            "ytd_interest_paid": _num(s.get("ytd_interest_paid")),
            "ytd_principal_paid": _num(s.get("ytd_principal_paid")),
        }

    def mortgage(m):
        return {
            "account_id": m.get("account_id", ""),
            "interest_rate_percentage": _num((m.get("interest_rate") or {}).get("percentage")),
            "interest_rate_type": (m.get("interest_rate") or {}).get("type") or "",
            "next_monthly_payment": _num(m.get("next_monthly_payment")),
            "next_payment_due_date": m.get("next_payment_due_date") or "",
            "last_payment_amount": _num(m.get("last_payment_amount")),
            "origination_principal_amount": _num(m.get("origination_principal_amount")),
            "origination_date": m.get("origination_date") or "",
            "maturity_date": m.get("maturity_date") or "",
            "loan_type_description": m.get("loan_type_description") or "",
            "ytd_interest_paid": _num(m.get("ytd_interest_paid")),
            "ytd_principal_paid": _num(m.get("ytd_principal_paid")),
        }

    return {
        "credit": [credit(c) for c in (liab.get("credit") or [])],
        "student": [student(s) for s in (liab.get("student") or [])],
        "mortgage": [mortgage(m) for m in (liab.get("mortgage") or [])],
    }


def normalize_recurring(rec) -> dict:
    rec = rec or {}

    def stream(s):
        avg = s.get("average_amount") or {}
        last = s.get("last_amount") or {}
        return {
            "stream_id": s.get("stream_id", ""),
            "account_id": s.get("account_id", ""),
            "description": s.get("description") or "",
            "merchant_name": s.get("merchant_name") or "",
            "frequency": s.get("frequency") or "",
            "average_amount": _num(avg.get("amount")) if isinstance(avg, dict) else None,
            "last_amount": _num(last.get("amount")) if isinstance(last, dict) else None,
            "iso_currency_code": (avg.get("iso_currency_code") if isinstance(avg, dict) else "") or "",
            "is_active": s.get("is_active"),
            "status": s.get("status") or "",
            "category_primary": (s.get("personal_finance_category") or {}).get("primary") or "",
        }

    return {
        "inflow_streams": [stream(s) for s in (rec.get("inflow_streams") or [])],
        "outflow_streams": [stream(s) for s in (rec.get("outflow_streams") or [])],
    }


def build_snapshot(accounts: list) -> dict:
    """Roll normalized accounts into a net-worth snapshot. Sign convention:
    depository + investment current balances are ASSETS; credit + loan
    current balances are DEBT (Plaid reports the amount owed as positive)."""
    def cur(a):
        return a.get("balance_current") or 0.0

    cash = sum(cur(a) for a in accounts if a["type"] == "depository")
    invest = sum(cur(a) for a in accounts if a["type"] in ("investment", "brokerage"))
    credit = sum(cur(a) for a in accounts if a["type"] == "credit")
    loans = sum(cur(a) for a in accounts if a["type"] == "loan")
    currencies = sorted({a["iso_currency_code"] for a in accounts if a["iso_currency_code"]})
    assets = cash + invest
    liabilities = credit + loans
    return {
        "total_cash": round(cash, 2),
        "total_investment_value": round(invest, 2),
        "total_credit_balance": round(credit, 2),
        "total_loan_balance": round(loans, 2),
        "total_assets": round(assets, 2),
        "total_liabilities": round(liabilities, 2),
        "net_worth": round(assets - liabilities, 2),
        "currency": currencies[0] if len(currencies) == 1 else ",".join(currencies),
        "n_accounts": len(accounts),
    }


# ── skill contract: run(inputs_dir) -> dict ──────────────────────────────────

def run(inputs_dir) -> dict:
    """Hermetic transform of one captured Plaid Item into the canonical
    finance record. Validated by fixtures/case_*/expected.json."""
    d = Path(inputs_dir)
    prov = _read(d / "_provenance.json", {})
    item_resp = _read(d / "item.json", {})
    bal_resp = _read(d / "accounts_balance.json", {})
    txn_resp = _read(d / "transactions_sync.json", {})
    liab_resp = _read(d / "liabilities.json", {})
    hold_resp = _read(d / "investments_holdings.json", {})
    rec_resp = _read(d / "recurring.json", {})

    item = item_resp.get("item") or {}
    inst = item_resp.get("institution") or {}
    item_id = item.get("item_id", "")
    institution_id = item.get("institution_id") or inst.get("institution_id") or ""
    institution_name = inst.get("name", "")
    environment = prov.get("environment", "")

    accounts = normalize_accounts(
        bal_resp.get("accounts"), item_id=item_id, institution_id=institution_id,
        institution_name=institution_name)
    transactions = normalize_transactions(txn_resp.get("added"), item_id=item_id)
    liabilities = normalize_liabilities(liab_resp.get("liabilities"))
    holdings = normalize_holdings(hold_resp)
    recurring = normalize_recurring(rec_resp)

    snap = build_snapshot(accounts)
    snap["n_items"] = 1 if item_id else 0
    snap["n_transactions"] = len(transactions)
    snap["n_holdings"] = len(holdings)
    snap["environment"] = environment
    snap["as_of_utc"] = prov.get("captured_at_utc", "")

    # validation — structural / arithmetic checks (belt-and-suspenders; the
    # load-bearing predicates in expected.json anchor to Plaid's schema).
    acct_ids = [a["account_id"] for a in accounts]
    txn_ids = [t["transaction_id"] for t in transactions]
    val = {
        "n_accounts": len(accounts),
        "n_transactions": len(transactions),
        "n_holdings": len(holdings),
        "n_liability_records": (len(liabilities["credit"]) + len(liabilities["student"])
                                + len(liabilities["mortgage"])),
        "all_account_types_known": all(a["type"] in ACCOUNT_TYPES for a in accounts),
        "all_currencies_iso4217": all(
            bool(_ISO4217.match(a["iso_currency_code"]))
            for a in accounts if a["iso_currency_code"]),
        "all_txn_amounts_numeric": all(
            isinstance(t["amount"], (int, float)) for t in transactions),
        "all_pfc_known": all(
            (t["category_primary"] in PFC_PRIMARY) or not t["category_primary"]
            for t in transactions),
        "accounts_have_unique_ids": len(set(acct_ids)) == len(acct_ids),
        "txns_have_unique_ids": len(set(txn_ids)) == len(txn_ids),
        "net_worth_identity_holds": abs(
            snap["net_worth"] - (snap["total_assets"] - snap["total_liabilities"])) < 0.01,
        "holdings_reference_accounts": all(
            h["account_id"] in set(acct_ids) for h in holdings) if acct_ids else True,
    }
    val["all_validated"] = all(v is True for v in val.values() if isinstance(v, bool))

    return {
        "snapshot": snap,
        "items": [{
            "item_id": item_id,
            "institution_id": institution_id,
            "institution_name": institution_name,
            "environment": environment,
        }],
        "accounts": accounts,
        "transactions": transactions,
        "liabilities": liabilities,
        "holdings": holdings,
        "recurring": recurring,
        "validation": val,
        "captured_from": prov.get("captured_from", ""),
        "captured_at_utc": prov.get("captured_at_utc", ""),
        "capture_method": prov.get("capture_method", ""),
        "environment": environment,
    }


if __name__ == "__main__":
    import sys
    print(json.dumps(run(sys.argv[1] if len(sys.argv) > 1 else "fixtures/case_001/inputs"),
                     indent=2, default=str)[:4000])
