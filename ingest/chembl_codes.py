"""Resolve industry code names (e.g. "CP-690,550", "AK112") to ChEMBL molecules.

Exact synonym match only (ChEMBL API `molecule_synonyms__molecule_synonym__in`),
never ChEMBL's fuzzy search, which returned false matches in testing.
A code resolves only when every matching ChEMBL record collapses to one parent
molecule; otherwise it is marked "ambiguous". Codes with no match are "not_found"
and stay flagged for later verification.

Cache: data/cache/chembl_codes.json {code_key: {status, chembl_id, pref_name,
molecule_type, checked}}. Monthly runs query only codes not yet in the cache
(not_found codes are re-tried after 90 days, since ChEMBL adds codes each release).
"""
import json
import re
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "cache" / "chembl_codes.json"
API = "https://www.ebi.ac.uk/chembl/api/data/molecule.json"
# At least 2 letters and 3 digits: shorter tokens ("p53", "IL6") collide with gene and protein names
CODE = re.compile(r"^\s*([A-Za-z]{2,6}[- ]?[A-Za-z]?\d{3,}[A-Za-z0-9,-]*)\b")
RETRY_AFTER = timedelta(days=90)
BATCH = 40


def code_of(name):
    m = CODE.match(name or "")
    return key(m.group(1)) if m else None


def key(code):
    """Comparison key: upper case, no spaces, hyphens or commas."""
    return re.sub(r"[\s,\-]", "", code).upper()


def variants(k):
    """Spellings ChEMBL may store: as-is, and with a hyphen between letters and digits."""
    m = re.match(r"^([A-Z]+)(\d.*)$", k)
    out = {k}
    if m:
        out.add(f"{m.group(1)}-{m.group(2)}")
    return out


def lookup(keys):
    q = sorted({v for k in keys for v in variants(k)})
    for attempt in range(5):
        r = requests.get(API, params={"molecule_synonyms__molecule_synonym__in": ",".join(q), "limit": 1000}, timeout=120)
        if r.status_code == 200:
            break
        time.sleep(5 * 2 ** attempt)
    r.raise_for_status()
    hits = {k: {} for k in keys}
    for m in r.json()["molecules"]:
        parent = (m.get("molecule_hierarchy") or {}).get("parent_chembl_id") or m["molecule_chembl_id"]
        for s in m.get("molecule_synonyms") or []:
            sk = key(s["molecule_synonym"])
            if sk in hits:
                hits[sk][parent] = m
    return hits


def main():
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    iv = pd.read_parquet(ROOT / "data" / "cache" / "interventions.parquet")
    todo = set()
    today = date.today()
    for name in iv[iv.drug_type.isna()].name.dropna().unique():
        k = code_of(name)
        if not k:
            continue
        c = cache.get(k)
        if c is None or (c["status"] == "not_found" and today - date.fromisoformat(c["checked"]) > RETRY_AFTER):
            todo.add(k)
    todo = sorted(todo)
    print(f"{len(todo)} codes to look up", file=sys.stderr)
    for i in range(0, len(todo), BATCH):
        batch = todo[i:i + BATCH]
        for k, found in lookup(batch).items():
            if not found:
                cache[k] = {"status": "not_found", "checked": today.isoformat()}
            elif len(found) > 1:
                cache[k] = {"status": "ambiguous", "chembl_ids": sorted(found), "checked": today.isoformat()}
            else:
                (pid, m), = found.items()
                cache[k] = {"status": "resolved", "chembl_id": pid, "pref_name": m.get("pref_name"),
                            "molecule_type": m.get("molecule_type"), "checked": today.isoformat()}
        CACHE.write_text(json.dumps(cache, indent=0))
        print(f"{min(i + BATCH, len(todo))}/{len(todo)}", file=sys.stderr, flush=True)
        time.sleep(0.5)
    st = pd.Series([v["status"] for v in cache.values()]).value_counts().to_dict()
    print(json.dumps(st))


if __name__ == "__main__":
    main()
