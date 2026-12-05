"""Site panel: every layer joined per drug type, written to site/data/panel.json for site/build.py.

Inputs (all built by earlier transforms): data/cache/trials.parquet (transform.classify), approvals.parquet
(transform.approvals), test_matrix.csv (transform.tests_layer), demand.csv (transform.demand),
biomarker_trials.csv and biomarker_selected_share.csv (transform.biomarker_trials), cdx_layer.csv and
cdx_platforms.csv (transform.cdx), precision summaries, taxonomy and reference YAML.

Counting rules (shown on the methods page):
- Trials: therapeutic interventional trials, industry lead sponsor by default, counted once per drug type by
  registered start date; starts after the snapshot date (anticipated) are left out. 2010 to the snapshot year;
  the snapshot year is partial.
- Phase groups: Phase 1 = early phase 1, phase 1 and phase 1/2; Phase 2 = phase 2 and phase 2/3; Phase 3;
  Phase 4 or none stated.
- Change: trials started 2021-25 vs 2016-20, shown full strength on a 2016-20 base of 20 or more, lower strength
  on 15-19, not shown below 15 (the demand-signal rule).
- Approvals: novel FDA approvals (new molecular entities and original BLAs, CDER and CBER) since 2010.
- Drug types with display: family_total_only count toward their family and get no page.
- Geography: the same industry trials, once per country where they list a site (transform.geography).

Run: uv run python -m transform.panel
"""
import json
import re
from datetime import date
from pathlib import Path

import pandas as pd
import yaml

from precision.score import LOW
from transform import companies, geography, sponsors

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "cache"
OUT = ROOT / "site" / "data" / "panel.json"
EARLY, RECENT = range(2016, 2021), range(2021, 2026)
FIRST_YEAR = 2010
MIN_BASE, MIN_BASE_LOW = 20, 15
PHASES = {"EARLY_PHASE1": "Phase 1", "PHASE1": "Phase 1", "PHASE1|PHASE2": "Phase 1", "PHASE2": "Phase 2",
          "PHASE2|PHASE3": "Phase 2", "PHASE3": "Phase 3", "PHASE4": "Phase 4 or none stated",
          "NA": "Phase 4 or none stated", "": "Phase 4 or none stated"}
PHASE_ORDER = ["Phase 1", "Phase 2", "Phase 3", "Phase 4 or none stated"]
STAGES = {"characterization": "Product characterization", "release": "Lot release and in-process",
          "nonclinical": "Nonclinical", "clinical": "Measured in trial participants",
          "patient_selection": "Patient selection", "follow_up": "Long-term follow-up"}
CDX_GROUPS = {"ngs": "Next-generation sequencing", "pcr": "PCR", "ihc": "Immunohistochemistry",
              "ish": "In situ hybridization"}  # every other platform is "Other"
SPONSORS_SHOWN = 8
NEWS_SHOWN = 10  # most recent accepted milestones per drug type


def load(p):
    return yaml.safe_load((ROOT / p).read_text())


def platform_layer():
    """{test: [{method, products: [...]}]} from data/cache/platforms.csv (transform.platforms), with each
    method and product carrying its source and verbatim quote. Empty when the layer has not been built."""
    f = CACHE / "platforms.csv"
    if not f.exists():
        return {}, {}
    d = pd.read_csv(f)
    srcs = load("reference/platform_sources.yaml") or {}
    out = {}
    for test, g in d.groupby("test", sort=False):
        methods = []
        for (mid, label, order), mg in g.groupby(["method", "method_label", "method_order"], sort=False):
            r0 = mg.iloc[0]
            methods.append({"id": mid, "label": label, "order": int(order),
                            "tracker": None if pd.isna(r0.tracker) else r0.tracker,
                            "source": cite(srcs, r0.method_source, r0.method_quote, r0.method_page),
                            "products": [product(srcs, r) for _, r in mg.iterrows()
                                         if isinstance(r["product"], str)]})
        out[test] = sorted(methods, key=lambda m: m["order"])
    return out, cited(out, srcs)


