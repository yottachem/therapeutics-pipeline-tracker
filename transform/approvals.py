"""FDA approvals by drug type: one row per application (BLA or NDA), typed by the trial classifier.

Sources (ingest/fda.py):
- Purple Book: every licensed biologic. 351(k) = biosimilar or interchangeable. 351(a) =
  originator. First approval = earliest approval date among the BLA's Original rows.
- Drugs@FDA: NDAs whose original approval is chemical type 1 (new molecular entity) or 1/4.
  BLAs listed in Drugs@FDA are skipped (Purple Book is the BLA source).

Novel = the first license (either source, CDER products) for an active ingredient; later licenses of the same
ingredient are "same_ingredient" (new formulation, subcutaneous co-formulation, duplicate NDA).
Check: CDER novel counts per year are within 0 to +3 of FDA's published Novel Drug Approvals
(2018-2024); FDA's list also counts a few non-type-1 NDAs (e.g. Azedra, type 5), which this leaves out.

Classification: the ingredient (Purple Book proper name with its 4-letter suffix removed, or the
Drugs@FDA active ingredient) is the name; brand names are other names. Same Classifier as trials.
Unclassified NDA new molecular entities default to small_molecule (pass nda_default; new INNs
not yet in MeSH). Each new nda_default row is listed in approvals_review.csv.

Writes data/cache/approvals.parquet and data/cache/approvals_unclassified.csv.
Run: uv run python -m transform.approvals
"""
import io
import json
import re
import zipfile
from pathlib import Path

import pandas as pd

from transform.classify import CACHE, ROOT, Classifier

RAW = ROOT / "data" / "raw" / "fda"
SUFFIX = re.compile(r"-[a-z]{4}\b")
NME_CLASSES = {"7", "8"}   # TYPE 1, TYPE 1/4 (SubmissionClass_Lookup.txt)
MARKETED = {"1": "Rx", "2": "OTC", "3": "Disc", "4": "None"}


def latest(pattern):
    return sorted(RAW.glob(pattern))[-1]


def purple_book():
    path = latest("purplebook-*.csv")
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    heads = [i for i, l in enumerate(lines) if l.startswith("N/R/U,")]
    d = pd.read_csv(io.StringIO("\n".join(lines[heads[-1]:])), dtype=str)   # last table = full list
    d = d[d["Applicant"].notna()].copy()
    d["date"] = pd.to_datetime(d["Approval Date"].str.strip(), format="mixed", errors="coerce")
    rows = []
    for bla, g in d.groupby("BLA Number"):
        orig = g[g["Submission Type"].str.strip() == "Original"]
        first = (orig if len(orig) else g)
        lic = first["License Type"].iloc[0].strip()
        rows.append({
            "source": "purple_book", "appl_type": "BLA", "appl_no": bla,
            "brand": "; ".join(sorted({b.strip() for b in g["Proprietary Name"].dropna() if b.strip()})),
            "ingredient": first["Proper Name"].iloc[0].strip(),
            "sponsor": first["Applicant"].iloc[0].strip(),
            "center": first["Center"].iloc[0].strip(),
            "license_type": lic,
            "kind": "biosimilar" if lic.startswith("351(k)") else "novel",
            "first_approval": first["date"].min(),
            "marketed": bool((g["Marketing Status"].str.strip().isin(["Rx", "OTC"])).any()),
            "route": "; ".join(sorted({r.strip() for r in g["Route of Administration"].dropna()})),
        })
    return pd.DataFrame(rows), path.name


def mark_same_ingredient(ap):
    """Novel = first license (BLA or NDA) for an active ingredient; later ones are same_ingredient
    (new formulation, subcutaneous co-formulation, high-dose version, duplicate academic NDA)."""
    ap["ingredient_key"] = ap.ingredient.map(ingredient_key)
    # CDER only: CBER proper names are generic descriptions ("COVID-19 Vaccine, mRNA",
    # "Immune Globulin Intravenous (Human)") shared by distinct products from different makers
    nov = ap[(ap.kind == "novel") & (ap.center == "CDER")].sort_values(["first_approval", "appl_no"])
    later = nov.index[nov.duplicated("ingredient_key")]
    ap.loc[later, "kind"] = "same_ingredient"
    return ap


