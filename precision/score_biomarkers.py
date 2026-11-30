"""Score the biomarker/assay trial-count precision sample (precision/biomarker_labels.csv, current rows only).

Per key: labeled n, yes count, precision and the Wilson 95% interval; low = precision under LOW (0.9, as in the
rest of the project). Writes precision/biomarker_summary.csv.
Run: uv run python -m precision.score_biomarkers
"""
from pathlib import Path

import pandas as pd

from precision.score import LOW, wilson

ROOT = Path(__file__).resolve().parents[1]
LABELS = ROOT / "precision" / "biomarker_labels.csv"
OUT = ROOT / "precision" / "biomarker_summary.csv"


def run():
    d = pd.read_csv(LABELS, dtype=str).fillna("")
    d = d[d.current.eq("True") & d.label.ne("")]
    rows = []
    for (kind, key), g in d.groupby(["kind", "key"]):
        n, y = len(g), int(g.label.eq("yes").sum())
        lo, hi = wilson(y / n, n)
        rows.append({"kind": kind, "key": key, "n": n, "yes": y, "precision": round(y / n, 3),
                     "ci_low": lo, "ci_high": hi, "low": y / n < LOW,
                     "misses": "; ".join(sorted(set(g.label[g.label.ne("yes")].str.removeprefix("no: "))))})
    s = pd.DataFrame(rows).sort_values(["low", "precision"], ascending=[False, True])
    s.to_csv(OUT, index=False)
    return s


if __name__ == "__main__":
    s = run()
    print(s.drop(columns="misses").to_string(index=False))
    print(f"{int((~s.low).sum())} of {len(s)} keys at or above {LOW}")
