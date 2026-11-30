"""Download in-scope ClinicalTrials.gov studies (API v2) to data/raw/ctgov/.

Scope: interventional studies, at least one DRUG / BIOLOGICAL / GENETIC /
COMBINATION_PRODUCT intervention, start date 2010-01-01 or later.
Writes one JSON-lines file per run, one compact record per study.
"""
import json
import sys
import time
from datetime import date
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "ctgov"
API = "https://clinicaltrials.gov/api/v2/studies"
SCOPE = ("AREA[StudyType]INTERVENTIONAL"
         " AND AREA[InterventionType](DRUG OR BIOLOGICAL OR GENETIC OR COMBINATION_PRODUCT)"
         " AND AREA[StartDate]RANGE[2010-01-01,MAX]")
FIELDS = ",".join([
    "protocolSection.identificationModule.nctId",
    "protocolSection.identificationModule.briefTitle",
    "protocolSection.identificationModule.officialTitle",
    "protocolSection.statusModule.overallStatus",
    "protocolSection.statusModule.startDateStruct",
    "protocolSection.designModule.phases",
    "protocolSection.sponsorCollaboratorsModule.leadSponsor",
    "protocolSection.conditionsModule",
    "protocolSection.armsInterventionsModule.interventions",
    "derivedSection.interventionBrowseModule",
])


def compact(s):
    p, d = s["protocolSection"], s.get("derivedSection", {})
    ib = d.get("interventionBrowseModule", {})
    return {
        "nct": p["identificationModule"]["nctId"],
        "title": p["identificationModule"].get("briefTitle"),
        "official_title": p["identificationModule"].get("officialTitle"),
        "status": p.get("statusModule", {}).get("overallStatus"),
        "start": p.get("statusModule", {}).get("startDateStruct", {}).get("date"),
        "phases": p.get("designModule", {}).get("phases", []),
        "sponsor": p.get("sponsorCollaboratorsModule", {}).get("leadSponsor", {}),
        "conditions": p.get("conditionsModule", {}).get("conditions", []),
        "keywords": p.get("conditionsModule", {}).get("keywords", []),
        "interventions": [
            {k: i.get(k) for k in ("type", "name", "description", "otherNames")}
            for i in p.get("armsInterventionsModule", {}).get("interventions", [])
        ],
        "mesh": [m.get("term") for m in ib.get("meshes", [])],
        "mesh_ancestors": [m.get("term") for m in ib.get("ancestors", [])],
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / f"studies-{date.today().isoformat()}.jsonl"
    params = {"filter.advanced": SCOPE, "fields": FIELDS, "pageSize": 1000, "countTotal": "true"}
    n, token, total = 0, None, None
    with out.open("w") as f:
        while True:
            if token:
                params["pageToken"] = token
            for attempt in range(6):
                r = requests.get(API, params=params, timeout=120)
                if r.status_code == 200:
                    break
                time.sleep(2 ** attempt * 5)
            r.raise_for_status()
            j = r.json()
            total = total or j.get("totalCount")
            for s in j["studies"]:
                f.write(json.dumps(compact(s)) + "\n")
                n += 1
            print(f"{n}/{total}", file=sys.stderr, flush=True)
            token = j.get("nextPageToken")
            if not token:
                break
            time.sleep(1.3)  # stay under ~50 requests/minute
    print(f"wrote {n} studies to {out}")


if __name__ == "__main__":
    main()
