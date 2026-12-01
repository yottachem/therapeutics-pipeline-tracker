"""Precision sample for the NIH funding layer: does a counted project use the drug-type phrase for that
modality?

Per drug type, PER_TYPE project-years are drawn from the RePORTER snapshot with a fixed seed, spread
across fiscal years in proportion to that type's project-years (largest remainder), so the sample looks
like what the layer counts. Abstracts for the drawn projects are fetched from RePORTER and the window
around the matched phrase is written out for labelling.

Label rule, the same sense as the paper demand signal: "yes" when the title or abstract uses the
drug-type phrase for that modality (a CAR-T project, not a CAR insurance project; an AAV gene therapy
project, not an AAV used only as a lab reagent to transduce cells for an unrelated question). A
therapeutic-development context is not required, since NIH funds the underlying science too.
"no: <reason>" otherwise. "unverifiable: <reason>" when no abstract is returned and the title alone does
not settle it.

Labels carry over by (drug type, appl_id, fiscal year); only new draws are added, and column current
marks the rows the present snapshot and terms still draw.

Writes precision/funding_labels.csv.
Run: uv run python -m precision.sample_funding [--n N] [drug_type ...]
"""
import argparse
import re
import time
from pathlib import Path

import pandas as pd
import requests

from ingest.funding import URL, terms
from transform.funding import frame

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "precision" / "funding_labels.csv"
PER_TYPE = 12
SEED = 20261130
WIDTH = 240
PAUSE = 1.0


def phrase_re(phrases):
    """The phrase as RePORTER's own search matches it, so the window shows the evidence it counted.

    Words may be separated by spaces, hyphens, slashes or a closing parenthesis, because an abstract
    usually spells the term out and abbreviates it in passing: "adeno-associated viral (AAV) vectors"
    is the phrase "AAV vectors", "antibody/oligonucleotide conjugates" is "antibody-oligonucleotide
    conjugates", and "CRISPR/Cas9" is "CRISPR-Cas9". Without this the window comes back empty for a
    record the layer did count, which reads like a miss rather than a formatting difference.
    """
    alts = [r"[\s\-/)]+".join(re.escape(w) for w in re.split(r"[\s\-/]+", p)) for p in phrases]
    return re.compile(r"(?<![\w])(?:" + "|".join(alts) + r")", re.I)


def window(text, rx, width=WIDTH):
    """The sentence-ish window around the first phrase hit, or "" when the phrase is not in this text."""
    m = rx.search(text or "")
    if not m:
        return ""
    i = (text or "").rfind(". ", 0, m.start())
    a = max(i + 2 if i >= 0 else 0, m.start() - width // 2)
    return " ".join((text or "")[a:a + width].split())


def abstracts(appl_ids, session):
    """{appl_id: abstract text} for up to 500 projects per request."""
    out = {}
    ids = sorted(set(int(x) for x in appl_ids))
    for i in range(0, len(ids), 500):
        body = {"criteria": {"appl_ids": ids[i:i + 500]},
                "include_fields": ["ApplId", "AbstractText", "ProjectTitle"], "offset": 0, "limit": 500}
        r = session.post(URL, json=body, timeout=120)
        r.raise_for_status()
        for p in r.json()["results"]:
            out[int(p["appl_id"])] = (p.get("abstract_text") or "").strip()
        time.sleep(PAUSE)
    return out


def allocate(counts, n):
    tot = sum(counts.values())
    if not tot:
        return {}
    raw = {k: n * v / tot for k, v in counts.items()}
    out = {k: int(x) for k, x in raw.items()}
    for k in sorted(raw, key=lambda k: raw[k] - out[k], reverse=True)[: n - sum(out.values())]:
        out[k] += 1
    return {k: v for k, v in out.items() if v}


def main(only=(), per_type=PER_TYPE):
    d, t = frame(), terms()
    old = pd.read_csv(OUT, dtype=str) if OUT.exists() else pd.DataFrame(columns=["drug_type", "appl_id", "fy"])
    have = set(zip(old.drug_type, old.appl_id.astype(str), old.fy.astype(str)))
    draws, drawn = [], set()
    for dt, g in d.groupby("drug_type"):
        if only and dt not in only:
            continue
        per_fy = g.groupby("fy").appl_id.nunique().to_dict()
        for fy, n in allocate(per_fy, per_type).items():
            pool = g[g.fy.eq(fy)].sort_values("appl_id")
            draws += list(pool.sample(min(n, len(pool)), random_state=SEED).itertuples())
    session = requests.Session()
    texts = abstracts([r.appl_id for r in draws], session)
    rows = []
    for r in draws:
        key = (r.drug_type, str(r.appl_id), str(r.fy))
        drawn.add(key)
        if key in have:
            continue
        rx = phrase_re(t[r.drug_type])
        abstract = texts.get(int(r.appl_id), "")
        rows.append({"drug_type": r.drug_type, "appl_id": r.appl_id, "fy": r.fy, "ic": r.ic,
                     "activity": r.activity, "amount": r.amount, "terms": "; ".join(r.terms),
                     "title": (r.title or "")[:200], "has_abstract": bool(abstract),
                     "title_hit": window(r.title or "", rx, 160), "abstract_hit": window(abstract, rx),
                     "label": ""})
    new = pd.concat([old, pd.DataFrame(rows)], ignore_index=True)
    prev = new["current"].astype(str).eq("True") if "current" in new else pd.Series(True, index=new.index)
    redrawn = new.drug_type.isin(only) if only else pd.Series(True, index=new.index)
    new["current"] = [(a, str(b), str(c)) in drawn if r else p
                      for a, b, c, r, p in zip(new.drug_type, new.appl_id, new.fy, redrawn, prev)]
    new.to_csv(OUT, index=False)
    print(f"{len(rows)} new rows, {len(new)} total, {int(new.current.sum())} drawn by the current snapshot")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("drug_types", nargs="*")
    ap.add_argument("--n", type=int, default=PER_TYPE)
    a = ap.parse_args()
    main(set(a.drug_types), a.n)