def product(srcs, r):
    """A named product with its citation. self_reported marks a product that rests on the vendor's own page:
    the default is a cross-validated source, and a vendor page is carried only with that marking visible."""
    s = cite(srcs, r["product_source"], r["product_quote"], r["product_page"])
    return {"name": r["product"], "vendor": r["vendor"], "source": s, "self_reported": s["tier"] == "vendor"}


def cited(layer, srcs):
    """Only the sources the layer actually cites, so counts never include a registered but unused entry."""
    used = {m["source"]["id"] for ms in layer.values() for m in ms}
    used |= {p["source"]["id"] for ms in layer.values() for m in ms for p in m["products"]}
    return {k: v for k, v in srcs.items() if k in used}


def cite(srcs, sid, quote, page):
    s = srcs[sid]
    return {"id": sid, "title": s["title"], "publisher": s.get("publisher"), "year": s.get("year"),
            "tier": s["tier"], "url": s["url"], "quote": quote, "page": None if pd.isna(page) else int(page)}


CHEMBL_CARD = "https://www.ebi.ac.uk/chembl/compound_report_card/{}/"
MAX_TARGET_LABELS = 3


def target_index():
    """{ingredient: target cell} from data/cache/chembl_targets.json (ingest.chembl_targets); empty when not fetched."""
    f = CACHE / "chembl_targets.json"
    if not f.exists():
        return {}
    c = json.loads(f.read_text())
    tg, out = c["targets"], {}
    for ing, rec in c["ingredients"].items():
        if rec["status"] != "resolved":
            continue
        labels, moas, ids = [], [], []
        for p in rec["parts"]:
            ids.append(p["chembl_id"])
            for m in p["mechanisms"]:
                if m.get("moa") and m["moa"] not in moas:
                    moas.append(m["moa"])
                t = tg.get(m["target"]) if m.get("target") else None
                if not t:
                    continue
                # A protein named by its gene symbols (one to three: a heterodimer reads "ITGA4/ITGB7"); a family or
                # complex with more components keeps ChEMBL's target name
                lab = "/".join(t["genes"]) if 0 < len(t["genes"]) <= 3 else t["name"]
                if lab and lab not in labels:
                    labels.append(lab)
        if not labels:
            continue
        short = ", ".join(labels[:MAX_TARGET_LABELS]) + (f" +{len(labels) - MAX_TARGET_LABELS}" if len(labels) > MAX_TARGET_LABELS else "")
        out[ing] = {"short": short, "moa": "; ".join(moas), "chembl": ids, "url": CHEMBL_CARD.format(ids[0])}
    return out


def change(early, recent):
    """(change, strength): strength full on a base of MIN_BASE or more, lower on MIN_BASE_LOW..MIN_BASE-1."""
    if early < MIN_BASE_LOW:
        return None, None
    return round(recent / early - 1, 3), "full" if early >= MIN_BASE else "lower"


def snapshot_dates():
    def stem(folder, pat):
        fs = sorted((ROOT / "data" / "raw" / folder).glob(pat))
        m = re.search(r"\d{4}-\d{2}(?:-\d{2})?", fs[-1].stem) if fs else None
        return m.group(0) if m else None
    ct = stem("ctgov", "studies-*.jsonl")
    return {"ctgov": ct, "eligibility": stem("ctgov", "eligibility-*.json"), "sites": stem("ctgov", "sites-*.json"),
            "chembl_targets": (lambda f: date.fromtimestamp(f.stat().st_mtime).isoformat() if f.exists() else None)(CACHE / "chembl_targets.json"),
            "openalex": sorted((ROOT / "data" / "raw" / "openalex").glob("*.json"))[-1].stem,
            "drugsatfda": stem("fda", "drugsatfda-*.zip"), "purplebook": stem("fda", "purplebook-*.csv"),
            "cdx": stem("cdx", "fda-cdx-list-*.html"),
            "reporter": (lambda fs: fs[-1].stem if fs else None)(sorted((ROOT / "data" / "raw" / "reporter").glob("*.jsonl"))),
            "companies": stem("companies", "companies-*.json"),
            "news": (lambda fs: fs[-1].stem if fs else None)(sorted((ROOT / "data" / "raw" / "news").glob("*.jsonl")))}


