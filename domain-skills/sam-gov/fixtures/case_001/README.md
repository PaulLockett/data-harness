# case_001 — VA RFQ 36C25626Q1008 (GRECC 360° VR caregiver training)

Captured 2026-08-12 from SAM.gov's anonymous public backend (sgs/v1 search +
opps/v2 detail). Target chosen because every predicate anchor is externally
citable and stable for the frozen inputs.

## Predicate anchors

- **Notice id `2b927753a4d2479a8dc6e209a20d577b`** — public notice page
  https://sam.gov/opp/2b927753a4d2479a8dc6e209a20d577b/view. SAM.gov
  opportunity ids are 32-char lowercase hex (observed across the full
  49,598-notice census pulled the same day).
- **Solicitation number `36C25626Q1008`** — VA solicitation numbering:
  `36C` (VA agency identifier per FAR 4.1603 / VA acquisition numbering)
  + 3-digit station/NCO code (256 = VISN 16 network contracting office)
  + 2-digit fiscal year (26) + `Q` (request for quotation) + serial.
- **NAICS `611420` (Computer Training)** — official NAICS 2022 code, US
  Census Bureau, https://www.census.gov/naics/ (six-digit format).
- **Type code `k` = "Combined Synopsis/Solicitation"** — SAM.gov's
  documented notice-type vocabulary (same enum published in the official
  Get Opportunities API docs at open.gsa.gov/api/get-opportunities-public-api).
- **Response deadline `2026-08-20T12:00:00-05:00`, tz `America/Chicago`** —
  stated on the public notice page (Q&A amendment 0001 confirmed the date);
  frozen verbatim in `inputs/opportunity.json`.
- **Department `VETERANS AFFAIRS, DEPARTMENT OF`** — level-1 organization
  in SAM.gov's federal hierarchy for all 36C solicitations.
- **Set-aside enum** — codes observed across the same-day census of all
  838 detail fetches: SBA, SDVOSBC, 8A, WOSB, HZC, BICiv, NONE, empty.

## Files

- `inputs/_provenance.json` — target spec + capture metadata.
- `inputs/search_probe.json` — sgs/v1 page for `q=36C25626Q1008`
  (`totalElements` = 1, proving the sol number uniquely identifies the notice).
- `inputs/opportunity.json` — full opps/v2 detail JSON, verbatim.
