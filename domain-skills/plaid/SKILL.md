# plaid — personal & business finance (Plaid API)

## What it does

Connects real bank, credit-card, loan, and investment accounts through the
Plaid API and answers personal **and** business finance questions against
live data: net worth, balances, spending by category, recurring
subscriptions, liabilities (credit cards / student loans / mortgages), and
brokerage holdings. Every linked institution is tagged `personal` or
`business`, so any question can be answered for either side or both.

`skill.py` is the hermetic normalizer validated by `dh check-skill`;
`finance.py` is the live runtime that answers questions.

## Generalized setup — another person only edits `.env`

Everything is driven by a `.env` file. To stand this domain up, a new person
fills in their own Plaid keys and changes nothing else:

| key | required | what |
|---|---|---|
| `PLAID_CLIENT_ID` | yes | Plaid client id (same across environments) |
| `PLAID_SECRET` | yes | secret for the active `PLAID_ENV` |
| `PLAID_ENV` | yes | `sandbox` or `production` |
| `PLAID_SANDBOX_SECRET` | optional | sandbox secret — lets you keep both secrets and flip `PLAID_ENV` |
| `PLAID_PRODUCTION_SECRET` | optional | production secret, same idea |
| `PLAID_COUNTRY_CODES` | optional | default `US` |
| `PLAID_ACCESS_TOKEN` | optional | a single ad-hoc Item, no linking |
| `PLAID_ENV_FILE` | optional | explicit path to the `.env` |

Keys come from the Plaid dashboard → Developers → Keys. The `.env` is
auto-located: the nearest ancestor `.env` that defines `PLAID_CLIENT_ID`
(so the repo-root `.env` is found and the data-harness `.env` is skipped).
No SDK and no extra dependencies — Plaid is plain JSON over HTTPS and the
harness's httpx covers it.

## Files

- `plaid_api.py` — Plaid REST client (`PlaidClient`, one per environment).
- `tokens.py` — linked-Item store at `~/.data-harness/plaid/items.json` (0600).
- `skill.py` — `run(inputs_dir) -> dict`; hermetic normalizer + `build_snapshot`.
- `finance.py` — live runtime: `refresh`, `snapshot`, `transactions_df`, …
- `link.py` — connect a bank via Plaid Hosted Link.

## Linking a bank (one-time, per institution)

A Plaid **access_token** — the credential that reads one account — is minted
when you link a bank, so it cannot be pre-set in `.env`; it lands in the
token store (`~/.data-harness/plaid/items.json`, outside the repo). Linking
uses **Plaid Hosted Link**: Plaid hosts the login page, so there is no
HTTPS/cert setup and OAuth banks (Chase, Wells Fargo, Capital One, BofA)
work natively.

```python
import link
link.link_bank("Chase Business Checking", category="business", profile="all")
# prints a URL — open it, sign in to the bank, finish. The Item is saved.
```

Or split across calls (create the URL now, poll later):

```python
p = link.create_hosted_link(env="production", profile="all")
print(p["hosted_link_url"])                       # user opens this
found = link.poll_link(p["link_token"], env="production")
link.complete_link(found["public_token"], "production",
                   nickname="Chase Business Checking", category="business",
                   products=p["products"])
```

`profile`: `all` (transactions + investments + liabilities), `bank`
(transactions + liabilities), `invest` (brokerages — investments-first).
The *required* product set is kept minimal so Link shows the widest set of
institutions; the rest is consented and called opportunistically afterward.

Bank credentials are entered on the bank's own site — never seen here. A
broken connection (`ITEM_LOGIN_REQUIRED`) is repaired with
`link.relink(item_id)` (Link update mode — the access_token is unchanged).

## Answering questions

```python
import finance
finance.refresh("production")                 # hit Plaid once, cache locally
snap = finance.snapshot("production")          # net worth, by category, by bank
tx   = finance.transactions_df("production")   # Polars frame — query with SQL
query("SELECT category_primary, ROUND(SUM(amount),2) spent "
      "FROM tx WHERE amount > 0 GROUP BY 1 ORDER BY spent DESC", tx=tx)
```

`refresh()` once per session, then read the cache as often as you like
(`$DH_SCRATCH_DIR/plaid/cache/cache_<env>.json`). `env` defaults to
`PLAID_ENV`.

## Canonical snapshot (`skill.run` output)

`snapshot` (net-worth rollup), `items`, `accounts`, `transactions`,
`liabilities` {credit, student, mortgage}, `holdings`, `recurring`
{inflow_streams, outflow_streams}, `validation`. The runtime adds
`category`/`nickname`/`institution_name` to each transaction and holding so
personal/business splits are a `WHERE` clause.

## TRAPS

- **Transaction amount sign.** Plaid: a **positive `amount` is money OUT**
  (spending); negative is money IN (income, refunds). Spending →
  `WHERE amount > 0`; income → `WHERE amount < 0`.
- **Balance sign by account type.** `depository`/`investment` current
  balances are assets; `credit`/`loan` current balances are the debt OWED
  (Plaid reports the amount owed as a positive number). `build_snapshot`
  applies the correct sign — net_worth = assets − liabilities.
- **Product availability varies by institution.** `investments` /
  `liabilities` may simply not exist at a given bank; `finance.refresh`
  skips them per-Item (`PRODUCTS_NOT_SUPPORTED`, `NO_*_ACCOUNTS`) and
  continues.
