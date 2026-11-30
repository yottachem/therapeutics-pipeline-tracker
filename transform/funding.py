"""NIH funding per drug type and fiscal year, from the RePORTER snapshot.

Inputs: latest data/raw/reporter/*.jsonl (ingest.funding), precision/funding_summary.csv
(precision.score_funding) when it exists.

Per (drug type, fiscal year): project-years counted once per appl_id, and the award dollars NIH
obligated in that year (RePORTER AwardAmount, which is that fiscal year's funding for the project, not
the value of the whole grant). Per drug type it also carries the administering institutes and the
organizations with the most project-years in RECENT.

Display rule, as in the paper demand signal: a drug type's funding is shown only when its sampled
precision is at least LOW (precision.score); otherwise the row carries status "low_precision" and the
page says so. Types with no search terms (catch-alls, small molecules, hormones and cytokines) never get
a row: status "no_terms".

Writes data/cache/funding.csv (one row per drug type and fiscal year) and data/cache/funding_meta.csv
(one row per drug type: status, precision, top institutes and organizations).
Run: uv run python -m transform.funding
"""
import json
from pathlib import Path

import pandas as pd

from ingest.funding import terms
from precision.score import LOW

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "reporter"
CACHE = ROOT / "data" / "cache"
SUMMARY = ROOT / "precision" / "funding_summary.csv"
OUT = CACHE / "funding.csv"
META = CACHE / "funding_meta.csv"
TOP = 5
RECENT = range(2021, 2026)


def snapshot():
    fs = sorted(RAW.glob("*.jsonl"))
    if not fs:
        raise SystemExit("no RePORTER snapshot: run uv run python -m ingest.funding")
    return fs[-1]


def frame(path=None):
    """One row per (drug type, project-year)."""
    path = path or snapshot()
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    d = pd.DataFrame(rows)
    d["amount"] = pd.to_numeric(d.amount, errors="coerce").fillna(0)
    return d.drop_duplicates(["drug_type", "appl_id", "fy"])


def precision():
    """{drug type: precision} from the labeled sample, empty when nothing has been scored yet."""
    if not SUMMARY.exists():
        return {}
    s = pd.read_csv(SUMMARY)
    s = s[s.level.eq("drug_type") & s.precision.notna()]
    return dict(zip(s.key, s.precision))


def status(dt, prec, has_terms):
    if not has_terms:
        return "no_terms"
    if dt not in prec:
        return "not_scored"
    return "shown" if prec[dt] >= LOW else "low_precision"


LOWER = {"of", "and", "the", "for", "at", "in", "on", "a"}
KEEP = {"NCI", "NIH", "NCATS", "NIAID", "NHLBI", "NIDDK", "NINDS", "NEI", "NIMH", "NIA", "NIDA", "NCCIH",
        "NIBIB", "NIEHS", "NICHD", "NIDCD", "NIDCR", "NIAMS", "NHGRI", "NIGMS", "NLM", "FIC", "CIT",
        "CWRU", "COM", "UC", "UCSF", "UCLA", "UCSD", "USC", "MIT", "NYU", "SUNY", "CUNY", "UAB", "UNC",
        "LSU", "FSU", "OHSU", "MGH", "BWH", "JHU", "VA", "CDC", "FDA", "MD", "PHD", "USA", "II", "III"}


def pretty(name):
    """NIH records organization names in capitals. Title-cased for reading, with acronyms and small words
    left alone, and nothing else changed: these are still NIH's names for the organizations."""
    def word(w):
        a, b = w.rstrip(".,"), w[len(w.rstrip(".,")):]
        if a.upper() in KEEP:
            return a.upper() + b
        if not a.isupper():
            return w
        return ("-".join(word(x) for x in a.split("-")) if "-" in a else
                a.lower() if a.lower() in LOWER else a.capitalize()) + b
    return " ".join(word(w) for w in str(name).split())


def run():
    d = frame()
    d = d.assign(org=d.org.map(pretty))
    prec, term_map = precision(), terms()
    years = sorted(d.fy.unique())
    rows, meta = [], []
    for dt in sorted(set(term_map) | set(d.drug_type)):
        g = d[d.drug_type.eq(dt)]
        st = status(dt, prec, dt in term_map)
        for fy in years:
            y = g[g.fy.eq(fy)]
            rows.append({"drug_type": dt, "fy": int(fy), "projects": int(y.appl_id.nunique()),
                         "amount": int(y.amount.sum()), "status": st})
        rec = g[g.fy.isin(RECENT)]
        top = lambda col: "; ".join(f"{k} ({v})" for k, v in
                                    rec.groupby(col).appl_id.nunique().sort_values(ascending=False).head(TOP).items())
        meta.append({"drug_type": dt, "status": st, "precision": prec.get(dt),
                     "projects_recent": int(rec.appl_id.nunique()), "amount_recent": int(rec.amount.sum()),
                     "institutes": top("ic"), "organizations": top("org"),
                     "terms": "; ".join(term_map.get(dt, []))})
    out, m = pd.DataFrame(rows), pd.DataFrame(meta)
    CACHE.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT, index=False)
    m.to_csv(META, index=False)
    shown = (m.status == "shown").sum()
    print(f"{len(out)} drug type-years from {len(d)} project-years; {shown} of {len(m)} drug types shown "
          f"({', '.join(sorted(set(m.status)))})")
    return out, m


if __name__ == "__main__":
    run()