def trials_frame(snap):
    tr = pd.read_parquet(CACHE / "trials.parquet")
    tr = tr[tr.therapeutic & tr.start.notna() & (tr.start.str[:10] <= snap)].copy()
    tr["year"] = tr.start.str[:4].astype(int)
    tr = tr[tr.year >= FIRST_YEAR]
    tr["industry"] = tr.sponsor_class.eq("INDUSTRY")
    tr["phase"] = tr.phases.fillna("").map(PHASES).fillna("Phase 4 or none stated")
    tr["drug_type"] = tr.drug_types.str.split("|")
    tr["family"] = tr.families.str.split("|")
    return tr


def funding_layer(years):
    """{drug type: block} from data/cache/funding.csv (transform.funding), empty when the layer is unbuilt.

    A block carries the status the display rule set, and figures only when that status is "shown": NIH
    project-years and obligated dollars per fiscal year, both periods, the change between them, and the
    institutes and organizations with the most project-years in 2021-25."""
    f, m = CACHE / "funding.csv", CACHE / "funding_meta.csv"
    if not (f.exists() and m.exists()):
        return {}, None
    d, meta = pd.read_csv(f), pd.read_csv(m).set_index("drug_type")
    out = {}
    for dt, g in d.groupby("drug_type"):
        row = meta.loc[dt]
        block = {"status": row.status, "precision": None if pd.isna(row.precision) else float(row.precision),
                 "terms": None if pd.isna(row.terms) else row.terms}
        if row.status == "shown":
            g = g.set_index("fy")
            proj = {y: int(g.projects.get(y, 0)) for y in years}
            usd = {y: int(g.amount.get(y, 0)) for y in years}
            early, recent = sum(proj.get(y, 0) for y in EARLY), sum(proj.get(y, 0) for y in RECENT)
            ch, st = change(early, recent)
            block |= {"projects": proj, "amount": usd, "early": early, "recent": recent,
                      "change": ch, "strength": st,
                      "amount_recent": int(row.amount_recent), "projects_recent": int(row.projects_recent),
                      "institutes": split_top(row.institutes), "organizations": split_top(row.organizations)}
        out[dt] = block
    return out, max(d.fy)


def news_layer():
    """{drug type: [accepted milestone, ...]} from data/cache/news.csv (transform.news).

    Only accepted rows are in that file: a headline reaches a page after a person opened the link and
    confirmed it, which is why this layer carries no sampled precision figure."""
    f = CACHE / "news.csv"
    if not f.exists():
        return {}, 0
    d = pd.read_csv(f, dtype=str).fillna("")
    out = {}
    for dt, g in d.groupby("drug_type"):
        out[dt] = [{"date": r.date, "title": r.title, "url": r.url, "publisher": r.publisher,
                    "tier": r.tier, "events": r.events.split()} for r in g.itertuples()][:NEWS_SHOWN]
    return out, int(d.nid.nunique())


def split_top(s):
    """"NCI (41); NIAID (12)" -> [{"name": "NCI", "projects": 41}, ...]"""
    if not isinstance(s, str) or not s.strip():
        return []
    out = []
    for part in s.split("; "):
        name, _, n = part.rpartition(" (")
        out.append({"name": name, "projects": int(n.rstrip(")"))})
    return out


def sponsor_grouping():
    """The sponsor groups as the Methods page prints them: label, then each registered name and its basis."""
    return [{"label": g["label"], "members": g["members"]} for g in
            sorted(sponsors.load().values(), key=lambda g: g["label"].lower())]


