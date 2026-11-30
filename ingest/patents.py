"""US patent applications per publication year naming both a drug type and a test (taxonomy/literature_terms.yaml).

Same pairs and terms as ingest/literature.py, matched in title + abstract with lifesci-tools-tracker's
phrase rule (case-insensitive, hyphen/space tolerant, plural s/es).

Corpus: lifesci-tools-tracker's cached PatentsView pre-grant publications (corpus_pregrant.parquet), built
from the USPTO bulk files and scoped to tools and biotech CPC classes (C12Q, C12N, C12M, C07K, C07H, G01N,
G16B, B01L). Drug-composition classes (A61K, A61P) are outside that scope, so the count is "applications
in tools and biotech classes", not all patent activity for the drug type. Published applications, not
grants: about 18 months after filing, so fresher than grants.

Writes data/raw/patents/<YYYY-MM-DD>.json ({corpus, since, types, pairs}) and
data/cache/patent_matches.parquet (pair, id, year) for the precision sample.
Run: uv run python -m ingest.patents
"""
import json
import os
import re
from datetime import date
from pathlib import Path

import pandas as pd

from ingest.literature import SINCE, pairs

ROOT = Path(__file__).resolve().parents[1]
CORPUS = Path(os.environ.get("TOOLS_TRACKER_USPTO", Path.home() / "code" / "lifesci-tools-tracker" / "data" / "cache" / "uspto"))
MATCHES = ROOT / "data" / "cache" / "patent_matches.parquet"


def phrase_regex(phrases):
    """lifesci-tools-tracker ingest/uspto.phrase_regex, OR-ed over phrases."""
    alts = [r"[\s-]+".join(re.escape(w) for w in re.split(r"[\s-]+", p.strip())) for p in phrases]
    return re.compile(r"(?<![\w-])(?:" + "|".join(alts) + r")(?:s|es)?(?![\w-])", re.IGNORECASE)


def corpus():
    d = pd.read_parquet(CORPUS / "corpus_pregrant.parquet", columns=["id", "date", "title", "abstract"])
    d = d[d.date >= f"{SINCE}-01-01"].reset_index(drop=True)
    d["year"] = d.date.str[:4].astype(int)
    d["text"] = d.title.fillna("") + ". " + d.abstract.fillna("")
    return d


def stamp():
    p = CORPUS / "corpus_pregrant.stamp.json"
    return json.loads(p.read_text()) if p.exists() else {}


def run():
    ps, t = pairs()
    d = corpus()
    hit = {}
    for side, names in (("drug_types", {dt for dt, _ in ps}), ("tests", {test for _, test in ps})):
        for k in sorted(names):
            hit[(side, k)] = d.text.str.contains(phrase_regex(t[side][k]))
    out = {"corpus": {"file": "lifesci-tools-tracker corpus_pregrant.parquet", "source_stamps": stamp(),
                      "last_publication": d.date.max(), "documents": len(d)},
           "since": SINCE, "types": {}, "pairs": {}}
    for dt in sorted({dt for dt, _ in ps}):
        out["types"][dt] = {int(y): int(n) for y, n in d[hit[("drug_types", dt)]].year.value_counts().sort_index().items()}
    rows = []
    for dt, test in ps:
        m = d[hit[("drug_types", dt)] & hit[("tests", test)]]
        k = f"{dt}|{test}"
        out["pairs"][k] = {int(y): int(n) for y, n in m.year.value_counts().sort_index().items()}
        rows += [{"pair": k, "id": i, "year": y} for i, y in zip(m.id, m.year)]
    raw = ROOT / "data" / "raw" / "patents"
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / f"{date.today().isoformat()}.json"
    path.write_text(json.dumps(out, indent=1, sort_keys=True))
    pd.DataFrame(rows, columns=["pair", "id", "year"]).to_parquet(MATCHES, index=False)
    total = sum(sum(v.values()) for v in out["pairs"].values())
    zero = sum(1 for v in out["pairs"].values() if not v)
    print(f"{len(ps)} pairs over {len(d)} applications: {total} pair matches, {zero} pairs with none")
    return path


if __name__ == "__main__":
    print(run())
