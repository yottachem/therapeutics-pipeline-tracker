"""Molecular targets for the novel FDA approvals the site lists, from ChEMBL's curated drug mechanisms.

For each approved ingredient (data/cache/approvals.parquet, novel approvals since 2010 with a drug type):
1. Name to molecule, exact only, as ingest.chembl_codes does: preferred name, then synonym, case-insensitive.
   The name is tried as FDA lists it, then without the four-letter biologic suffix ("enfortumab vedotin-ejfv"),
   a salt ("ROLAPITANT HYDROCHLORIDE"), or the hyphen in an isotope ("LUTETIUM LU-177"). Every match must
   collapse to one parent molecule, or the ingredient is "ambiguous" and gets no target.
2. Parent molecule to mechanisms (ChEMBL /mechanism, every salt form's): action type, ChEMBL's mechanism text and the target.
3. Target to gene symbols (ChEMBL /target components), so the page can print "PCSK9" and keep the full text
   ("Subtilisin/kexin type 9 inhibitor") for the hover.
A combination ("GLECAPREVIR; PIBRENTASVIR") is resolved part by part.

Cache: data/cache/chembl_targets.json {"ingredients": {name: {status, parts: [{name, status, chembl_id,
mechanisms: [{action, moa, target}]}], checked}}, "targets": {target_id: {name, type, genes}}}. Carried in the
snapshot (ingest.archive.STATE). Monthly runs look up only new ingredients; misses are retried after 90 days
and found ones re-read after a year, since ChEMBL adds and revises mechanisms each release.

Run: uv run python -m ingest.chembl_targets
"""
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "cache" / "chembl_targets.json"
API = "https://www.ebi.ac.uk/chembl/api/data"
FIRST_YEAR = 2010
WORKERS = 6
RETRY_MISS, RETRY_FOUND = timedelta(days=90), timedelta(days=365)
SUFFIX = re.compile(r"-[a-z]{4}$")
SALT = re.compile(r"\s+(hydrochloride|dihydrochloride|hydrobromide|hcl|sodium|disodium|potassium|calcium|magnesium|"
                  r"meglumine|mesylate|dimesylate|maleate|tartrate|bitartrate|citrate|sulfate|sulphate|phosphate|"
                  r"acetate|besylate|succinate|fumarate|hemifumarate|bromide|chloride|tosylate|tromethamine|"
                  r"monohydrate|dihydrate|trihydrate|hemihydrate|anhydrous|lysine|choline|olamine|ditosylate)\b", re.I)
HEADERS = {"Accept": "application/json"}


def get(path, **params):
    for attempt in range(5):
        try:
            r = requests.get(f"{API}/{path}", params=params, headers=HEADERS, timeout=60)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 404:
                return None
        except requests.RequestException:
            pass
        time.sleep(3 * 2 ** attempt)
    raise RuntimeError(f"ChEMBL {path} {params} failed")


def parts(ingredient):
    return [p.strip() for p in re.split(r"\s*;\s*", ingredient) if p.strip()]


def variants(name):
    """Spellings to try, most literal first."""
    out = [name]
    for f in (lambda s: SUFFIX.sub("", s), lambda s: SALT.sub("", s).strip(),
              lambda s: re.sub(r"\b([A-Za-z]{1,2})-(\d{2,3})\b", r"\1 \2", s)):
        v = f(out[-1])
        if v and v not in out:
            out.append(v)
    return out


def parent(m):
    return (m.get("molecule_hierarchy") or {}).get("parent_chembl_id") or m["molecule_chembl_id"]


def resolve(name):
    """(status, chembl_id) for one ingredient part."""
    for v in variants(name):
        for field in ("pref_name__iexact", "molecule_synonyms__molecule_synonym__iexact"):
            ms = (get("molecule.json", **{field: v, "limit": 20}) or {}).get("molecules") or []
            ids = {parent(m) for m in ms}
            if len(ids) == 1:
                return "resolved", ids.pop()
            if len(ids) > 1:
                return "ambiguous", None
    return "not_found", None


