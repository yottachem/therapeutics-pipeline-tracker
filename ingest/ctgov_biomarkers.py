"""ClinicalTrials.gov: in-scope trials whose eligibility criteria name a biomarker or an assay platform
(taxonomy/biomarkers.yaml), as NCT id lists. One query per biomarker and per assay, within ingest.ctgov.SCOPE,
so ids join to the classified trials in data/cache/trials.parquet without re-downloading records.

Eligibility only: a biomarker there decides who may enroll, which is what needs a test. Phrases are quoted, so
CT.gov matches them as phrases.

CT.gov's search expands terms with synonyms, so these lists are candidates only; transform.biomarker_trials
counts a trial when a phrase is in its criteria text. That text is fetched here for every therapeutic candidate
(eligibility_text), cached in data/cache/eligibility_text.json.

Writes data/raw/ctgov/eligibility-<YYYY-MM-DD>.json: {kind: {id: {"query": ..., "total": n, "ncts": [...]}}}.
Run: uv run python -m ingest.ctgov_biomarkers
"""
import json
import sys
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests
import yaml

from ingest.ctgov import API, SCOPE

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "ctgov"
TEXT_CACHE = ROOT / "data" / "cache" / "eligibility_text.json"


def terms():
    return yaml.safe_load((ROOT / "taxonomy" / "biomarkers.yaml").read_text())


def eligibility_query(phrases):
    return "AREA[EligibilityCriteria](" + " OR ".join(f'"{p}"' for p in phrases) + ")"


def get(params):
    for attempt in range(6):
        r = requests.get(API, params=params, timeout=120)
        if r.status_code == 200:
            return r.json()
        if r.status_code == 400:
            raise RuntimeError(f"CT.gov rejected query: {r.text[:200]}")
        time.sleep(2 ** attempt * 5)
    r.raise_for_status()


def ncts(query):
    params = {"filter.advanced": f"{SCOPE} AND {query}", "fields": "NCTId", "pageSize": 1000, "countTotal": "true"}
    out, total = [], None
    while True:
        j = get(params)
        total = total if total is not None else j.get("totalCount")
        out += [s["protocolSection"]["identificationModule"]["nctId"] for s in j["studies"]]
        if not (tok := j.get("nextPageToken")):
            break
        params["pageToken"] = tok
        time.sleep(1.3)
    return out, total


def eligibility_text(ids):
    """Eligibility criteria text for NCT ids, cached (criteria rarely change; refresh by deleting the cache)."""
    cache = json.loads(TEXT_CACHE.read_text()) if TEXT_CACHE.exists() else {}
    need = [i for i in ids if i not in cache]
    for k in range(0, len(need), 100):
        j = get({"filter.ids": ",".join(need[k:k + 100]), "pageSize": 100,
                 "fields": "NCTId,EligibilityCriteria"})
        for s in j["studies"]:
            p = s["protocolSection"]
            cache[p["identificationModule"]["nctId"]] = p.get("eligibilityModule", {}).get("eligibilityCriteria", "")
        TEXT_CACHE.write_text(json.dumps(cache))
        time.sleep(1.3)
    return {i: cache.get(i, "") for i in ids}


def run():
    t = terms()
    out = {"scope": SCOPE, "biomarkers": {}, "assays": {}}
    for kind in ("biomarkers", "assays"):
        for k, v in t[kind].items():
            if not v.get("trials"):
                continue
            q = eligibility_query(v["trials"])
            ids, total = ncts(q)
            out[kind][k] = {"query": q, "total": total, "ncts": ids}
            print(f"{kind[:-1]} {k}: {len(ids)}", file=sys.stderr, flush=True)
            time.sleep(1.3)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"eligibility-{date.today().isoformat()}.json"
    path.write_text(json.dumps(out))
    # criteria text for every therapeutic candidate, so counts can be decided on the text itself
    tr = pd.read_parquet(ROOT / "data" / "cache" / "trials.parquet", columns=["nct", "therapeutic"])
    cand = {i for kind in ("biomarkers", "assays") for v in out[kind].values() for i in v["ncts"]}
    eligibility_text(sorted(cand & set(tr[tr.therapeutic].nct)))
    return path


if __name__ == "__main__":
    print(run())
