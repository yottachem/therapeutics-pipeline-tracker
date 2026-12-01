"""Build the site into site/dist from site/data/panel.json (transform.panel).
Pages: home (families chart + drug type table), one page per drug type, tests, companion diagnostics, methods,
status. Same stack as lifesci-tools-tracker: Jinja templates, server-rendered SVG charts, no framework.

Usage: uv run python site/build.py [--release]
Every page is an internal preview (banner, noindex) until the launch gate clears; --release drops the banner.
"""
import json
import shutil
import sys
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import charts  # noqa: E402  (site/charts.py)

DIST = HERE / "dist"
LIFESCI = "https://yottachem.github.io/lifesci-tools-tracker/"
# lifesci-tools-tracker technology pages the tests layer links to (ids from taxonomy/tests.yaml tracker:)
TRACKER_LABELS = {"qpcr_dpcr": "qPCR and digital PCR", "flow_cytometry": "Flow cytometry",
                  "ms_proteomics": "Mass-spec proteomics", "affinity_proteomics": "Affinity proteomics",
                  "protein_sequencing": "Protein sequencing", "short_read_ngs": "Short-read sequencing",
                  "long_read_sequencing": "Long-read sequencing", "single_cell": "Single-cell genomics",
                  "spatial_transcriptomics": "Spatial transcriptomics", "spatial_proteomics": "Spatial proteomics"}
PHASE_EMPH = {"Phase 1": 1, "Phase 2": 2, "Phase 3": 3, "Phase 4 or none stated": 0}
CDX_EMPH = {"Next-generation sequencing": 1, "PCR": 2, "Immunohistochemistry": 3, "In situ hybridization": 4, "Other": 0}
TIERS = {"guidance": "Regulatory guidance", "consensus": "Consensus statement", "review": "Peer-reviewed review"}


def ykeys(d):
    return {int(k): v for k, v in d.items()}


def year_list(meta):
    return list(range(meta["years"][0], meta["years"][1] + 1))


def change_text(c, strength):
    """'+62%' or '+62%*' (lower strength); en dash when not shown."""
    return "–" if c is None else f"{c:+.0%}{'*' if strength == 'lower' else ''}"


def home_context(p):
    meta, types = p["meta"], p["types"]
    ys = year_list(meta)
    fam_rows = [{"label": f["label"], "href": f"#fam-{f['id']}", "change": f["trials"]["change"],
                 "strength": f["trials"]["strength"], "early": f["trials"]["early"], "recent": f["trials"]["recent"]}
                for f in sorted(p["families"], key=lambda f: -(f["trials"]["change"] or -9))]
    chart = charts.change_bars(fam_rows, desc="Change in industry trials started, by drug family, 2016-20 to 2021-25")
    groups = []
    for f in p["families"]:
        rows = []
        for k in f["types"]:
            t = types[k]
            share = t["biomarkers"]["share"].get("2021-25")
            rows.append({"t": t, "spark": charts.spark(ykeys(t["trials"]["by_year"]), ys, partial=meta["partial"]),
                         "change": change_text(t["trials"]["change"], t["trials"]["strength"]),
                         "share": share["share"] if share else None})
        groups.append({"f": f, "rows": rows, "change": change_text(f["trials"]["change"], f["trials"]["strength"])})
    return {"chart": chart, "groups": groups}


def type_context(t, p):
    meta = p["meta"]
    ys = year_list(meta)
    tr = t["trials"]
    phase_chart = charts.line_chart(
        [{"name": ph, "values": ykeys(v), "emph": PHASE_EMPH[ph]} for ph, v in tr["by_phase"].items()],
        ys, partial=meta["partial"], kind="n", width=1000, height=280, label_w=230,
        desc=f"Industry trials started per year by phase, {t['label']}")
    ap = t["approvals"]
    ap_chart = charts.bar_chart(ykeys(ap["by_year"]), ys, partial=meta["partial"], kind="n", width=1000, height=180,
                                desc=f"Novel FDA approvals per year, {t['label']}") if ap["count"] else None
    stages = {}
    for x in t["tests"]:
        stages.setdefault(x["stage_label"], []).append(x)
    fund = t.get("funding") or {"status": "no_terms"}
    fund_chart = charts.bar_chart(ykeys(fund["amount"]), ys, kind="usd", width=1000, height=180,
                                  desc=f"NIH obligations per fiscal year, {t['label']}") if fund["status"] == "shown" else None
    return {"phase_chart": phase_chart, "ap_chart": ap_chart, "stages": stages,
            "fund": fund, "fund_chart": fund_chart,
            "fund_change": change_text(fund.get("amount_change"), fund.get("strength")) if fund["status"] == "shown" else "–",
            "change": change_text(tr["change"], tr["strength"]), "n_tests": len({x["test"] for x in t["tests"]}),
            "n_papers_shown": sum(1 for x in t["tests"] if x["papers"]),
            "share_recent": t["biomarkers"]["share"].get("2021-25"), "share_early": t["biomarkers"]["share"].get("2016-20")}


