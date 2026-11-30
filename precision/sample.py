"""Precision samples: ~50 classified interventions per drug type.

Sampling unit: one intervention in one trial (the unit every trial count is built from).
Stratified by classifier pass. Name-rule matches dominate and are the most reliable, so the
weaker passes (mesh, chembl, description) are oversampled: each non-empty stratum gets at least
MIN_STRATUM rows (or all of them), the rest is allocated in proportion to stratum size.
precision/score.py weights each stratum back by its true share, so precision stays unbiased.
Types with N or fewer interventions are sampled in full.

Permanent random numbers: each (nct, name) has a fixed pseudo-random number (hash with SEED);
a stratum's sample is its k lowest. After a rule change or a monthly refresh most sampled rows
stay sampled, so labels carry over and only rows that newly enter a stratum need labels.

Label carry-over: a labeled row says what the drug really is (yes = the file's type; no = the
type its reason starts with). Wherever that (nct, name), or a name labeled unanimously, lands
now, the label is derived from that truth (reason starts "carried"). Sources: earlier rounds in
precision/round*/, precision/labels_archive.csv (every labeled row, kept when a row leaves the
sample) and the current files.

Columns:
  drug_type, pass, nct, sponsor_class, name, other_names, description, trial_title, conditions
  label      yes = the drug is this drug type as defined in taxonomy/drug_types.yaml
             no  = a different drug type, or not a drug (correct type in reason)
             unclear = not enough text to decide
  reason     short rationale; for "no", starts with the correct type (e.g. "small_molecule: ...")
  josh_check random = in the random 10% for Josh; flagged = label is no/unclear or a judgment call
  josh_label Josh's label, overrides label when filled

Writes precision/{drug_type}.csv. Existing labels are kept for rows still sampled (same seed),
so re-running after a taxonomy change only adds unlabeled rows for new strata.

Run: uv run python -m precision.sample
"""
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "precision"
CACHE = ROOT / "data" / "cache"
N = 50
MIN_STRATUM = 8
SEED = 20261128
RANDOM_SHARE = 0.10
FIELDS = ["drug_type", "pass", "nct", "sponsor_class", "name", "other_names", "description",
          "trial_title", "conditions", "label", "reason", "josh_check", "josh_label"]


def allocate(sizes):
    """Rows per stratum: at least MIN_STRATUM (or all), remainder proportional, total N."""
    total = sum(sizes.values())
    if total <= N:
        return dict(sizes)
    alloc = {k: min(v, MIN_STRATUM) for k, v in sizes.items()}
    left = N - sum(alloc.values())
    room = {k: v - alloc[k] for k, v in sizes.items() if v > alloc[k]}
    while left > 0 and room:
        tot = sum(sizes[k] for k in room)
        add = {k: max(1, round(left * sizes[k] / tot)) for k in room}
        for k in sorted(add, key=lambda k: -sizes[k]):
            a = min(add[k], room[k], left)
            alloc[k] += a
            room[k] -= a
            left -= a
            if left == 0:
                break
        room = {k: r for k, r in room.items() if r > 0}
    return alloc


def prn(nct, name, salt=""):
    h = hashlib.sha256(f"{SEED}|{salt}|{nct}|{name}".encode()).hexdigest()
    return int(h[:12], 16) / 16 ** 12


def truth_of(r):
    """What a labeled row says the drug is, or None (unclear / unlabeled)."""
    lab = (r.get("josh_label") or "").strip() or r.get("label")
    if lab == "yes":
        return r["drug_type"]
    if lab == "no":
        return r["reason"].split(":")[0].split(";")[0].strip() or None
    return None


ARCHIVE = OUT / "labels_archive.csv"
NOT_TYPES = ("summary.csv", "spot_check.csv", "reviewed.csv", "labels_archive.csv")


def current_rows():
    return [r for p in sorted(OUT.glob("*.csv")) if p.name not in NOT_TYPES for r in csv.DictReader(open(p))]


