#!/usr/bin/env python3
"""Capture the full census of active pre-award SAM.gov opportunities.

Uses the public sgs/v1 search API (the SAM.gov UI's own backend, anonymous with
Accept: application/hal+json). Deep pagination 400s past ~10k offset, so we
adaptively partition by modified_date windows until each window is <9,500 rows,
then page each window at size=1000.

Outputs:
  data/census.jsonl        one flattened record per active o/k/p/r notice
  data/naics_tags.json     {naics_code: [notice ids]} for the Pim & Co NAICS list
"""
import json
import os
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, timedelta

BASE = "https://sam.gov/api/prod/sgs/v1/search/"
HDRS = {
    "Accept": "application/hal+json",
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36",
}
NOTICE_TYPES = "o,k,p,r"  # solicitation, combined synopsis, presolicitation, sources sought
WINDOW_CAP = 9500
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
os.makedirs(OUT_DIR, exist_ok=True)

# Pim & Co-relevant NAICS: software dev, systems design, data, AI/R&D, consulting, training
TARGET_NAICS = [
    "541511", "541512", "541513", "541519",  # computer services
    "518210",  # data processing & hosting
    "541611", "541618", "541690", "541990",  # consulting
    "611420", "611430",  # computer / professional training
    "513210",  # software publishers
    "541715",  # R&D physical/engineering/life (AI prototypes ride here)
]


def fetch(params, retries=4):
    base = dict(random="1", index="opp", mode="search", responseType="json",
                q="", qMode="ALL", is_active="true", sort="-modifiedDate")
    base.update({k: str(v) for k, v in params.items()})
    url = BASE + "?" + urllib.parse.urlencode(base)
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HDRS)
            with urllib.request.urlopen(req, timeout=45) as r:
                return json.load(r)
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(2 ** attempt)


def count(**params):
    d = fetch(dict(params, page=0, size=1))
    return d["page"]["totalElements"]


def dstr(d):
    return d.strftime("%Y-%m-%d") + "-04:00"


def partition(lo, hi):
    """Recursively split [lo, hi) date range until each window is under cap."""
    n = count(notice_type=NOTICE_TYPES,
              **{"modified_date.from": dstr(lo), "modified_date.to": dstr(hi)})
    if n == 0:
        return []
    if n < WINDOW_CAP or (hi - lo).days <= 1:
        return [(lo, hi, n)]
    mid = lo + (hi - lo) / 2
    return partition(lo, mid) + partition(mid, hi)


def flatten(rec):
    org = rec.get("organizationHierarchy") or []
    dept = next((o["name"] for o in org if o.get("level") == 1), None)
    sub = next((o["name"] for o in org if o.get("level") == 2), None)
    descs = rec.get("descriptions") or []
    snippet = (descs[0].get("content") or "") if descs else ""
    return {
        "id": rec["_id"],
        "title": rec.get("title"),
        "type": (rec.get("type") or {}).get("code"),
        "type_name": (rec.get("type") or {}).get("value"),
        "sol_no": rec.get("solicitationNumber"),
        "dept": dept,
        "subagency": sub,
        "publish_date": rec.get("publishDate"),
        "modified_date": rec.get("modifiedDate"),
        "response_date": rec.get("responseDate"),
        "is_canceled": rec.get("isCanceled"),
        "snippet": snippet[:1200],
    }


def pull_window(lo, hi, expect):
    rows, page = [], 0
    while True:
        d = fetch({"notice_type": NOTICE_TYPES, "page": page, "size": 1000,
                   "modified_date.from": dstr(lo), "modified_date.to": dstr(hi)})
        got = d.get("_embedded", {}).get("results", [])
        rows.extend(flatten(r) for r in got)
        if len(got) < 1000:
            break
        page += 1
    return rows


def pull_naics_ids(naics):
    ids, page = [], 0
    while True:
        d = fetch({"notice_type": NOTICE_TYPES, "page": page, "size": 1000, "naics": naics})
        got = d.get("_embedded", {}).get("results", [])
        ids.extend(r["_id"] for r in got)
        if len(got) < 1000 or page >= 9:
            break
        page += 1
    return ids


def main():
    total = count(notice_type=NOTICE_TYPES)
    print(f"census target (active {NOTICE_TYPES}): {total}")

    lo, hi = date(2015, 1, 1), date.today() + timedelta(days=2)
    windows = partition(lo, hi)
    print(f"{len(windows)} windows: " + ", ".join(f"{a}..{b}({n})" for a, b, n in windows))

    seen, out = set(), []
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(pull_window, a, b, n): (a, b) for a, b, n in windows}
        for f in as_completed(futs):
            for row in f.result():
                if row["id"] not in seen:
                    seen.add(row["id"])
                    out.append(row)
            print(f"  window {futs[f][0]}..{futs[f][1]} done, cum {len(out)}")

    with open(os.path.join(OUT_DIR, "census.jsonl"), "w") as fh:
        for row in out:
            fh.write(json.dumps(row) + "\n")
    print(f"census rows written: {len(out)} (target {total})")

    tags = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(pull_naics_ids, n): n for n in TARGET_NAICS}
        for f in as_completed(futs):
            n = futs[f]
            tags[n] = f.result()
            print(f"  naics {n}: {len(tags[n])}")
    with open(os.path.join(OUT_DIR, "naics_tags.json"), "w") as fh:
        json.dump(tags, fh)
    print("done")


if __name__ == "__main__":
    main()
