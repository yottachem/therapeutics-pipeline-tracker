"""Precision per drug type from the labeled samples, under the current classifier output.

A sampled row is kept when the current data/cache/interventions.parquet still gives that
(nct, name) the sampled drug type. Rule fixes that move a wrong row to its correct type drop it
from the old type's sample (the remaining rows are still a random sample of what the type keeps
within each pass stratum); rows that newly enter a type need labels from a fresh
precision.sample run (existing labels are kept).

Precision = sum over passes of (stratum share of the type's interventions) x (yes / (yes + no)
in that stratum's kept rows). Unclear rows are left out and reported as coverage. 95% interval:
Wilson on the effective sample (weighted yes count over labeled rows). low = precision under LOW.
Josh's josh_label, where filled, overrides label.
A type with precision_scope: family in the taxonomy (vaccine_other) counts a "no" as correct when
its correct type is in the same family; labels keep the specific type so carry-over still works.

Writes precision/summary.csv and precision/spot_check.csv (flagged + random rows still kept,
not yet in precision/reviewed.csv). `--reviewed YYYY-MM-DD` marks the current spot_check.csv done.

Run: uv run python -m precision.score
"""
import csv
import math
import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "precision"
LOW = 0.9
SKIP = {"summary.csv", "spot_check.csv", "reviewed.csv", "labels_archive.csv"}


TAX = yaml.safe_load((ROOT / "taxonomy" / "drug_types.yaml").read_text())["drug_types"]


def final(r):
    lab = (r.get("josh_label") or "").strip() or r["label"]
    spec = TAX.get(r["drug_type"], {})
    if lab == "no" and spec.get("precision_scope") == "family":
        truth = r["reason"].split(":")[0].split(";")[0].strip()
        if TAX.get(truth, {}).get("family") == spec["family"]:
            return "yes"
    return lab


def wilson(p, n, z=1.96):
    if not n:
        return None, None
    mid, half = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return round((mid - half) / (1 + z * z / n), 2), round((mid + half) / (1 + z * z / n), 2)


def merge_spot_checks():
    path = OUT / "spot_check.csv"
    if not path.exists():
        return
    josh = {(r["drug_type"], r["nct"], r["name"]): r["josh_label"].strip()
            for r in csv.DictReader(open(path)) if r["josh_label"].strip()}
    for dt in {k[0] for k in josh}:
        p = OUT / f"{dt}.csv"
        rows = list(csv.DictReader(open(p)))
        for r in rows:
            r["josh_label"] = josh.get((dt, r["nct"], r["name"]), r["josh_label"])
        with open(p, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)


def reviewed():
    p = OUT / "reviewed.csv"
    return {(r["drug_type"], r["nct"], r["name"]) for r in csv.DictReader(open(p))} if p.exists() else set()


def run():
    merge_spot_checks()
    done = reviewed()
    iv = pd.read_parquet(ROOT / "data" / "cache" / "interventions.parquet")
    current = {(n, m): t for n, m, t in zip(iv.nct, iv.name, iv.drug_type)}
    sizes = iv[iv.drug_type.notna() & (iv.drug_type != "excluded")].groupby(["drug_type", "pass"]).size()
    summary, spot = [], []
    for p in sorted(OUT.glob("*.csv")):
        if p.name in SKIP:
            continue
        rows = list(csv.DictReader(open(p)))
        dt = p.stem
        live = [r for r in rows if current.get((r["nct"], r["name"])) == dt]
        strata = sizes.get(dt, pd.Series(dtype=int))
        total = int(strata.sum())
        prec, labeled, yes_all, no_all = 0.0, 0, 0, 0
        covered = 0
        for ps, n in strata.items():
            s = [r for r in live if r["pass"] == ps]
            yes = sum(final(r) == "yes" for r in s)
            no = sum(final(r) == "no" for r in s)
            yes_all, no_all, labeled = yes_all + yes, no_all + no, labeled + yes + no
            if yes + no:
                prec += n / total * yes / (yes + no)
                covered += n
        prec = round(prec / (covered / total), 3) if covered else None
        lo, hi = wilson(prec, labeled) if prec is not None else (None, None)
        summary.append({"drug_type": dt, "interventions": total, "sampled": len(rows), "kept": len(live),
                        "yes": yes_all, "no": no_all, "unclear": len(live) - yes_all - no_all,
                        "precision": prec, "ci_low": lo, "ci_high": hi,
                        "unweighted": round(yes_all / labeled, 3) if labeled else None,
                        "low": prec is not None and prec < LOW})
        spot += [r for r in live if r["josh_check"] in ("random", "flagged") and (dt, r["nct"], r["name"]) not in done]
    with open(OUT / "summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0]))
        w.writeheader()
        w.writerows(summary)
    if spot:
        with open(OUT / "spot_check.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(spot[0]))
            w.writeheader()
            w.writerows(spot)
    return summary, spot


def mark_reviewed(day):
    merge_spot_checks()
    p, done = OUT / "reviewed.csv", reviewed()
    new = [r for r in csv.DictReader(open(OUT / "spot_check.csv")) if (r["drug_type"], r["nct"], r["name"]) not in done]
    header = not p.exists()
    with open(p, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["drug_type", "nct", "name", "reviewed"])
        if header:
            w.writeheader()
        w.writerows({"drug_type": r["drug_type"], "nct": r["nct"], "name": r["name"], "reviewed": day} for r in new)
    return len(new)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--reviewed"]:
        print(mark_reviewed(sys.argv[2]), "rows marked reviewed")
        sys.exit()
    summary, spot = run()
    for s in sorted(summary, key=lambda s: s["precision"] if s["precision"] is not None else 2):
        print(f"{s['drug_type']:28} kept {s['kept']:2}/{s['sampled']:2}  precision {s['precision']}  "
              f"[{s['ci_low']}, {s['ci_high']}]{'  LOW' if s['low'] else ''}")
    print(len(spot), "spot-check rows -> precision/spot_check.csv")
