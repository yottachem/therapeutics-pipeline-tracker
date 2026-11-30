"""Biomarker-selected trials: per drug type, the share of trials whose eligibility criteria name a biomarker from
FDA's companion diagnostic list, which biomarkers, and which assay platforms the criteria name.

Inputs: latest data/raw/ctgov/eligibility-*.json and data/cache/eligibility_text.json (ingest.ctgov_biomarkers),
taxonomy/biomarkers.yaml, data/cache/trials.parquet (classified trials).

A trial counts for a biomarker or assay when one of its phrases is in the eligibility criteria text (CT.gov's
search, which expands synonyms, only supplies candidates). Matching: whole words, optional plural s; phrases
with no lowercase letters (FISH, MSS, TMB, NGS) are case-sensitive, so "fish allergy" does not count. A match does
not count when it names a drug class or a condition on prior therapy ("anti-HER2", "EZH2 inhibitor",
"CLDN18.2-targeted", "if KRAS wild-type"; biomarkers only), or sits on a criteria line that does not select on it
(NOT_SELECTION_*: "regardless of PD-L1 status", "patients with ALK rearrangement must have received a TKI").
Entries can turn these off (drug_context: false, for anti-AAV antibodies), skip criteria lines (exclude_line, e.g.
infection screening for PCR) or require a line to name a genetic marker (require_line, PCR).
Trials: therapeutic, industry-sponsored by default (as in the rest of the project), by start year.

Each biomarker and assay is shown only when its precision sample (precision/biomarker_summary.csv,
precision.score_biomarkers) is at or above 0.9; column shown marks this. The biomarker-selected share is the union
of all biomarker sets, sampled and scored as its own key (any_biomarker).

Writes data/cache/biomarker_matches.json ({kind|key: [nct...]}), data/cache/biomarker_trials.csv (one row per drug
type x biomarker or assay x period) and data/cache/biomarker_selected_share.csv (one row per drug type x period).
Run: uv run python -m transform.biomarker_trials
"""
import json
import re
from functools import cache
from pathlib import Path

import pandas as pd

from ingest.ctgov_biomarkers import TEXT_CACHE, terms

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "cache"
LOW = 0.9  # precision bar, as in precision.score
PERIODS = {"2016-20": range(2016, 2021), "2021-25": range(2021, 2026)}


def phrase_rx(phrases):
    def one(p):
        body = r"[\s-]+".join(re.escape(w) for w in re.split(r"[\s-]+", p))
        flags = "" if re.search(r"[a-z]", p) else "(?-i:"
        return (flags + body + ")" if flags else body) + r"(?:s|es)?(?![\w])"
    return re.compile(r"(?<![\w])(?:" + "|".join(one(p) for p in phrases) + ")", re.I)


# A match does not count when the term names a drug class or a prior-therapy condition, not a test result
DRUG_AFTER = re.compile(r"^[\s-]{0,2}(?:\w+[\s-]+){0,2}?(?:inhibitors?|TKIs?|tyrosine kinase inhibitors?|-?targeted|"
                        r"targeting|directed|ADCs?|antibody[- ]drug conjugates?|CAR[- ]?T|bispecific|"
                        r"monoclonal antibod(?:y|ies)|therap(?:y|ies)\b(?! ?(?:selection|eligibility)))", re.I)
DRUG_BEFORE = re.compile(r"(?:\banti[\s-]?|targeting\s+(?:[\w-]+\s+){0,3}\(?|against\s+|\bif\s+(?:\w+\s+){0,2}|"
                         r"\bunless\s+(?:\w+\s+){0,2})$", re.I)

# A biomarker named on a criteria line that does not select on it (checked when drug_context):
# - status irrelevant, just before the term: "regardless of PIK3CA mutation status", "may have ANY PD-L1 expression"
# - testing optional or retrospective: "(not mandatory)" or "not an eligibility criterion" on the line, "(optional)"
#   just after the term
# - prior-therapy conditions for patients who have it: a conditional cue before "must have received/progressed/..."
#   ("subjects with a known ALK translocation must have received ..."); "Documentation of FGFR2 alteration and must
#   have failed ..." still counts, as the line requires the alteration
NOT_SELECTION_BEFORE = re.compile(r"(?:irrespective|regardless) of\b[^.;]{0,60}$|\bany\s+$|\bco-?existing\b[^.;]{0,60}$",
                                  re.I)
NOT_SELECTION_LINE = re.compile(
    r"\(not mandatory\)|not required to enroll|not an eligibility|evaluated retrospectively|"
    r"permitted to have received|not treated with the appropriate|progression must have occurred|"
    r"previous lines of ther|eligible if (?:\w+\s+){0,3}(?:failed|relapsed|progressed|refractory)|"
    r"\bis (?:strongly )?recommended|\bis permissible|(?:inhibitors?|TKIs?|agents?|therap(?:y|ies))\)?\s+directed against|"
    r"\b(?:with|harbou?ring|known|presence of|positive|mutant|mutated|if)\b.*\b(?:must|should) have (?:also )?"
    r"(?:received|been (?:previously )?treated|progressed|failed|been intolerant)|"
    # a therapy given to the patients who have the marker: "PARP inhibitor for patients with gBRCA mutations",
    # "cetuximab or panitumumab for patients who had KRAS wild-type tumours", "trastuzumab in case of HER2 positive"
    r"\b(?:prior|previous|received|treated with|treatment with|regimens?)\b[^.;]{0,80}\b(?:for (?:patients|participants|"
    r"subjects) (?:with|who)|in case of|when indicated)\b|"
    r"\boptional (?:genetic|research|exploratory|biomarker)|^\W*if available\b", re.I)
