"""Companion diagnostic layer: FDA-listed CDx claims by platform, biomarker, drug type and year.

Inputs: data/cache/cdx.parquet and cdx_apps.parquet (ingest.cdx), taxonomy/cdx_platforms.yaml,
data/cache/approvals.parquet (transform.approvals, for NDA/BLA number -> drug type).

- Platform: product code map, else per-application entry (cdx_platforms.yaml). Quote: the first match of the
  platform's pattern in the device's FDA generic name, else its FDA summary, else the extra source; written
  with the source URL so every platform is referenced.
- Drug type: each drug NDA/BLA number joined to the approvals layer; a number not there (a later formulation,
  e.g. Lynparza tablets) falls back to the generic name in the parentheses just before it, matched on the
  approvals ingredient's first word. A combination row ("Braftovi in combination with Erbitux") takes the first-named drug, which is the
  one the CDx selects for; a group claim keeps every type it names.
- Unit: one listing = one row of FDA's list (device x indication x drug). A group claim (device for a class of
  drugs) is one listing. Year = when that listing was first approved or cleared (first date in its cell).

Writes data/cache/cdx_platforms.csv (one row per application) and data/cache/cdx_layer.csv (one row per listing).
Run: uv run python -m transform.cdx
"""
import re
from pathlib import Path

import pandas as pd
import yaml

from ingest.cdx import app_text, summary_text

ROOT = Path(__file__).resolve().parents[1]
TAX = ROOT / "taxonomy" / "cdx_platforms.yaml"
BIOMARKERS = ROOT / "taxonomy" / "biomarkers.yaml"
OUT = ROOT / "data" / "cache"
SAMPLE = {"plasma": "blood", "whole blood": "blood", "serum": "blood", "peripheral blood": "blood",
          "bone marrow": "blood", "blood": "blood", "tissue": "tissue"}


def cfg():
    return yaml.safe_load(TAX.read_text())


