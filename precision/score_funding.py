"""Precision of the NIH funding layer from precision/funding_labels.csv.

Per drug type: yes / (yes + no) over the labeled project-years the current snapshot still draws (column
current, set by precision.sample_funding). Rows labelled unverifiable (no abstract returned and a title
that does not settle it) are left out, and their share is reported, as in the paper demand signal.
95% interval: Wilson. A drug type under LOW (precision.score) is flagged and transform.funding withholds
its figures.

Writes precision/funding_summary.csv (one row per drug type, then one all-types row).
Run: uv run python -m precision.score_funding
"""
import pandas as pd

from precision.sample_funding import OUT as LABELS
from precision.score import LOW, wilson

SUMMARY = LABELS.parent / "funding_summary.csv"


def outcome(label):
    label = str(label).strip().lower()
    return ("yes" if label in ("y", "yes") else
            "unverifiable" if label.startswith("unverifiable") else "no")


def score(df, by, key=None):
    rows = []
    groups = df.groupby(by) if by else [(key, df)]
    for k, g in groups:
        o = g.label.map(outcome)
        yes, no = int((o == "yes").sum()), int((o == "no").sum())
        n = yes + no
        p = yes / n if n else None
        lo, hi = wilson(p, n) if n else (None, None)
        rows.append({"level": by or "all", "key": k, "labeled": n, "yes": yes,
                     "precision": round(p, 2) if n else None, "ci_low": lo, "ci_high": hi,
                     "unverifiable": round(float((o == "unverifiable").mean()), 2),
                     "flag": "low" if n and p < LOW else ""})
    return pd.DataFrame(rows)


def run():
    if not LABELS.exists():
        raise SystemExit("no labels: run uv run python -m precision.sample_funding")
    df = pd.read_csv(LABELS, dtype=str).fillna("")
    if "current" in df:
        df = df[df.current.astype(str).eq("True")]
    open_ = int((df.label == "").sum())
    done = df[df.label != ""]
    out = pd.concat([score(done, "drug_type"), score(done, None, "all")], ignore_index=True)
    out.to_csv(SUMMARY, index=False)
    low = out[(out.level == "drug_type") & out.flag.eq("low")]
    print(f"{len(done)} labeled, {open_} unlabeled; {len(out) - 1} drug types scored, {len(low)} below {LOW}"
          + (f": {', '.join(low.key)}" if len(low) else ""))
    return out


if __name__ == "__main__":
    run()