def cdx_context(p):
    c = p["cdx"]
    chart = charts.line_chart([{"name": g, "values": ykeys(v), "emph": CDX_EMPH[g]} for g, v in c["series"].items()],
                              c["years"], partial=p["meta"]["partial"], kind="n", width=1000, height=280, label_w=230,
                              desc="FDA companion diagnostic listings per year, by platform")
    fam_share = []
    for f in p["families"]:
        for k in f["types"]:
            t = p["types"][k]
            s = t["biomarkers"]["share"]
            base = p["meta"]["min_base"]
            if t["page"] and "2021-25" in s and s["2021-25"]["trials"] >= base:
                early = s.get("2016-20")
                fam_share.append({"t": t, "early": early if early and early["trials"] >= base else None,
                                  "recent": s["2021-25"]})
    fam_share.sort(key=lambda r: -r["recent"]["share"])
    return {"chart": chart, "share_rows": fam_share}


def search_index(p):
    idx = [{"l": f["label"], "k": "Drug family", "h": f"index.html#fam-{f['id']}"} for f in p["families"]]
    idx += [{"l": t["label"], "k": t["family_label"], "h": f"{t['id']}.html"} for t in p["types"].values() if t["page"]]
    idx += [{"l": x["label"], "k": "Test", "h": f"tests.html#{x['id']}"} for x in p["tests"].values()]
    idx += [{"l": b["label"], "k": "Biomarker, companion diagnostics", "h": f"cdx.html#bm-{b['id']}"}
            for b in p["cdx"]["biomarkers"]]
    return json.dumps(idx, separators=(",", ":"))


def main(release=False):
    p = json.loads((HERE / "data" / "panel.json").read_text())
    env = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=select_autoescape(["html", "j2"]),
                      trim_blocks=True, lstrip_blocks=True)
    env.filters["fmt"] = charts.fmt
    env.filters["nprod"] = lambda ms: sum(len(m["products"]) for m in ms)
    env.filters["chg"] = lambda d: change_text(d["change"], d["strength"]) if d else "–"
    common = {"meta": p["meta"], "summary": p["summary"], "preview": not release, "types": p["types"],
              "families": p["families"], "tests": p["tests"], "lifesci": LIFESCI, "tracker_labels": TRACKER_LABELS,
              "tiers": TIERS, "search": search_index(p), "sponsor_grouping": p["sponsor_grouping"],
              "withheld": [b["label"] for b in p["biomarker_keys"] if not b["shown"]]}
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)

    def render(name, out, **ctx):
        (DIST / out).write_text(env.get_template(name).render(**common, **ctx))
    render("index.html.j2", "index.html", page="index", **home_context(p))
    for t in p["types"].values():
        if t["page"]:
            render("type.html.j2", f"{t['id']}.html", page=t["id"], t=t, **type_context(t, p))
    render("tests.html.j2", "tests.html", page="tests")
    render("cdx.html.j2", "cdx.html", page="cdx", cdx=p["cdx"], **cdx_context(p))
    render("methods.html.j2", "methods.html", page="methods", prec=p["precision"], bkeys=p["biomarker_keys"])
    render("status.html.j2", "status.html", page="status")
    for f in (HERE / "static").iterdir():
        shutil.copy(f, DIST / f.name)
    (DIST / ".nojekyll").touch()
    print(f"site/dist: {sum(1 for _ in DIST.rglob('*') if _.is_file())} files{'' if release else ' (preview)'}")


if __name__ == "__main__":
    main(release="--release" in sys.argv)
