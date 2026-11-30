"""Precision sample for the biomarker/assay trial counts: does a counted trial's eligibility criteria use the
term for that biomarker (or assay) as a condition of enrollment?

Per biomarker and per assay, the PER_KEY lowest-ranked trials (stable hash rank, prn) are drawn from the counted set: therapeutic trials whose
criteria text holds a phrase (transform.biomarker_trials.matched). Labels in
precision/biomarker_labels.csv carry over by (kind, key, nct); column current marks rows the current terms draw.

Label rule: "yes" when the criteria require a result for that biomarker to enroll, as inclusion or exclusion
(HER2-positive, EGFR wild-type, MSS, HLA-A*02:01-positive), or for an assay, when they name it as how a
selection marker must be determined (HER2 by IHC or FISH, mutation by NGS). "no: <reason>" otherwise:
prior therapy or drug class only (prior anti-HER2 therapy), another sense (fish allergy, ESR as sedimentation
rate), an assay for safety screening (HIV viral load by PCR, COVID PCR), or the phrase is not in the criteria.

The union of the biomarker sets (any_biomarker: the trials counted as biomarker-selected) is sampled the same way;
label "yes" when the criteria require a result for any listed biomarker. A union trial already labeled "yes" for
some biomarker carries that label.

Run: uv run python -m precision.sample_biomarkers [--n N] [key ...]
"""
import hashlib
import sys
from pathlib import Path

import pandas as pd

from ingest.ctgov_biomarkers import eligibility_text, terms
from transform.biomarker_trials import counting_match, matched, rule

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "precision" / "biomarker_labels.csv"
PER_KEY = 15
SEED = 20261129


def snippet(text, r, width=260):
    """The criteria line holding the first counting match, trimmed around it; "" when none counts."""
    m = counting_match(text, *r)
    if not m:
        return ""
    a = text.rfind("\n", 0, m.start()) + 1
    b = text.find("\n", m.end())
    line = text[a: b if b >= 0 else len(text)].strip()
    i = line.lower().find(m.group(0).lower())
    s = max(0, i - width // 2)
    return ("..." if s else "") + line[s:s + width]


def prn(kind, key, nct):
    """Stable pseudo-random rank: a trial keeps its rank when the counted set changes, so a term change re-draws
    only the trials it adds or removes and labels carry over."""
    return hashlib.sha1(f"{SEED}-{kind}-{key}-{nct}".encode()).hexdigest()


UNION = ("union", "any_biomarker")


def counted():
    """Text-matched trials per biomarker and assay (transform.biomarker_trials.matched), therapeutic only, plus the
    union of the biomarker sets (UNION: the trials counted as biomarker-selected)."""
    tr = pd.read_parquet(ROOT / "data" / "cache" / "trials.parquet", columns=["nct", "therapeutic"])
    ok = set(tr[tr.therapeutic].nct)
    out = {tuple(k.split("|")): sorted(set(v) & ok) for k, v in matched().items()}
    out[UNION] = sorted(set().union(*(v for (kind, _), v in out.items() if kind == "biomarkers")))
    return out


def union_snippet(text, t):
    """For a UNION row: the snippet of the first-placed counting match over all biomarker rules, with its key."""
    best = None
    for k, v in t["biomarkers"].items():
        if not v.get("trials"):
            continue
        r = rule("biomarkers", v)
        m = counting_match(text, *r)
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), k, r)
    return f"[{best[1]}] " + snippet(text, best[2]) if best else ""


def main(only=(), per_key=PER_KEY):
    t = terms()
    sets = counted()
    old = pd.read_csv(OUT, dtype=str) if OUT.exists() else pd.DataFrame(columns=["kind", "key", "nct"])
    old = old[old.label.fillna("") != ""] if "label" in old else old  # drop unlabeled rows of earlier draws
    have = set(zip(old.kind, old.key, old.nct))
    labeled = have
    drawn, picks = set(), {}
    for (kind, k), ids in sets.items():
        if only and k not in only:
            continue
        # trials labeled in earlier rounds that the current terms still count come first (they were a random draw
        # of a superset, so they stay a random sample); the rest are filled by stable rank
        done = [i for i in sorted(ids, key=lambda i: prn(kind, k, i)) if (kind, k, i) in labeled]
        fill = [i for i in sorted(ids, key=lambda i: prn(kind, k, i)) if (kind, k, i) not in labeled]
        picks[(kind, k)] = (done + fill)[:per_key]
    text = eligibility_text(sorted({i for v in picks.values() for i in v}))
    rows, stale = [], 0
    pos = {x: j for j, x in enumerate(zip(old.kind, old.key, old.nct))}
    yes = {n for a, n, lab in zip(old.kind, old.nct, old.label.fillna("")) if a == "biomarkers" and lab == "yes"}
    for (kind, k), ids in picks.items():
        r = rule(kind, t[kind][k]) if (kind, k) != UNION else None
        for i in ids:
            drawn.add((kind, k, i))
            if (kind, k, i) in have:
                # a rule change can move the counted match to another criteria line; the label was decided on the
                # old line, so it is cleared for relabeling
                if r is None:
                    continue
                j, s = old.index[pos[(kind, k, i)]], snippet(text[i], r)
                if s != old.at[j, "snippet"]:
                    old.loc[j, ["snippet", "label"]] = [s, "" if s else "no: phrase not in the criteria"]
                    stale += 1
                continue
            s = snippet(text[i], r) if r else union_snippet(text[i], t)
            # a UNION trial with a "yes" for any biomarker is biomarker-selected; the label carries over
            lab = "yes" if r is None and i in yes else ("" if s else "no: phrase not in the criteria")
            rows.append({"kind": kind, "key": k, "nct": i, "snippet": s, "label": lab})
    new = pd.concat([old, pd.DataFrame(rows)], ignore_index=True)
    prev = new["current"].astype(str).eq("True") if "current" in new else pd.Series(True, index=new.index)
    redrawn = new.key.isin(only) if only else pd.Series(True, index=new.index)
    new["current"] = [(a, b, c) in drawn if r else p for a, b, c, r, p in
                      zip(new.kind, new.key, new.nct, redrawn, prev)]
    new.to_csv(OUT, index=False)
    print(f"{stale} relabel (counted line changed), {len(rows)} new rows, {len(new)} total, {int(new.current.sum())} current, "
          f"{int((new.label.fillna('') == '').sum())} to label")


if __name__ == "__main__":
    a = sys.argv[1:]
    n = int(a[a.index("--n") + 1]) if "--n" in a else PER_KEY
    main({x for x in a if x not in ("--n", str(n))}, n)