def mechanisms(chembl_id):
    """By parent: ChEMBL files a mechanism under the form it was curated from, often a salt (cariprazine's sits
    on the hydrochloride), so asking by the molecule's own id misses it."""
    ms = (get("mechanism.json", parent_molecule_chembl_id=chembl_id, limit=50) or {}).get("mechanisms") or []
    out = []
    for m in ms:
        r = {"action": m.get("action_type"), "moa": m.get("mechanism_of_action"), "target": m.get("target_chembl_id")}
        if r not in out:
            out.append(r)
    return out


def target(tid):
    t = get(f"target/{tid}.json") or {}
    genes = []
    for c in t.get("target_components") or []:
        for s in c.get("target_component_synonyms") or []:
            if s.get("syn_type") == "GENE_SYMBOL":
                genes.append(s["component_synonym"])
                break
    return {"name": t.get("pref_name"), "type": t.get("target_type"), "genes": genes}


def safe_target(tid):
    try:
        return target(tid)
    except RuntimeError as e:
        print(e, file=sys.stderr)
        return None


def due(rec, today):
    if rec is None:
        return True
    age = today - date.fromisoformat(rec["checked"])
    return age > (RETRY_FOUND if rec["status"] == "resolved" else RETRY_MISS)


def ingredients():
    """This month's novel approvals: the approvals list is rebuilt from the FDA files just fetched (the same local
    build the approvals step runs later), so a new approval gets its target the month it appears."""
    from transform import approvals
    approvals.main()
    a = pd.read_parquet(ROOT / "data" / "cache" / "approvals.parquet")
    a = a[(a.kind == "novel") & (a.year >= FIRST_YEAR) & a.drug_type.notna()]
    return sorted(a.ingredient.dropna().unique())


def lookup(ing):
    """(ingredient, record), or (ingredient, None) when ChEMBL keeps failing: left out of the cache, so the next
    run asks again, and one bad answer does not cost the rest of the run."""
    try:
        return _lookup(ing)
    except RuntimeError as e:
        print(e, file=sys.stderr)
        return ing, None


def _lookup(ing):
    ps = []
    for p in parts(ing):
        st, cid = resolve(p)
        ps.append({"name": p, "status": st, "chembl_id": cid, "mechanisms": mechanisms(cid) if cid else []})
    status = "resolved" if all(p["status"] == "resolved" for p in ps) else \
        "ambiguous" if any(p["status"] == "ambiguous" for p in ps) else "not_found"
    return ing, {"status": status, "parts": ps, "checked": date.today().isoformat()}


def main():
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {"ingredients": {}, "targets": {}}
    today = date.today()
    todo = [i for i in ingredients() if due(cache["ingredients"].get(i), today)]
    print(f"{len(todo)} ingredients to look up", file=sys.stderr)
    # ChEMBL answers one request in about a second; a few at a time keeps a full first run to minutes
    with ThreadPoolExecutor(WORKERS) as pool:
        failed = 0
        for n, (ing, rec) in enumerate(pool.map(lookup, todo), 1):
            if rec is None:
                failed += 1
            else:
                cache["ingredients"][ing] = rec
            if n % 50 == 0 or n == len(todo):
                CACHE.write_text(json.dumps(cache, indent=0))
                print(f"{n}/{len(todo)}", file=sys.stderr, flush=True)
        tids = sorted({m["target"] for r in cache["ingredients"].values() for p in r["parts"]
                       for m in p["mechanisms"] if m["target"]} - set(cache["targets"]))
        for tid, t in zip(tids, pool.map(safe_target, tids)):
            if t is not None:
                cache["targets"][tid] = t
    CACHE.write_text(json.dumps(cache, indent=0))
    st = pd.Series([v["status"] for v in cache["ingredients"].values()]).value_counts().to_dict()
    print(json.dumps(st), f"{len(cache['targets'])} targets", f"{failed} failed, asked again next run")
    if todo and failed > len(todo) / 2:
        sys.exit("ChEMBL failed for most lookups: keeping what was cached, marking the fetch failed")


if __name__ == "__main__":
    main()