- **`ITEM_LOGIN_REQUIRED`.** The bank login expired — `refresh` records it
  in `errors` with a recommended action; fix with `link.relink(item_id)`.
- **Transaction history window.** `/transactions/sync` returns roughly the
  last 24 months (institution-dependent).
- **Empty-cursor wait.** Right after linking, Plaid is still doing the
  initial pull and `/transactions/sync` returns an empty `next_cursor`;
  `plaid_api.transactions_sync` polls through it.
- **v1 does a full sync each `refresh()`** — the cursor is stored but not
  yet used for incremental sync. Correct, just not minimal; fine at personal
  scale.
- **`link.poll_link`** is coded to Plaid's documented `/link/token/get`
  `link_sessions` shape — exercised live on the first real production link.
- **`normalize_recurring` drops `last_date` / `predicted_next_date`** — the
  cached recurring streams carry frequency + amounts but no dates. To predict
  when a stream next fires, derive day-of-month from the raw `transactions`
  history instead (group by merchant, read the posting-date pattern).
- **Transactions can be multi-currency.** PayPal reports foreign payments in
  the original currency, so yen amounts sit in `amount` beside dollars with
  only `iso_currency_code` to tell them apart. Filter or convert before any
  `SUM`; one foreign hotel booking can inflate a month by six figures.
- **The PayPal feed double-counts bank spending.** A PayPal purchase funded by
  a linked checking account appears on both feeds (`PAYPAL PURCHASE ...` at the
  bank plus the item in PayPal). For real cash burn, sum `amount` across
  depository accounts only: own-account transfers net to zero, card purchases
  count when the card is paid, and nothing is counted twice.
- **`date` is the posted date, and the cache drops `authorized_date`.** Debit
  purchases post one to three days late (weekend purchases land on Monday), so
  day-level or week-boundary questions need the raw `/transactions/sync`
  rows: `authorized_date` is the purchase day at Chase, but Wells Fargo sets
  it equal to the posted date and only the description carries the real day
  (`PURCHASE AUTHORIZED ON MM/DD`). `item_get` →
  `status.transactions.last_successful_update` shows how stale each feed is.
- **`category_primary = 'INCOME'` is not reliably income.** Reimbursements get
  labelled INCOME; check whether a deposit matches recent charges to the cent.
  `LOAN_PAYMENTS` likewise includes autopay on the business card.
- **`snapshot()` net worth silently omits failed and unlinked Items.** An Item
  in `errors` contributes nothing, and a debt paid to an unlinked lender shows
  only as a payment, so read `errors` and look for payments to lenders with no
  matching account before quoting net worth.
- **Don't forecast a bill from last month's amount.** Plaid shows a bill only
  after it posts, and rent can be prorated or end. Check payment emails or a
  bill-tracker digest first, and don't tell the user to move money on an
  estimate.
- **`available` and `current` can differ in both directions.** `available`
  reflects holds and in-flight transfers that may not appear as pending
  transactions. Use `available` when asking whether a bill will clear.
- **Quote `"name"` in DuckDB SQL.** The transactions column `name` collides
  with a keyword in some positions (e.g. as a bare alias) — `substr("name",…)`
  works, `substr(name,…) name` does not.
- **`first` and `last` are DuckDB keywords too.** `MIN(date) first` is a parser
  error; alias as `d_first` / `d_last`.
- **Account balances live in `balance_available`, `balance_current` and
  `balance_limit`.** The cached account rows have no `available` / `current`
  keys, so reading those returns `None` for every account without an error.
- **Card APRs and minimums come from `liabilities.credit`, not the account row.**
  Join on `account_id`. An Item in `errors` (expired login) has neither, so take
  its balance from the issuer's statement email and say so.

## Example questions → how

| Question | How |
|---|---|
| Net worth | `finance.snapshot()` → `net_worth`, `by_category`, `by_institution` |
| Spending by category, last 30d | `tx WHERE amount>0 AND date >= <30d ago> GROUP BY category_primary` |
| Business vs personal spend | add `WHERE category='business'` |
| Recurring subscriptions | `finance.load_cache()["recurring"]["outflow_streams"]` |
| Biggest expenses | `tx WHERE amount>0 ORDER BY amount DESC LIMIT 20` |
| Income, last 90d | `tx WHERE amount<0 AND date >= <90d ago>` → `-SUM(amount)` |
| Account balances | `finance.accounts_df()` |
| Portfolio holdings | `finance.holdings_df()` — position value = `institution_value` |
| Credit-card debt / due dates | `finance.load_cache()["liabilities"]["credit"]` |

## check-skill

`dh check-skill domain-skills/plaid` — `case_001` is a hermetic Plaid Sandbox
capture (First Platypus Bank, `ins_109508`): 12 accounts across all four
account types, transactions, liabilities, holdings, recurring. 69 predicates,
anchored to Plaid's documented schema and ISO 4217 / 8601. Capture flow and
external citations are in `fixtures/case_001/README.md`.

## Future

- Incremental `/transactions/sync` using the stored per-Item cursor.
- A production fixture (`case_002`) with schema-only predicates.
- `signal` / `statements` / `income` products (present in `.env`, not in v1).
- Webhooks instead of polling for transaction and Item updates.