def archive_labels():
    """Keep every labeled row (latest label wins) before the sample files are rewritten."""
    keep = {(r["drug_type"], r["nct"], r["name"]): r for r in (csv.DictReader(open(ARCHIVE)) if ARCHIVE.exists() else [])}
    keep.update({(r["drug_type"], r["nct"], r["name"]): r for r in current_rows() if r["label"]})
    if keep:
        with open(ARCHIVE, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(keep.values())


def known_truth():
    rows = [r for p in sorted(OUT.glob("round*/*.csv")) if p.name not in NOT_TYPES for r in csv.DictReader(open(p))]
    rows += list(csv.DictReader(open(ARCHIVE))) if ARCHIVE.exists() else []
    rows += current_rows()
    by_key, by_name = {}, defaultdict(set)
    for r in rows:          # later files (current round) win
        t = truth_of(r)
        if t:
            by_key[(r["nct"], r["name"])] = (t, r)
            by_name[(r["name"] or "").strip().lower()].add(t)
    return by_key, {n: next(iter(t)) for n, t in by_name.items() if len(t) == 1}


def carried(dt, r, by_key, by_name):
    hit = by_key.get((r["nct"], r["name"]))
    if hit:
        t, src = hit
        if src["drug_type"] == dt and src.get("label"):
            return src["label"], src["reason"]
        how = f"carried: same row labeled {t} in round 1 ({src['drug_type']} sample)"
    else:
        t = by_name.get((r["name"] or "").strip().lower())
        if not t:
            return "", ""
        how = f"carried: same name labeled {t} in round 1"
    return ("yes", f"yes; {how}") if t == dt else ("no", f"{t}: {how}")


def trial_details(ncts):
    src = sorted((ROOT / "data" / "raw" / "ctgov").glob("studies-*.jsonl"))[-1]
    out = {}
    for line in src.open():
        # The record starts {"nct": "NCTxxxxxxxx", ...: skip non-sampled lines without parsing
        if line[9:20] not in ncts:
            continue
        s = json.loads(line)
        out[s["nct"]] = s
    return out


def intervention(s, name):
    key = (name or "").strip().lower()
    ivs = [iv for iv in s["interventions"] if (iv.get("name") or "").strip().lower() == key]
    others = []
    for iv in ivs:
        others += [o for o in iv.get("otherNames") or [] if o not in others]
    desc = " ".join(filter(None, (iv.get("description") for iv in ivs)))
    return "; ".join(others), desc


def existing(path):
    if not path.exists():
        return {}
    return {(r["nct"], r["name"]): r for r in csv.DictReader(open(path))}


def main():
    iv = pd.read_parquet(CACHE / "interventions.parquet")
    tr = pd.read_parquet(CACHE / "trials.parquet")[["nct", "sponsor_class"]]
    c = iv[iv.drug_type.notna() & (iv.drug_type != "excluded")].merge(tr, on="nct")
    c["prn"] = [prn(n, m) for n, m in zip(c.nct, c.name)]
    picks = []
    for dt, g in c.groupby("drug_type"):
        alloc = allocate(g.groupby("pass").size().to_dict())
        for p, k in alloc.items():
            picks.append(g[g["pass"] == p].nsmallest(k, "prn"))
    picks = pd.concat(picks)
    details = trial_details(set(picks.nct))
    OUT.mkdir(exist_ok=True)
    archive_labels()
    by_key, by_name = known_truth()
    archived = {(r["drug_type"], r["nct"], r["name"]): r for r in csv.DictReader(open(ARCHIVE))} if ARCHIVE.exists() else {}
    for dt, g in picks.groupby("drug_type"):
        path = OUT / f"{dt}.csv"
        old = existing(path)
        rows = []
        for r in g.sort_values(["pass", "name"]).to_dict("records"):
            s = details[r["nct"]]
            others, desc = intervention(s, r["name"])
            prev = old.get((r["nct"], r["name"])) or archived.get((dt, r["nct"], r["name"]), {})
            label, reason = (prev["label"], prev["reason"]) if prev.get("label") else carried(dt, r, by_key, by_name)
            check = prev.get("josh_check") or ("random" if prn(r["nct"], r["name"], "josh") < RANDOM_SHARE else
                                                "flagged" if label in ("no", "unclear") else "")
            rows.append({
                "drug_type": dt, "pass": r["pass"], "nct": r["nct"],
                "sponsor_class": r["sponsor_class"], "name": r["name"], "other_names": others,
                "description": desc[:300], "trial_title": s["title"], "conditions": "; ".join(s["conditions"][:4]),
                "label": label, "reason": reason, "josh_check": check,
                "josh_label": prev.get("josh_label", ""),
            })
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(rows)
    print(f"{len(picks)} rows across {picks.drug_type.nunique()} drug types -> precision/")


if __name__ == "__main__":
    main()
