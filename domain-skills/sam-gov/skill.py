"""sam-gov — read captured SAM.gov opportunity JSON, build validated record.

Contract: run(inputs_dir: Path) -> dict.

Inputs (capture-time):
    inputs_dir/_provenance.json    target spec + capture metadata
    inputs_dir/search_probe.json   one page of sgs/v1 search results for the
                                   target solicitation number
    inputs_dir/opportunity.json    full opps/v2 opportunity detail JSON

Output: a canonical Opportunity record combining target identity, the
search-index view, the detail view (NAICS, set-aside, deadlines, place of
performance), and a validation rollup asserting the captured notice matches
externally-known facts about the public solicitation.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def _native(x):
    if x is None or isinstance(x, (str, int, float, bool)):
        return x
    return str(x)


def _read(path: Path):
    raw = path.read_bytes()
    return json.loads(raw.decode("utf-8")), len(raw), hashlib.sha256(raw).hexdigest()[:16]


def run(inputs_dir: Path) -> dict:
    inputs_dir = Path(inputs_dir)
    prov = json.loads((inputs_dir / "_provenance.json").read_text())

    probe, probe_size, probe_sha = _read(inputs_dir / "search_probe.json")
    detail, det_size, det_sha = _read(inputs_dir / "opportunity.json")

    target_id = prov["target_notice_id"]
    target_sol = prov["target_solicitation_number"]

    results = (probe.get("_embedded") or {}).get("results") or []
    hit = next((r for r in results if r.get("_id") == target_id), results[0] if results else {})
    org = hit.get("organizationHierarchy") or []
    dept = next((o.get("name") for o in org if o.get("level") == 1), "")

    d2 = detail.get("data2") or {}
    sol = d2.get("solicitation") or {}
    deadlines = sol.get("deadlines") or {}
    naics = d2.get("naics") or []
    naics_primary = next(
        (c for n in naics if n.get("type") == "primary" for c in (n.get("code") or [])), ""
    )
    pop = d2.get("placeOfPerformance") or {}
    city = pop.get("city")
    city_name = city.get("name") if isinstance(city, dict) else (city or "")

    validation = {
        "search_total_is_one": (probe.get("page") or {}).get("totalElements") == 1,
        "search_hit_id_match": hit.get("_id") == target_id,
        "detail_id_match": detail.get("opportunityId") == target_id or detail.get("id") == target_id,
        "sol_number_match": (d2.get("solicitationNumber") or "") == target_sol,
        "type_code_match": (hit.get("type") or {}).get("code") == prov.get("target_type_code"),
        "dept_match": dept == prov.get("target_department"),
        "naics_primary_match": naics_primary == prov.get("target_naics_primary"),
    }
    validation["all_validated"] = all(validation.values())

    return {
        "target": {
            "notice_id": target_id,
            "solicitation_number": target_sol,
            "department": prov.get("target_department", ""),
            "naics_primary": prov.get("target_naics_primary", ""),
        },
        "search": {
            "total_elements": _native((probe.get("page") or {}).get("totalElements")),
            "notice_id": _native(hit.get("_id", "")),
            "title": _native(hit.get("title", "")),
            "type_code": _native((hit.get("type") or {}).get("code", "")),
            "type_name": _native((hit.get("type") or {}).get("value", "")),
            "department": _native(dept),
            "is_active": _native(hit.get("isActive")),
            "publish_date": _native(hit.get("publishDate", "")),
            "response_date": _native(hit.get("responseDate", "")),
        },
        "opportunity": {
            "notice_id": _native(detail.get("opportunityId") or detail.get("id") or ""),
            "solicitation_number": _native(d2.get("solicitationNumber", "")),
            "title": _native(d2.get("title", "")),
            "naics_primary": _native(naics_primary),
            "naics_all": sorted({c for n in naics for c in (n.get("code") or [])}),
            "psc": _native(d2.get("classificationCode", "")),
            "set_aside": _native(sol.get("setAside", "")),
            "response_deadline": _native(deadlines.get("response", "")),
            "response_tz": _native(deadlines.get("responseTz", "")),
            "pop_city": _native(city_name),
            "ui_link": f"https://sam.gov/opp/{target_id}/view",
        },
        "files": [
            {"file_path": "search_probe.json", "size_bytes": probe_size,
             "sha256_prefix": probe_sha, "format": "json"},
            {"file_path": "opportunity.json", "size_bytes": det_size,
             "sha256_prefix": det_sha, "format": "json"},
        ],
        "captured_from": prov.get("captured_from", ""),
        "captured_at_utc": prov.get("captured_at_utc", ""),
        "capture_method": prov.get("capture_method", ""),
        "validation": validation,
    }
