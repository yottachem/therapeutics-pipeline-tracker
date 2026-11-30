"""Paper demand signal per (drug type, test): papers naming both, by period, with a display rule.

Inputs: latest data/raw/openalex/*.json (ingest.literature), precision/literature_summary.csv
(precision.score_literature), data/cache/test_matrix.csv (transform.tests_layer).

Per pair: papers in EARLY and RECENT (title + abstract co-mentions, scholarly types), change between
them (full strength on an EARLY base of at least MIN_RECENT papers, lower strength on MIN_BASE_LOW to
MIN_RECENT - 1, none below, so a small base does not read as a surge), and the pair's share of all papers naming the drug type in RECENT (so a busy type does not
dominate by size alone). What the page shows is the count, labeled as a proxy for research activity
on that test in that drug type, not sales or testing volume.

Shown only when both hold, else status says why:
- the test's sampled precision is at least LOW (precision.score), and
- the pair has at least MIN_RECENT papers in RECENT (smaller counts swing on a few papers).
Pairs with no terms (catch-all types) or excluded in taxonomy/literature_terms.yaml get status no_terms.

Writes data/cache/demand.csv.
Run: uv run python -m transform.demand
"""
import json
from pathlib import Path

import pandas as pd

from ingest.literature import terms
from precision.score import LOW

ROOT = Path(__file__).resolve().parents[1]
EARLY, RECENT = range(2016, 2021), range(2021, 2026)
MIN_RECENT = 20
MIN_BASE_LOW = 15  # change on a 2016-20 base of 15-19 is shown, marked lower strength (Josh, 2026-11-29)
OUT = ROOT / "data" / "cache" / "demand.csv"


def period(counts, years):
    return sum(int(counts.get(str(y), counts.get(y, 0))) for y in years)


def build():
    snap = sorted((ROOT / "data" / "raw" / "openalex").glob("*.json"))[-1]
    d = json.loads(snap.read_text())
    prec = pd.read_csv(ROOT / "precision" / "literature_summary.csv")
    prec = prec[prec.level == "test"].set_index("key")
    m = pd.read_csv(ROOT / "data" / "cache" / "test_matrix.csv")
    skip = set(terms().get("exclude_pairs", []))
    rows = []
    for (dt, test), g in m.groupby(["drug_type", "test"]):
        k = f"{dt}|{test}"
        r = {"drug_type": dt, "family": g.family.iloc[0], "test": test, "test_label": g.test_label.iloc[0],
             "method": g.method.iloc[0], "tracker": g.tracker.iloc[0]}
        if k not in d["pairs"] or k in skip:
            rows.append({**r, "status": "no_terms"})
            continue
        c, tot = d["pairs"][k], d["types"][dt]
        early, recent, type_recent = period(c, EARLY), period(c, RECENT), period(tot, RECENT)
        p = prec.precision.get(test)
        status = ("low_precision" if pd.isna(p) or p < LOW else
                  "too_few_papers" if recent < MIN_RECENT else "shown")
        rows.append({**r, "papers_early": early, "papers_recent": recent,
                     "change": round(recent / early - 1, 2) if early >= MIN_BASE_LOW else None,
                     "change_strength": "full" if early >= MIN_RECENT else "lower" if early >= MIN_BASE_LOW else None,
                     "share_of_type": round(recent / type_recent, 4) if type_recent else None,
                     "test_precision": p, "precision_low": prec.ci_low.get(test), "status": status,
                     "snapshot": snap.stem})
    return pd.DataFrame(rows)


def main():
    df = build()
    df.to_csv(OUT, index=False)
    print(f"{len(df)} pairs -> {OUT.relative_to(ROOT)}")
    print(df.status.value_counts().to_string())


if __name__ == "__main__":
    main()