def ingredient_key(name):
    k = SUFFIX.sub("", name.lower())
    k = re.sub(r"\s+and\s+(\w+\s+)?hyaluronidase.*$|,?\s*\d+%.*$", "", k)
    return re.sub(r"[^a-z0-9]+", " ", k).strip()


def drugs_at_fda():
    path = latest("drugsatfda-*.zip")
    z = zipfile.ZipFile(path)
    read = lambda n: pd.read_csv(z.open(n), sep="\t", dtype=str, encoding="latin-1")
    apps, subs, prods, ms = read("Applications.txt"), read("Submissions.txt"), read("Products.txt"), read("MarketingStatus.txt")
    o = subs[(subs.SubmissionType == "ORIG") & (subs.SubmissionStatus == "AP")
             & subs.SubmissionClassCodeID.isin(NME_CLASSES)].merge(apps, on="ApplNo")
    o = o[o.ApplType == "NDA"]
    prods = prods[prods.ApplNo.isin(o.ApplNo)]
    ms = ms[ms.ApplNo.isin(o.ApplNo)]
    marketed = ms.groupby("ApplNo").MarketingStatusID.agg(lambda x: bool(set(x) & {"1", "2"}))
    rows = []
    for _, r in o.iterrows():
        p = prods[prods.ApplNo == r.ApplNo]
        rows.append({
            "source": "drugs_fda", "appl_type": "NDA", "appl_no": r.ApplNo,
            "brand": "; ".join(sorted(set(p.DrugName.dropna().str.strip()))),
            "ingredient": p.ActiveIngredient.dropna().str.strip().iloc[0] if len(p) else "",
            "sponsor": (r.SponsorName or "").strip(), "center": "CDER", "license_type": "NDA type 1",
            "kind": "novel", "first_approval": pd.to_datetime(r.SubmissionStatusDate),
            "marketed": bool(marketed.get(r.ApplNo, False)),
            "route": "; ".join(sorted(set(p.Form.dropna().str.split(";").str[-1].str.strip()))),
        })
    return pd.DataFrame(rows), path.name


def main():
    clf = Classifier()
    pb, pb_src = purple_book()
    nda, nda_src = drugs_at_fda()
    ap = mark_same_ingredient(pd.concat([pb, nda], ignore_index=True))
    out = []
    for r in ap.itertuples():
        name = SUFFIX.sub("", r.ingredient)
        dt, how, flag = clf({"name": name, "otherNames": [b for b in r.brand.split("; ") if b]})
        if dt is None and r.appl_type == "NDA":
            # An NDA new molecular entity is a chemical drug; peptides and oligos are caught by stems first
            dt, how, flag = "small_molecule", "nda_default", flag
        out.append((dt, clf.fam.get(dt), how, flag))
    ap[["drug_type", "family", "pass", "flag"]] = pd.DataFrame(out, index=ap.index)
    ap["year"] = ap.first_approval.dt.year.astype("Int64")
    CACHE.mkdir(parents=True, exist_ok=True)
    ap.to_parquet(CACHE / "approvals.parquet")
    un = ap[ap.drug_type.isna()].sort_values("first_approval", ascending=False)
    un[["source", "appl_no", "brand", "ingredient", "sponsor", "center", "license_type", "first_approval", "flag"]] \
        .to_csv(CACHE / "approvals_unclassified.csv", index=False)
    typed = ap[ap.drug_type.notna() & (ap.drug_type != "excluded")]
    summary = {
        "sources": [pb_src, nda_src],
        "applications": len(ap),
        "by_source_kind": {f"{s}|{k}": int(n) for (s, k), n in ap.groupby(["source", "kind"]).size().items()},
        "classified": len(typed), "excluded": int((ap.drug_type == "excluded").sum()), "unclassified": len(un),
        "unclassified_since_2010": int((un.year >= 2010).sum()),
        "novel_by_type_since_2010": typed[(typed.kind == "novel") & (typed.year >= 2010)].drug_type.value_counts().to_dict(),
    }
    (CACHE / "approvals_summary.json").write_text(json.dumps(summary, indent=1, default=str))
    print(json.dumps(summary, indent=1, default=str))


if __name__ == "__main__":
    main()
