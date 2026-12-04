"""ClinicalTrials.gov: where each in-scope trial lists its sites, for the geography page.

Same scope as ingest.ctgov, a separate pass because sites are large and only the geography layer reads them:
two location fields per site, country and state, over every in-scope study. A trial's sites are compacted to
counts per country and, for the United States, per state; facility names, cities and coordinates are not kept.

A site list is what the registrant entered. It can be incomplete, it grows as a trial opens sites, and a
withdrawn trial usually lists none, so the page counts trials per country, never sites.

Writes data/raw/ctgov/sites-<YYYY-MM-DD>.json: {"scope": ..., "trials": {nct: {"n": sites, "c": {country: sites},
"us": {state: sites}}}}. A trial with no listed site is present with n = 0.
Run: uv run python -m ingest.ctgov_sites
"""
import json
import sys
import time
from collections import Counter
from datetime import date
from pathlib import Path

import requests

from ingest.ctgov import API, SCOPE

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "ctgov"
FIELDS = "NCTId,LocationCountry,LocationState"


def compact(study):
    p = study["protocolSection"]
    locs = p.get("contactsLocationsModule", {}).get("locations", [])
    countries = Counter(l["country"] for l in locs if l.get("country"))
    states = Counter(l["state"] for l in locs if l.get("country") == "United States" and l.get("state"))
    rec = {"n": len(locs), "c": dict(countries)}
    if states:
        rec["us"] = dict(states)
    return p["identificationModule"]["nctId"], rec


def run():
    params = {"filter.advanced": SCOPE, "fields": FIELDS, "pageSize": 1000, "countTotal": "true"}
    trials, total = {}, None
    while True:
        for attempt in range(6):
            r = requests.get(API, params=params, timeout=120)
            if r.status_code == 200:
                break
            time.sleep(2 ** attempt * 5)
        r.raise_for_status()
        j = r.json()
        total = total or j.get("totalCount")
        for s in j["studies"]:
            k, v = compact(s)
            trials[k] = v
        print(f"{len(trials)}/{total}", file=sys.stderr, flush=True)
        if not (tok := j.get("nextPageToken")):
            break
        params["pageToken"] = tok
        time.sleep(1.3)  # stay under ~50 requests/minute
    if total and len(trials) < 0.95 * total:
        sys.exit(f"sites: {len(trials)} of {total} studies, refusing to write a partial snapshot")
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"sites-{date.today().isoformat()}.json"
    path.write_text(json.dumps({"scope": SCOPE, "trials": trials}, separators=(",", ":")))
    return path


if __name__ == "__main__":
    print(run())