def sponsor_rows(sp, idx):
    """Top lead sponsors as groups: the sponsor behind the trials, with every registered name under it.

    Ranked by the group total so subsidiaries do not split a company across the table (Kite under Gilead),
    while each registered name keeps its own count, which is what the record says."""
    rows = {}
    for name, trials in sp.items():
        key, label = sponsors.group(name, idx)
        r = rows.setdefault(key, {"label": label, "trials": 0, "members": []})
        r["trials"] += int(trials)
        r["members"].append({"name": name, "trials": int(trials)})
    out = sorted(rows.values(), key=lambda r: (-r["trials"], r["label"]))[:SPONSORS_SHOWN]
    for r in out:
        r["members"].sort(key=lambda m: (-m["trials"], m["name"]))
        # Print the registered names wherever the label is not simply one of them with its legal-entity words
        # trimmed: more than one name rolled up, or a name the group label does not contain (Kite under Gilead).
        r["split"] = len(r["members"]) > 1 or sponsors.simplify(r["members"][0]["name"]) != r["label"]
    return out


def by_year(df, years):
    c = df.groupby("year").nct.nunique()
    return {y: int(c.get(y, 0)) for y in years}


def trial_block(df, years):
    early, recent = df[df.year.isin(EARLY)].nct.nunique(), df[df.year.isin(RECENT)].nct.nunique()
    ch, st = change(early, recent)
    return {"early": int(early), "recent": int(recent), "change": ch, "strength": st, "by_year": by_year(df, years)}


