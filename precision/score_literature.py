"""Precision of the paper demand signal from precision/literature_labels.csv.

Per test: yes / (yes + no) over the labeled papers still drawn by the current terms (column current,
set by precision.sample_literature). Papers are drawn per test in proportion to each pair's count, so
this estimates the share of the test's counted papers that are true co-mentions. Unverifiable rows
(abstract withheld, or the term not in the abstract OpenAlex returns) are left out and their share
reported. 95% interval: Wilson. LOW = the project bar; a test under it is flagged.

Writes precision/literature_summary.csv (one row per test, then one per drug type).
Run: uv run python -m precision.score_literature
"""
import pandas as pd

from precision.score import LOW, wilson
from precision.sample_literature import OUT as LABELS

SUMMARY = LABELS.parent / "literature_summary.csv"


def outcome(label):
    label = str(label)
    return "yes" if label == "y" or label == "yes" else "unverifiable" if label.startswith("unverifiable") else "no"


def score(df, by):
    rows = []
    for k, g in df.groupby(by):
        o = g.label.map(outcome)
        yes, no = (o == "yes").sum(), (o == "no").sum()
        n = yes + no
        p = yes / n if n else None
        lo, hi = wilson(p, n) if n else (None, None)
        rows.append({"level": by, "key": k, "labeled": n, "yes": yes, "precision": round(p, 2) if n else None,
                     "ci_low": lo, "ci_high": hi, "unverifiable": round((o == "unverifiable").mean(), 2),
                     "flag": "low" if n and p < LOW else ""})
    return pd.DataFrame(rows)


def run():
    df = pd.read_csv(LABELS, dtype=str).fillna("")
    if "current" in df:
        df = df[df.current == "True"]
    open_ = (df.label == "").sum()
    out = pd.concat([score(df[df.label != ""], "test"), score(df[df.label != ""], "drug_type")], ignore_index=True)
    out.to_csv(SUMMARY, index=False)
    t = out[out.level == "test"]
    print(f"{len(df)} rows ({open_} unlabeled); {(t.flag == 'low').sum()} of {len(t)} tests under {LOW}")
    print(t.sort_values("precision").to_string(index=False))
    return out


if __name__ == "__main__":
    run()
