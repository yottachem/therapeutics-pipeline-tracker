"""OpenAlex: papers per publication year naming both a drug type and a test (taxonomy/literature_terms.yaml).

One query per (drug type, test) pair in the tests layer (transform/tests_layer.matrix), plus one per drug
type alone (the denominator: all papers naming the drug type). Title + abstract only, so the paper is
about the pair, not a methods-section mention. Scholarly work types only (TYPES), as in lifesci-tools-tracker.

Key: OPENALEX_API_KEY or Keychain item openalex-api-key (shared with lifesci-tools-tracker). The key
travels in the URL, so errors are re-raised without it. No contact email is sent.

Writes data/raw/openalex/<YYYY-MM-DD>.json. Each query's counts are cached by query text in
data/cache/openalex_counts.json and reused for MAX_AGE_DAYS, so a run stopped by the daily budget resumes
and a term change re-queries only the pairs it touches.
Run: uv run python -m ingest.literature
"""
import json
import os
import subprocess
import time
from datetime import date
from functools import cache
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
URL = "https://api.openalex.org/works"
TYPES = ("article", "review", "preprint", "conference-abstract", "conference-paper", "book-chapter",
         "book", "dissertation", "editorial", "letter")
SINCE = 2010
CACHE = ROOT / "data" / "cache" / "openalex_counts.json"
MAX_AGE_DAYS = 7


@cache
def key():
    if v := os.environ.get("OPENALEX_API_KEY"):
        return v
    try:
        r = subprocess.run(["security", "find-generic-password", "-s", "openalex-api-key", "-w"], capture_output=True, text=True)
    except FileNotFoundError:
        return None
    return r.stdout.strip() or None


def terms():
    return yaml.safe_load((ROOT / "taxonomy" / "literature_terms.yaml").read_text())


def any_of(phrases):
    return "(" + " OR ".join(f'"{p}"' for p in phrases) + ")"


def pair_query(type_terms, test_terms=None):
    return any_of(type_terms) if test_terms is None else f"{any_of(type_terms)} AND {any_of(test_terms)}"


def works_filter(query):
    return f"type:{'|'.join(TYPES)},publication_year:>{SINCE - 1},title_and_abstract.search:{query}"


def get(params, what):
    """GET /works with the key; backs off on the burst limit (429). Errors name `what`, never the URL."""
    params = dict(params)
    if k := key():
        params["api_key"] = k
    for attempt in range(6):
        try:
            r = requests.get(URL, params=params, timeout=60)
        except requests.RequestException as e:
            raise RuntimeError(f"OpenAlex request failed ({type(e).__name__}) for {what}") from None
        if r.status_code != 429:
            break
        if int(r.headers.get("Retry-After", 0)) > 60:
            raise RuntimeError(f"OpenAlex daily budget spent ({what})")
        time.sleep(2 ** attempt)
    if not r.ok:
        raise RuntimeError(f"OpenAlex {r.status_code} for {what}")
    return r.json()


def by_year(query, what):
    d = get({"filter": works_filter(query), "group_by": "publication_year"}, what)
    return {int(g["key"]): g["count"] for g in d["group_by"] if g["key"].isdigit()}, d["meta"].get("cost_usd", 0) or 0


def sample(query, n, seed, what):
    """n works drawn by OpenAlex's seeded sample: id, year, title, abstract (rebuilt from the inverted index)."""
    d = get({"filter": works_filter(query), "sample": n, "seed": seed, "per_page": n,
             "select": "id,publication_year,title,abstract_inverted_index"}, what)
    out = []
    for w in d["results"]:
        inv = w.get("abstract_inverted_index") or {}
        pos = sorted((p, word) for word, ps in inv.items() for p in ps)
        out.append({"id": w["id"].rsplit("/", 1)[-1], "year": w["publication_year"], "title": w.get("title") or "",
                    "abstract": " ".join(word for _, word in pos)})
    return out, d["meta"].get("cost_usd", 0) or 0


def pairs():
    from transform.tests_layer import matrix
    t = terms()
    m = matrix()
    ps = sorted({(r.drug_type, r.test) for r in m.itertuples()})
    skip = set(t.get("exclude_pairs", []))
    return [(dt, test) for dt, test in ps
            if t["drug_types"].get(dt) and t["tests"].get(test) and f"{dt}|{test}" not in skip], t


def run():
    ps, t = pairs()
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    today = date.today()
    out, cost = {"since": SINCE, "types": {}, "pairs": {}}, 0.0

    def counts(query, what):
        nonlocal cost
        hit = cache.get(query)
        if hit and (today - date.fromisoformat(hit["fetched"])).days <= MAX_AGE_DAYS:
            return {int(y): n for y, n in hit["counts"].items()}
        c, usd = by_year(query, what)
        cost += usd
        cache[query] = {"fetched": today.isoformat(), "counts": c}
        CACHE.write_text(json.dumps(cache))
        return c

    for dt in sorted({dt for dt, _ in ps}):
        out["types"][dt] = counts(pair_query(t["drug_types"][dt]), dt)
    for dt, test in ps:
        out["pairs"][f"{dt}|{test}"] = counts(pair_query(t["drug_types"][dt], t["tests"][test]), f"{dt}|{test}")
    d = ROOT / "data" / "raw" / "openalex"
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{date.today().isoformat()}.json"
    path.write_text(json.dumps(out, indent=1, sort_keys=True))
    print(f"{len(ps)} pairs, {len(out['types'])} types, OpenAlex cost ${cost:.3f}")
    return path


if __name__ == "__main__":
    print(run())
