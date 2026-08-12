# sam-gov — federal contract opportunity notices

## What it does

Reads a captured SAM.gov search-index page plus one opportunity-detail JSON
and emits a canonical Opportunity record — notice identity, type, buying
department, NAICS, set-aside, response deadline, place of performance — with
a validation rollup asserting the captured notice matches externally-known
facts about the public solicitation (solicitation number, VA numbering
format, official NAICS code, documented SAM.gov notice-type code).

## Capture path (the durable map)

**No API key needed.** The SAM.gov UI's own backend is anonymous:

1. **Search index** — `GET https://sam.gov/api/prod/sgs/v1/search/` with
   `Accept: application/hal+json` (plain `application/json` gets a 406).
   Params: `index=opp&mode=search&responseType=json&q=&qMode=ALL&is_active=true`
   plus `page`, `size` (up to 1000), `sort=-modifiedDate`.
   - `notice_type=o,k,p,r,s` filters by type code (o=Solicitation,
     k=Combined Synopsis, p=Presolicitation, r=Sources Sought,
     s=Special Notice, a=Award, u=J&A).
   - `naics=541511` filters by primary NAICS.
   - `modified_date.from/.to` and `response_date.from/.to` accept
     `YYYY-MM-DD-04:00` style values.
   - **Deep-pagination cap:** page×size beyond ~10,000 returns 400. To pull
     the full census (~50k active notices), partition by `modified_date`
     windows, recursively bisecting any window with ≥9,500 rows
     (see `capture.py`).
2. **Opportunity detail** — `GET https://sam.gov/api/prod/opps/v2/opportunities/<id>`.
   `data2` carries `naics`, `solicitation.setAside`,
   `solicitation.deadlines.response`, `placeOfPerformance`,
   `classificationCode` (PSC), `pointOfContact`. The top-level `description`
   may be empty — fall back to
   `GET .../opps/v3/opportunities/<id>/description`.
3. **UI link** for any notice: `https://sam.gov/opp/<id>/view`.

The official `api.sam.gov/opportunities/v2/search` needs an api.data.gov key
and is rate-limited; the sgs path above is what the UI uses and needs nothing.

## Format quirks & traps

- Search results do NOT carry NAICS or set-aside — only the detail does. A
  NAICS-scoped census needs per-NAICS filtered search queries or detail fetches.
- Set-aside codes seen in the wild: `SBA` (total small business), `SDVOSBC`,
  `8A`, `WOSB`, `HZC`, `NONE`, empty, null. Null/empty/`NONE` all mean open.
- Award notices (type `a`) dominate some NAICS: 541511 showed 611 active
  notices but only 55 pre-award. Screen the full census by keyword, not NAICS
  alone — much genuine software work is coded under 541715 (R&D), 513210,
  541614, or agency-specific codes.
- ~2/3 of "active" notices have response dates already in the past; filter
  deadlines before screening content.
- The search snippet (`descriptions[0].content`) is truncated; full text
  lives only in the detail/description endpoints.

## Inputs

`fixtures/case_<NNN>/inputs/`:
- `_provenance.json` — target notice id, solicitation number, type code,
  department, primary NAICS, capture URL + method.
- `search_probe.json` — one sgs/v1 page queried by solicitation number.
- `opportunity.json` — full opps/v2 detail JSON.

## Output (skill.py contract)

`run(inputs_dir: Path) -> dict` returns `{target, search, opportunity,
files, captured_from, captured_at_utc, capture_method, validation}` — see
`skill.py` docstring and `fixtures/case_001/expected.json` for the predicate
anchors.

## Case_001

RFQ **36C25626Q1008** — Dept of Veterans Affairs GRECC, "360 Degree
Interactive Virtual Reality for Agitated Patients and Caregivers", NAICS
611420, Combined Synopsis/Solicitation, response due 2026-08-20. Chosen
because every predicate anchor is externally citable (see the case README)
and the record exercises search + detail + deadline + NAICS in one notice.