NOT_SELECTION_AFTER = re.compile(r"^[^.;]{0,80}\(optional\)", re.I)


def counting_match(text, rx, drug_context=True, not_selection=True, exclude_line=None, require_line=None):
    """First match of rx in text that counts: not a drug-class or conditional use (when drug_context), not on a
    line that does not select on it (when not_selection), not on a line matching exclude_line, and on a line
    matching require_line when given. None when none counts."""
    for m in rx.finditer(text):
        if drug_context and (DRUG_AFTER.match(text[m.end():m.end() + 40])
                             or DRUG_BEFORE.search(text[max(0, m.start() - 45):m.start()])):
            continue
        a, b = text.rfind("\n", 0, m.start()) + 1, text.find("\n", m.end())
        line = text[a: b if b >= 0 else len(text)]
        if (exclude_line and exclude_line.search(line)) or (require_line and not require_line.search(line)):
            continue
        if not_selection and (NOT_SELECTION_BEFORE.search(line[:m.start() - a])
                              or NOT_SELECTION_AFTER.match(line[m.end() - a:]) or NOT_SELECTION_LINE.search(line)):
            continue
        return m
    return None


def rule(kind, v):
    """(regex, drug_context, not_selection, exclude_line, require_line) for one biomarker or assay entry.
    drug_context applies to biomarkers only; the not-selection lines apply to both (entries can turn either off)."""
    rx = {f: re.compile(v[f], re.I) if v.get(f) else None for f in ("exclude_line", "require_line")}
    dc = kind == "biomarkers" and v.get("drug_context", True)
    return (phrase_rx(v["trials"]), dc, v.get("not_selection", dc or kind == "assays"),
            rx["exclude_line"], rx["require_line"])


@cache
def texts():
    return json.loads(TEXT_CACHE.read_text())


def matched():
    snap = sorted((ROOT / "data" / "raw" / "ctgov").glob("eligibility-*.json"))[-1]
    d = json.loads(snap.read_text())
    t, tx = terms(), texts()
    out = {}
    for kind in ("biomarkers", "assays"):
        for k, v in d[kind].items():
            if k not in t[kind] or not t[kind][k].get("trials"):
                continue
            r = rule(kind, t[kind][k])
            out[f"{kind}|{k}"] = sorted(i for i in v["ncts"] if i in tx and counting_match(tx[i], *r))
    return out


def period(start):
    y = int(str(start)[:4]) if start else None
    return next((p for p, r in PERIODS.items() if y in r), None)


def build(industry=True):
    m = matched()
    tr = pd.read_parquet(OUT / "trials.parquet")
    tr = tr[tr.therapeutic & (tr.sponsor_class.eq("INDUSTRY") if industry else True)].copy()
    tr["period"] = tr.start.map(period)
    tr = tr[tr.period.notna()]
    tr["drug_type"] = tr.drug_types.str.split("|")
    tr = tr.explode("drug_type")
    t = terms()
    sel = set().union(*(set(v) for k, v in m.items() if k.startswith("biomarkers|")))
    tr["selected"] = tr.nct.isin(sel)
    base = tr.groupby(["drug_type", "period"]).agg(trials=("nct", "nunique"),
                                                    biomarker_selected=("selected", "sum")).reset_index()
    rows = []
    for key, ids in m.items():
        kind, k = key.split("|")
        g = tr[tr.nct.isin(set(ids))].groupby(["drug_type", "period"]).nct.nunique()
        for (dt, p), n in g.items():
            rows.append({"drug_type": dt, "period": p, "kind": kind[:-1], "key": k,
                         "label": t[kind][k]["label"], "trials_naming": n})
    df = pd.DataFrame(rows).merge(base, on=["drug_type", "period"], how="left")
    df["share_of_type"] = (df.trials_naming / df.trials).round(4)
    base["share_selected"] = (base.biomarker_selected / base.trials).round(4)
    prec = precision()
    df["precision"] = [prec.get((f"{a}s", k)) for a, k in zip(df.kind, df.key)]
    df["shown"] = df.precision.ge(LOW)
    base["precision"] = prec.get(("union", "any_biomarker"))
    base["shown"] = base.precision.ge(LOW)
    return m, df, base


def precision():
    """{(kind, key): precision} from the scored sample; keys without a sample are missing (not shown)."""
    f = ROOT / "precision" / "biomarker_summary.csv"
    s = pd.read_csv(f) if f.exists() else pd.DataFrame(columns=["kind", "key", "precision"])
    return {(a, k): p for a, k, p in zip(s.kind, s.key, s.precision)}


def main():
    m, df, base = build()
    (OUT / "biomarker_matches.json").write_text(json.dumps(m))
    df.to_csv(OUT / "biomarker_trials.csv", index=False)
    base.to_csv(OUT / "biomarker_selected_share.csv", index=False)
    n = {k: len(v) for k, v in m.items()}
    print(json.dumps(n, indent=0)[:2000])
    print(f"{len(df)} rows -> biomarker_trials.csv; {len(base)} drug type x period rows -> biomarker_selected_share.csv")


if __name__ == "__main__":
    main()
