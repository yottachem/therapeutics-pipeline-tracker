"""NIH RePORTER: funded projects whose title or abstract names a drug type, by fiscal year.

One record per (drug type, project-year): appl_id, fiscal year, award amount, activity code, administering
IC, organization, project title and the drug-type terms it matched. Terms come from
taxonomy/literature_terms.yaml (drug_types), the same curated phrases the paper demand signal uses, so a
term change moves both layers together. Catch-all types have no terms and therefore no funding row.

Quoted phrases are exact in this API ("antibody-drug conjugate" and "antibody-drug conjugates" are
different searches), which is why each type carries singular and plural variants; records are
deduplicated per drug type by appl_id, with every matching term kept.

Writes data/raw/reporter/<YYYY-MM-DD>.jsonl, one record per line. A run is resumable: finished
(term, fiscal year) pairs are recorded in data/cache/reporter_progress.json and skipped, so a run that
stops partway continues where it left off and nothing is fetched twice. The record names the snapshot it
belongs to and counts only for that file: a later day's run starts a fresh snapshot and fetches everything
(on 2026-12-04 the restored 11-30 record skipped every pair and left an empty snapshot).

Run: uv run python -m ingest.funding [--years 2010-2026]
"""
import argparse
import json
import time
from datetime import date
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
URL = "https://api.reporter.nih.gov/v2/projects/search"
OUT = ROOT / "data" / "raw" / "reporter"
PROGRESS = ROOT / "data" / "cache" / "reporter_progress.json"
FIELDS = ["ApplId", "CoreProjectNum", "FiscalYear", "AwardAmount", "ActivityCode", "AgencyIcAdmin",
          "Organization", "ProjectTitle"]
PAGE = 500
OFFSET_CAP = 14_999  # the API refuses offsets beyond this
PAUSE = 1.0  # RePORTER asks for one request per second


def terms():
    """{drug type: [phrase, ...]} for the types that have search terms."""
    t = yaml.safe_load((ROOT / "taxonomy" / "literature_terms.yaml").read_text())
    return {k: v for k, v in (t.get("drug_types") or {}).items() if v}


def search(term, fy, session):
    """Every project-year for one exact phrase in one fiscal year."""
    rows, offset = [], 0
    while True:
        body = {"criteria": {"advanced_text_search": {"operator": "and",
                                                      "search_field": "projecttitle,abstracttext",
                                                      "search_text": f'"{term}"'},
                             "fiscal_years": [fy]},
                "include_fields": FIELDS, "offset": offset, "limit": PAGE}
        r = session.post(URL, json=body, timeout=120)
        r.raise_for_status()
        d = r.json()
        rows += d["results"]
        time.sleep(PAUSE)
        offset += PAGE
        if offset >= d["meta"]["total"] or offset > OFFSET_CAP:
            return rows, int(d["meta"]["total"])


def record(drug_type, p, term):
    return {"drug_type": drug_type, "appl_id": p["appl_id"], "core": p.get("core_project_num"),
            "fy": p["fiscal_year"], "amount": p.get("award_amount") or 0,
            "activity": p.get("activity_code"), "ic": (p.get("agency_ic_admin") or {}).get("abbreviation"),
            "org": (p.get("organization") or {}).get("org_name"), "title": p.get("project_title"),
            "terms": [term]}


def run(years):
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{date.today().isoformat()}.jsonl"
    done = progress(path)
    rows = {}
    if path.exists():  # resume: fold the lines already written back in
        for line in path.read_text().splitlines():
            r = json.loads(line)
            rows[(r["drug_type"], r["appl_id"])] = r
    session = requests.Session()
    todo = [(dt, term, fy) for dt, ts in sorted(terms().items()) for term in ts for fy in years]
    pending = [k for k in todo if f"{k[1]}|{k[2]}" not in done]
    print(f"{len(todo)} term-years, {len(todo) - len(pending)} already done, {len(pending)} to fetch")
    for i, (dt, term, fy) in enumerate(pending, 1):
        hits, total = search(term, fy, session)
        for p in hits:
            key = (dt, p["appl_id"])
            if key in rows:
                if term not in rows[key]["terms"]:
                    rows[key]["terms"].append(term)
            else:
                rows[key] = record(dt, p, term)
        done.add(f"{term}|{fy}")
        if i % 25 == 0 or i == len(pending):
            write(path, rows)
            save_progress(path, done)
            print(f"  {i}/{len(pending)}  {dt} {fy} \"{term}\" {total} hits, {len(rows)} records", flush=True)
    write(path, rows)
    save_progress(path, done)
    print(f"{len(rows)} records over {len({r['drug_type'] for r in rows.values()})} drug types -> {path}")
    return path


def progress(path):
    """Finished (term, fiscal year) pairs for this snapshot; empty when the record is another file's."""
    if not (PROGRESS.exists() and path.exists()):
        return set()
    p = json.loads(PROGRESS.read_text())
    return set(p["done"]) if isinstance(p, dict) and p.get("file") == path.name else set()


def save_progress(path, done):
    PROGRESS.write_text(json.dumps({"file": path.name, "done": sorted(done)}))


def write(path, rows):
    path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in
                            sorted(rows.values(), key=lambda r: (r["drug_type"], r["fy"], r["appl_id"]))))


def parse_years(s):
    a, b = (int(x) for x in s.split("-"))
    return list(range(a, b + 1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", default="2010-2026", type=parse_years)
    print(run(ap.parse_args().years))