def build():
    tax, tests_tax = load("taxonomy/drug_types.yaml"), load("taxonomy/tests.yaml")
    sources, bm_tax = load("reference/test_sources.yaml"), load("taxonomy/biomarkers.yaml")
    snaps = snapshot_dates()
    snap_iso = snaps["ctgov"]
    snap_year = int(snap_iso[:4])
    years = list(range(FIRST_YEAR, snap_year + 1))
    fams = {k: v for k, v in tax["families"].items() if v.get("therapeutic", True)}
    types = {k: v for k, v in tax["drug_types"].items() if v["family"] in fams}

    tr = trials_frame(snap_iso)
    ind = tr[tr.industry]
    by_type = ind.explode("drug_type")
    by_fam = ind.explode("family")

    prec = pd.read_csv(ROOT / "precision" / "summary.csv").set_index("drug_type")
    ap = pd.read_parquet(CACHE / "approvals.parquet")
    ap = ap[(ap.kind == "novel") & (ap.year >= FIRST_YEAR)]
    tm = pd.read_csv(CACHE / "test_matrix.csv")
    dm = pd.read_csv(CACHE / "demand.csv").set_index(["drug_type", "test"])
    bt = pd.read_csv(CACHE / "biomarker_trials.csv")
    bs = pd.read_csv(CACHE / "biomarker_selected_share.csv")
    cdx = pd.read_csv(CACHE / "cdx_layer.csv", dtype=str)
    plat_layer, plat_srcs = platform_layer()
    sponsor_idx = sponsors.index()
    fund_layer, fund_last_fy = funding_layer(years)
    news_by_type, news_items = news_layer()
    plat = pd.read_csv(CACHE / "cdx_platforms.csv", dtype=str).set_index("base_app")
    targets = target_index()
    co = companies.build(companies.registry())

    out_types = {}
    for k, v in types.items():
        d = by_type[by_type.drug_type.eq(k)]
        block = trial_block(d, years)
        block["by_phase"] = {p: by_year(d[d.phase.eq(p)], years) for p in PHASE_ORDER}
        rec = d[d.year.isin(RECENT)]
        sp = rec.groupby("sponsor").nct.nunique().sort_values(ascending=False)
        block["sponsors"] = sponsor_rows(sp, sponsor_idx)
        for r in block["sponsors"]:
            r["company"] = co.get(r["label"])
        block["sponsor_count"] = int(sp.size)
        block["sponsor_groups"] = len({sponsors.group(n, sponsor_idx)[0] for n in sp.index})
        block["all_sponsors_recent"] = int(tr[tr.drug_type.map(lambda x: k in x) & tr.year.isin(RECENT)].nct.nunique())
        funding = fund_layer.get(k, {"status": "no_terms"})
        news = news_by_type.get(k, [])
        p = prec.loc[k] if k in prec.index else None
        a = ap[ap.drug_type.eq(k)].sort_values("first_approval", ascending=False)
        approvals = {"count": int(len(a)), "by_year": {y: int((a.year == y).sum()) for y in years},
                     "list": [{"brand": r.brand, "ingredient": r.ingredient, "sponsor": r.sponsor, "center": r.center,
                               "year": int(r.year), "appl": f"{r.appl_type} {r.appl_no}",
                               "target": targets.get(r.ingredient)} for r in a.itertuples()]}
        approvals["targets_found"] = sum(1 for x in approvals["list"] if x["target"])
        tests = []
        for r in tm[tm.drug_type.eq(k)].itertuples():
            s = sources[r.source]
            dem = dm.loc[(k, r.test)] if (k, r.test) in dm.index else None
            shown = dem is not None and dem.status == "shown"
            tests.append({
                "test": r.test, "label": r.test_label, "method": r.method, "stage": r.stage,
                "stage_label": STAGES[r.stage], "tracker": [t for t in str(r.tracker).split("; ") if t and t != "nan"],
                "source": {"id": r.source, "title": s["title"], "issuer": s.get("issuer"), "year": s.get("year"),
                           "tier": r.source_tier, "status": r.source_status, "page": None if pd.isna(r.page) else int(r.page),
                           "link": r.link, "quote": r.quote},
                "papers": {"recent": int(dem.papers_recent), "early": int(dem.papers_early),
                           "change": None if pd.isna(dem.change) else float(dem.change),
                           "strength": None if pd.isna(dem.change_strength) else dem.change_strength} if shown else None,
                "papers_status": None if dem is None else dem.status,
                "platforms": plat_layer.get(r.test, [])})
        tests.sort(key=lambda t: (list(STAGES).index(t["stage"]), t["method"], t["label"]))
        share = {r.period: {"trials": int(r.trials), "selected": int(r.biomarker_selected), "share": float(r.share_selected)}
                 for r in bs[bs.drug_type.eq(k) & bs.shown].itertuples()}
        named = bt[bt.drug_type.eq(k) & bt.shown & bt.period.eq("2021-25")].sort_values("trials_naming", ascending=False)
        bms = [{"kind": r.kind, "key": r.key, "label": r.label, "trials": int(r.trials_naming), "share": float(r.share_of_type)}
               for r in named.itertuples()]
        listings = cdx[cdx.drug_type.eq(k)].sort_values("listed", ascending=False)
        out_types[k] = {
            "id": k, "label": v["label"], "family": v["family"], "family_label": fams[v["family"]]["label"],
            "definition": v.get("definition", ""), "page": v.get("display") != "family_total_only",
            "precision": None if p is None else {"value": float(p.precision), "ci_low": float(p.ci_low),
                                                 "ci_high": float(p.ci_high), "low": bool(p.low), "sampled": int(p.sampled)},
            "trials": block, "approvals": approvals, "tests": tests, "funding": funding, "news": news,
            "biomarkers": {"share": share, "named": bms},
            "cdx": [cdx_row(r, plat) for r in listings.itertuples()]}

    out_fams = []
    for f, fv in sorted(fams.items(), key=lambda kv: kv[1]["order"]):
        d = by_fam[by_fam.family.eq(f)]
        members = sorted((k for k, v in types.items() if v["family"] == f),
                         key=lambda k: -out_types[k]["trials"]["recent"])
        out_fams.append({"id": f, "label": fv["label"], "trials": trial_block(d, years), "types": members})

    ind_all = trial_block(ind, years)
    share_all = selected_share_all(tr)
    tests_out = {}
    for t, tv in tests_tax["tests"].items():
        rows = tm[tm.test.eq(t)]
        tests_out[t] = {"id": t, "label": tv["label"], "method": tests_tax["methods"][tv["method"]],
                        "tracker": tv.get("tracker") or [], "note": tv.get("note"),
                        "types": sorted(set(rows.drug_type) & set(types), key=lambda k: types[k]["label"]),
                        "platforms": plat_layer.get(t, [])}
    return {
        "meta": {"snapshots": snaps, "built": date.today().isoformat(), "years": [years[0], years[-1]],
                 "partial": snap_year, "periods": {"early": "2016-20", "recent": "2021-25"}, "low": LOW,
                 "min_base": MIN_BASE, "min_base_low": MIN_BASE_LOW, "phases": PHASE_ORDER, "stages": STAGES},
        "summary": {"industry_trials": ind_all, "approvals_since_2010": int(ap[ap.drug_type.isin(types)].shape[0]),
                    "cdx_listings": int(len(cdx)), "cdx_devices": int(cdx.base_app.nunique()),
                    "biomarker_share": share_all, "types_with_pages": sum(t["page"] for t in out_types.values()),
                    "tests": len(tests_out), "test_sources": int(tm.source.nunique()),
                    "platform_tests": len(plat_layer),
                    "platform_products": sum(len(m["products"]) for ms in plat_layer.values() for m in ms),
                    "platform_sources": len(plat_srcs),
                    # Only the drug types the site publishes: the funding cache also carries diagnostic
                    # types (imaging tracers) that have no page, and their figures are not on any page.
                    "funding_types": sum(1 for k, f in fund_layer.items()
                                         if k in types and f["status"] == "shown"),
                    "funding_projects": sum(f.get("projects_recent", 0) for k, f in fund_layer.items()
                                            if k in types),
                    "funding_amount": sum(f.get("amount_recent", 0) for k, f in fund_layer.items()
                                          if k in types),
                    "news_items": news_items, "news_types": len(news_by_type)},
        "families": out_fams, "types": out_types, "tests": tests_out,
        "sponsor_grouping": sponsor_grouping(),
        "cdx": cdx_summary(cdx, plat, types, years), "biomarker_keys": biomarker_keys(bt, bm_tax),
        "geography": geography.build(ind, types, fams),
        "precision": precision_tables(prec, types)}


