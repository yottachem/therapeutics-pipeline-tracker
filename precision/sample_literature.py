"""Precision sample for the paper demand signal: does a counted paper name the drug type and the test in
the intended sense?

Per test, PER_TEST papers are drawn across its drug-type pairs in proportion to each pair's paper count
(largest remainder), using OpenAlex's seeded sample. Labels in precision/literature_labels.csv carry over
by (pair, work id); only new rows are added. Column current marks rows the current terms still draw;
precision.score_literature scores only those, so old labels stay on file after a term change.

Label rule: "yes" when the title or abstract uses the drug-type term for that modality (a CAR-T paper,
not a CAR insurance paper) and the test term for that measurement (mycoplasma testing or contamination,
not Mycoplasma pneumonia; protein aggregation, not platelet aggregation). A therapeutic-development
context is not required. "no: <reason>" otherwise.

Run: uv run python -m precision.sample_literature [--n N] [test ...]   (only the named tests are redrawn;
     --n draws N per test instead of PER_TEST, to top up a test with few verifiable papers)
"""
import json
import re
import sys
from pathlib import Path

import pandas as pd

from ingest.literature import pair_query, sample, terms

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "precision" / "literature_labels.csv"
PER_TEST = 15
SEED = 20261129


def phrase_re(phrases):
    alts = [r"[\s-]+".join(re.escape(w) for w in re.split(r"[\s-]+", p)) for p in phrases]
    return re.compile(r"(?<![\w])(?:" + "|".join(alts) + r")", re.I)


def around(text, rx, width):
    m = rx.search(text)
    if not m:
        return ""
    i = text.rfind(". ", 0, m.start())
    a = max(i + 2 if i >= 0 else 0, m.start() - width // 2)
    return text[a:a + width]


def snippet(text, a, b, width=170):
    """Where the drug-type term and the test term occur: one window if they share a sentence, else two.
    Empty side = the term is not in the abstract OpenAlex returns (abstract withheld or matched in title)."""
    both = next((s for s in re.split(r"(?<=[.!?])\s+", text) if a.search(s) and b.search(s)), None)
    if both:
        return "BOTH: " + both[:2 * width]
    return f"TYPE: {around(text, a, width)} | TEST: {around(text, b, width)}"


def allocate(counts, n):
    tot = sum(counts.values())
    if not tot:
        return {}
    raw = {k: n * v / tot for k, v in counts.items()}
    out = {k: int(x) for k, x in raw.items()}
    for k in sorted(raw, key=lambda k: raw[k] - out[k], reverse=True)[: n - sum(out.values())]:
        out[k] += 1
    return {k: v for k, v in out.items() if v}


def main(only=(), per_test=PER_TEST):
    snap = sorted((ROOT / "data" / "raw" / "openalex").glob("*.json"))[-1]
    pairs = json.loads(snap.read_text())["pairs"]
    t = terms()
    old = pd.read_csv(OUT, dtype=str) if OUT.exists() else pd.DataFrame(columns=["pair", "work"])
    have = set(zip(old.pair, old.work))
    by_test = {}
    for k, c in pairs.items():
        by_test.setdefault(k.split("|")[1], {})[k] = sum(c.values())
    rows, cost, drawn = [], 0.0, set()
    for test, counts in sorted(by_test.items()):
        if only and test not in only:
            continue
        for k, n in allocate(counts, per_test).items():
            dt = k.split("|")[0]
            works, usd = sample(pair_query(t["drug_types"][dt], t["tests"][test]), n, SEED, k)
            cost += usd
            a, b = phrase_re(t["drug_types"][dt]), phrase_re(t["tests"][test])
            for w in works:
                drawn.add((k, w["id"]))
                if (k, w["id"]) in have:
                    continue
                text = f"{w['title']}. {w['abstract']}"
                rows.append({"pair": k, "test": test, "drug_type": dt, "work": w["id"], "year": w["year"],
                             "title": w["title"][:200], "has_abstract": bool(w["abstract"]),
                             "snippet": snippet(text, a, b), "label": ""})
    new = pd.concat([old, pd.DataFrame(rows)], ignore_index=True)
    prev = new["current"].astype(str).eq("True") if "current" in new else pd.Series(True, index=new.index)
    redrawn = new.test.isin(only) if only else pd.Series(True, index=new.index)
    new["current"] = [(k, w) in drawn if r else p for k, w, r, p in zip(new.pair, new.work, redrawn, prev)]
    new.to_csv(OUT, index=False)
    print(f"{len(rows)} new rows, {len(new)} total, {int(new.current.sum())} drawn by current terms, "
          f"OpenAlex cost ${cost:.3f}")


if __name__ == "__main__":
    a = sys.argv[1:]
    n = int(a[a.index("--n") + 1]) if "--n" in a else PER_TEST
    main({x for x in a if x != "--n" and x != str(n)}, n)
