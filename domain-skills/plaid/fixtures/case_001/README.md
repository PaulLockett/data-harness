# case_001 — First Platypus Bank, Plaid Sandbox (`ins_109508`)

## What this case demonstrates

One linked Plaid **Item** captured from the Sandbox environment — institution
`ins_109508` ("First Platypus Bank"), the standard Sandbox bank that supports
the full product range. The capture exercises every endpoint the `plaid`
finance domain depends on and `skill.run()` folds the responses into one
canonical finance snapshot: 12 accounts across all four account types,
transactions, credit-card / student-loan / mortgage liabilities, brokerage
holdings, and recurring streams.

The data is **synthetic** — Plaid Sandbox generates it; no real financial
information is committed. Every load-bearing predicate cites Plaid's
published API schema or an ISO standard, so the case fails if either the
capture drifts off Plaid's wire format or `skill.py` mis-normalizes it.

## Provenance

Captured 2026-05-21 from `https://sandbox.plaid.com`:

```
/sandbox/public_token/create   institution_id=ins_109508,
                               initial_products=[transactions, investments, liabilities]
/item/public_token/exchange    public_token -> access_token
/item/get  +  /institutions/get_by_id
/accounts/balance/get
/transactions/sync             (full cursor loop; handles the empty-cursor
                                "initial pull not ready" wait)
/liabilities/get
/investments/holdings/get
/transactions/recurring/get
/item/remove                   (sandbox Item cleaned up after capture)
```

The access_token is **not** persisted — only the endpoint responses are,
as `inputs/*.json`. No secrets in the fixture.

## What the captured data contains (verified at capture-time)

| Account | type / subtype | current balance |
|---|---|---|
| Plaid Checking | depository / checking | 110.00 |
| Plaid Saving | depository / savings | 210.00 |
| Plaid CD | depository / cd | 1,000.00 |
| Plaid Money Market | depository / money market | 43,200.00 |
| Plaid HSA | depository / hsa | 6,009.00 |
| Plaid Cash Management | depository / cash management | 12,060.00 |
| Plaid Credit Card | credit / credit card | 410.00 |
| Plaid Business Credit Card | credit / credit card | 5,020.00 |
| Plaid IRA | investment / ira | 320.76 |
| Plaid 401k | investment / 401k | 23,631.98 |
| Plaid Student Loan | loan / student | 65,262.00 |
| Plaid Mortgage | loan / mortgage | 56,302.06 |

Snapshot rollup: total_cash 62,589.00 · total_investment_value 23,952.74 ·
total_credit_balance 5,430.00 · total_loan_balance 121,564.06 ·
**net_worth −40,452.32** (assets 86,541.74 − liabilities 126,994.06).
16 transactions · 13 holdings · 1 credit + 1 student + 1 mortgage liability
record · 1 inflow + 7 outflow recurring streams.

## External-source citations (predicate provenance)

| Predicate group | Source |
|---|---|
| account `type` ∈ {depository, credit, loan, investment, brokerage, other} | **Plaid** `/accounts/get` response schema (`accounts[].type`) |
| account `subtype` enum | **Plaid** account-subtype schema (depository / credit / loan / investment subtypes) |
| `personal_finance_category.primary` — 16 values | **Plaid** Personal Finance Category taxonomy (`/transactions`, downloadable PFC CSV) |
| `payment_channel` ∈ {online, in store, other} | **Plaid** `/transactions` response schema |
| recurring `frequency` ∈ {WEEKLY, BIWEEKLY, SEMI_MONTHLY, MONTHLY, ANNUALLY, UNKNOWN} | **Plaid** `/transactions/recurring/get` response schema |
| `iso_currency_code` matches `^[A-Z]{3}$` | **ISO 4217** currency codes |
| transaction `date` matches `^YYYY-MM-DD$` | **ISO 8601** date format |
| `institution_id` matches `^ins_[0-9]+$` | **Plaid** institution-identifier format |
| net-worth sign convention (depository/investment = asset; credit/loan current balance = debt owed) | **Plaid** account-balances semantics |
| transaction amount sign (positive = money out) | **Plaid** `/transactions` amount semantics |

The schema/standard-anchored predicates (~25 of 69) catch a wrong capture
even with every `validation.*` boolean removed.

## Sandbox-anchored predicates (may drift if Plaid changes Sandbox)

These pin Sandbox-specific values and are expected to be re-captured if
Plaid revises its Sandbox dataset: `institution_id` = `ins_109508`,
`institution_name` = "First Platypus Bank", the 12 `Plaid <name>` account
names, `currency` = USD. Snapshot dollar figures use wide `in_range` bounds
so ordinary Sandbox variation does not fail the case; the arithmetic itself
is checked by `validation.net_worth_identity_holds`.

## Spoof matrix

| Mutation | Predicate that fails first |
|---|---|
| `accounts_balance.json` account `type` → `"chequing"` | `accounts[*].type in_set` |
| A transaction's `personal_finance_category.primary` → `"GROCERIES"` | `transactions[*].category_primary in_set` (not a Plaid PFC primary) |
| `iso_currency_code` → `"US"` or `"usd"` | `iso_currency_code regex ^[A-Z]{3}$` |
| Drop `personal_finance_category` from a transaction | `validation.all_pfc_known` stays true (empty allowed) but `category_primary in_set` fails on `""` |
| Corrupt a balance so assets−liabilities ≠ net_worth | `validation.net_worth_identity_holds` |
| Swap in another institution's `item.json` | `items[*].institution_id in_set ["ins_109508"]`, `institution_name` cascade |
| Truncate `transactions_sync.json` to `{"added": []}` | `transactions min_size 1` |
| Duplicate an account_id | `validation.accounts_have_unique_ids` |

## Future cases

- **case_002** — a production Item (the user's own bank), predicates relaxed
  to schema-only (no Sandbox name pinning), institution-specific.
- **case_003** — an investment-heavy Item (brokerage with equities, ETFs,
  options) to exercise `holdings` security-type coverage.
- **case_004** — a multi-Item snapshot (personal + business) to exercise the
  `category` split and cross-Item net-worth rollup.