def selected_share_all(tr):
    """Industry therapeutic trials whose criteria require a biomarker result, per period (union key)."""
    m = json.loads((CACHE / "biomarker_matches.json").read_text())
    sel = set().union(*(set(v) for k, v in m.items() if k.startswith("biomarkers|")))
    s = pd.read_csv(ROOT / "precision" / "biomarker_summary.csv")
    u = s[(s.kind == "union") & (s.key == "any_biomarker")].iloc[0]
    out = {"precision": float(u.precision), "ci_low": float(u.ci_low), "n": int(u.n)}
    ind = tr[tr.industry]
    for name, yrs in (("early", EARLY), ("recent", RECENT)):
        d = ind[ind.year.isin(yrs)]
        n, k = d.nct.nunique(), d[d.nct.isin(sel)].nct.nunique()
        out[name] = {"trials": int(n), "selected": int(k), "share": round(k / n, 4)}
    return out


def cdx_row(r, plat):
    p = plat.loc[r.base_app] if r.base_app in plat.index else None
    return {"device": r.device_name, "manufacturer": r.manufacturer, "app": r.base_app, "year": int(r.year),
            "indication": r.indication, "drug": r.drug, "biomarker": r.biomarker_label, "biomarker_id": r.biomarker_id,
            "detail": r.biomarker_detail, "drug_type": r.drug_type, "platform": r.platform, "platform_label": r.platform_label,
            "sample": r.sample if isinstance(r.sample, str) else None,
            "withdrawn": r.withdrawn if isinstance(r.withdrawn, str) else None,
            "source_url": None if p is None or pd.isna(p.source_url) else p.source_url}