def quote(text, pattern, width=180):
    m = re.search(pattern, text, re.I)
    if not m:
        return ""
    a = max(0, m.start() - width // 2)
    return text[a:a + width].strip()


def platforms():
    c = cfg()
    apps = pd.read_parquet(OUT / "cdx_apps.parquet")
    rows = []
    for r in apps.itertuples():
        p = c["apps"].get(r.base_app) or c["product_codes"].get(getattr(r, "product_code", "") or "")
        pat = c["platforms"][p]["pattern"] if p else None
        src, q = "", ""
        if pat:
            extra = c.get("extra_sources", {}).get(r.base_app)
            candidates = [("FDA device database generic name", r.generic, r.url),
                          ("FDA summary", summary_text(r.base_app), r.summary_url or (extra or {}).get("url", "")),
                          ("FDA device database page", app_text(r.base_app), r.url)]
            if extra:
                t = re.sub(r"\s+", " ", (ROOT / extra["file"]).read_text(errors="ignore"))
                candidates.append(("FDA reference", t, extra["url"]))
            for kind, text, url in candidates:
                if text and (q := quote(text, pat)):
                    src = url
                    break
        rows.append({"base_app": r.base_app, "platform": p, "platform_label": c["platforms"][p]["label"] if p else "",
                     "tracker": c["platforms"][p]["tracker"] if p else "", "quote": q, "source_url": src,
                     "product_code": r.product_code, "generic": r.generic, "decision_date": r.decision_date,
                     "withdrawn": r.withdrawn})
    return pd.DataFrame(rows)


def biomarker_id(biomarker, drug, group_claim, bm=None):
    """First taxonomy/biomarkers.yaml entry whose cdx pattern matches the biomarker column; a group claim
    (no biomarker column) is matched on its claim text, over the group_claims entries only."""
    bm = bm or yaml.safe_load(BIOMARKERS.read_text())
    if group_claim:
        return next((k for k in bm["group_claims"] if re.search(bm["biomarkers"][k]["cdx"], drug)), None)
    return next((k for k, v in bm["biomarkers"].items() if re.search(v["cdx"], biomarker)), None)


def sample_group(s):
    s = s.lower()
    kinds = {v for k, v in SAMPLE.items() if k in s}
    return "tissue and blood" if len(kinds) > 1 else kinds.pop() if kinds else "other"


SPECIMEN_RX = re.compile(r"formalin[- ]fixed,? paraffin[- ]embedded|\bFFPE\b|\bplasma\b|whole blood", re.I)


def sample_from_fda(app):
    """When FDA's list gives no specimen: the first specimen the FDA summary (else the database page) names, as
    (group, source, quote). FFPE is tissue; plasma or whole blood is blood."""
    for source, text in (("FDA summary", summary_text(app)), ("FDA database page", app_text(app))):
        t = re.sub(r"\s+", " ", text or "")
        if m := SPECIMEN_RX.search(t):
            return ("blood" if re.match(r"plasma|whole", m.group(0), re.I) else "tissue", source,
                    t[max(0, m.start() - 60):m.end() + 20].strip())
    return ("not stated", "", "")


def build():
    d = pd.read_parquet(OUT / "cdx.parquet")
    d["apps"], d["drug_apps"] = d.apps.map(list), d.drug_apps.map(list)
    plat = platforms()
    ap = pd.read_parquet(OUT / "approvals.parquet")
    by_no = ap.dropna(subset=["drug_type"]).drop_duplicates("appl_no").set_index("appl_no")
    d = d.merge(plat[["base_app", "platform", "platform_label", "tracker", "withdrawn"]], on="base_app", how="left")
    by_ing = (ap.dropna(subset=["drug_type"]).assign(k=ap.ingredient_key.str.split().str[0])
              .drop_duplicates("k").set_index("k"))

    def by_name(drug, app=None):
        """Generic name in the parentheses just before NDA/BLA `app` (or the first one), matched on the approvals
        ingredient's first word; suffixes like -gxly dropped."""
        num = re.escape(app) if app else r"\d{6}"
        m = re.search(r"\(([A-Za-z][\w-]*)[^()]*\)\s*[-\u2013]?\s*(?:NDA|BLA)\s*" + num, drug)
        k = m.group(1).lower().split("-")[0] if m else None
        return (by_ing.drug_type[k], by_ing.family[k]) if k in by_ing.index else None

    def types(drug, apps):
        out = [(by_no.drug_type[x], by_no.family[x]) if x in by_no.index else by_name(drug, x) for x in apps]
        return [t for t in out if t]

    def first_type(drug, apps):
        """Type of the first-named drug, the one the CDx selects for in a combination row."""
        t = types(drug, apps[:1]) if apps else ([by_name(drug)] if by_name(drug) else [])
        return t[0] if t else (None, None)

    d["drug_types"] = [sorted({t for t, _ in types(dr, xs)}) for dr, xs in zip(d.drug, d.drug_apps)]
    first = [first_type(dr, xs) for dr, xs in zip(d.drug, d.drug_apps)]
    d["drug_type"] = [("; ".join(ts) if ts else None) if g else f[0]
                      for g, ts, f in zip(d.group_claim, d.drug_types, first)]
    d["family"] = [f[1] for f in first]
    bm = yaml.safe_load(BIOMARKERS.read_text())
    d["biomarker_id"] = [biomarker_id(b, dr, g, bm) for b, dr, g in zip(d.biomarker, d.drug, d.group_claim)]
    d["biomarker_label"] = d.biomarker_id.map(lambda k: bm["biomarkers"][k]["label"] if k else None)
    for app, f in yaml.safe_load(TAX.read_text()).get("date_fixes", {}).items():
        hit = d.apps.map(lambda xs: app in xs) & d.listed.eq(pd.Timestamp(f["listed"]))
        d.loc[hit, "listed"] = pd.Timestamp(f["fixed"])
    d["year"] = d.listed.dt.year
    d["sample"] = d.sample_type.map(sample_group)
    d["sample_source"], d["sample_quote"] = "FDA list", ""
    blank = d.sample_type.fillna("").str.strip().eq("")
    fill = {a: sample_from_fda(a) for a in d[blank].base_app.unique()}
    d.loc[blank, "sample"] = d[blank].base_app.map(lambda a: fill[a][0])
    d.loc[blank, "sample_source"] = d[blank].base_app.map(lambda a: fill[a][1])
    d.loc[blank, "sample_quote"] = d[blank].base_app.map(lambda a: fill[a][2])
    keep = ["device_name", "manufacturer", "base_app", "apps", "listed", "year", "indication", "sample_type",
            "sample", "sample_source", "sample_quote", "drug", "drug_apps", "drug_type", "family", "biomarker", "biomarker_detail", "biomarker_id", "biomarker_label", "group_claim",
            "platform", "platform_label", "tracker", "withdrawn", "page_current_as_of"]
    return d[keep], plat


def main():
    d, plat = build()
    plat.to_csv(OUT / "cdx_platforms.csv", index=False)
    d.assign(apps=d.apps.map("; ".join), drug_apps=d.drug_apps.map("; ".join)).to_csv(OUT / "cdx_layer.csv",
                                                                                       index=False)
    print(f"{len(d)} listings, {d.device_name.nunique()} devices; platforms missing: {int(plat.platform.isna().sum())}, "
          f"quotes missing: {int((plat.quote == '').sum())}; drug type missing: {int(d.drug_type.isna().sum())}")
    print(d.platform_label.value_counts().to_string())


if __name__ == "__main__":
    main()