def cdx_summary(cdx, plat, types, years):
    c = cdx.copy()
    c["year"] = c.year.astype(int)
    c["group"] = c.platform.map(CDX_GROUPS).fillna("Other")
    first = int(c.year.min())
    ys = list(range(first, years[-1] + 1))
    series = {g: {y: int(((c.group == g) & (c.year == y)).sum()) for y in ys}
              for g in [*CDX_GROUPS.values(), "Other"]}
    bins = {"2015 and earlier": c.year <= 2015, "2016-20": c.year.between(2016, 2020),
            "2021-25": c.year.between(2021, 2025), str(years[-1]): c.year == years[-1]}
    table = [{"platform": g, **{b: int(((c.group == g) & m).sum()) for b, m in bins.items()}}
             for g in [*CDX_GROUPS.values(), "Other"]]
    bm = c.assign(bid=c.biomarker_id.str.split("; ")).explode("bid")
    bm_counts = (bm.groupby(["bid", "biomarker_label"]).agg(listings=("base_app", "size"), devices=("base_app", "nunique"))
                 .reset_index().sort_values("listings", ascending=False))
    rows = [cdx_row(r, plat) for r in cdx.sort_values("listed", ascending=False).itertuples()]
    return {"first_year": first, "years": ys, "series": series, "bins": list(bins), "table": table,
            "biomarkers": [{"id": r.bid, "label": r.biomarker_label, "listings": int(r.listings), "devices": int(r.devices)}
                           for r in bm_counts.itertuples()],
            "withdrawn": int(c.withdrawn.notna().sum()), "listings": rows,
            "as_of": cdx.page_current_as_of.dropna().iloc[0] if cdx.page_current_as_of.notna().any() else None}


def biomarker_keys(bt, bm_tax):
    s = pd.read_csv(ROOT / "precision" / "biomarker_summary.csv")
    out = []
    for r in s[s.kind.ne("union")].itertuples():
        kind = r.kind
        lab = bm_tax[kind][r.key]["label"]
        n = int(bt[(bt.key == r.key) & bt.period.eq("2021-25")].trials_naming.sum())
        out.append({"kind": kind[:-1], "key": r.key, "label": lab, "precision": float(r.precision), "n": int(r.n),
                    "ci_low": float(r.ci_low), "shown": float(r.precision) >= LOW, "trials_recent_sum": n})
    return sorted(out, key=lambda x: (not x["shown"], x["label"].lower()))


def precision_tables(prec, types):
    lit = pd.read_csv(ROOT / "precision" / "literature_summary.csv")
    lit = lit[lit.level.eq("test")]
    return {"drug_types": [{"id": k, "label": types[k]["label"], "precision": float(prec.loc[k].precision),
                            "ci_low": float(prec.loc[k].ci_low), "sampled": int(prec.loc[k].sampled), "low": bool(prec.loc[k].low)}
                           for k in types if k in prec.index],
            "tests": [{"key": r.key, "precision": float(r.precision), "ci_low": float(r.ci_low), "n": int(r.labeled),
                       "low": float(r.precision) < LOW} for r in lit.itertuples()],
            "funding": funding_precision(types)}


def funding_precision(types):
    """Sampled NIH project-years per drug type, empty until precision.score_funding has been run."""
    f = ROOT / "precision" / "funding_summary.csv"
    if not f.exists():
        return []
    s = pd.read_csv(f)
    return [{"key": r.key, "label": types[r.key]["label"] if r.key in types else r.key,
             "precision": float(r.precision), "ci_low": float(r.ci_low), "n": int(r.labeled),
             "low": float(r.precision) < LOW}
            for r in s[s.level.eq("drug_type")].itertuples()]


def main():
    panel = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(panel, indent=1, default=str))
    s = panel["summary"]
    print(f"{OUT.relative_to(ROOT)}: {s['types_with_pages']} drug type pages, {len(panel['families'])} families, "
          f"{s['tests']} tests, {s['cdx_listings']} CDx listings")


if __name__ == "__main__":
    main()
