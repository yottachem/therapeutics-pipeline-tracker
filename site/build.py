"""Build the site into site/dist from site/data/panel.json (transform.panel).
Pages: home (families chart + drug type table), one page per drug type, tests, companion diagnostics, geography,
methods, status. Same stack as lifesci-tools-tracker: Jinja templates, server-rendered SVG charts, no framework.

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
import geo  # noqa: E402  (site/geo.py)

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
            "fund_change": change_text(fund.get("change"), fund.get("strength")) if fund["status"] == "shown" else "–",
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


def nice(v):
    """Round a bin edge to 1, 2 or 5 times a power of ten (at least 1)."""
    if v <= 1:
        return 1
    m = 10 ** (len(str(int(v))) - 1)
    return min((x * m for x in (1, 2, 5, 10) if x * m >= v * 0.75), key=lambda x: abs(x - v))


def bins(values):
    """Lower edges of bins 2..5 for the nonzero counts: quantile edges rounded to nice numbers, deduplicated.
    A value v falls in bin 1 + (number of edges <= v)."""
    vs = sorted(v for v in values if v > 0)
    if len(vs) < 2:
        return []
    edges = []
    for q in (0.4, 0.65, 0.85, 0.95):
        e = nice(vs[min(len(vs) - 1, int(q * len(vs)))])
        if e > (edges[-1] if edges else 1):
            edges.append(e)
    return edges


def bin_of(v, edges):
    return "m0" if not v else f"m{1 + sum(v >= e for e in edges)}"


def bin_labels(edges):
    lo = [1] + edges
    return [f"{a:,}+" if i == len(lo) - 1 else (f"{a:,}" if b - 1 == a else f"{a:,}-{b - 1:,}")
            for i, (a, b) in enumerate(zip(lo, edges + [None]))]


def geo_title(name, early, recent, listed, what="trials"):
    share = f" ({recent / listed:.0%} of {what} listing a site)" if listed and recent else ""
    return f"{name}: {recent:,} {what} 2021-25{share}; 2016-20: {early:,}"


def geography_context(p):
    g, base = p["geography"], p["meta"]["min_base"]
    names = g["countries"]
    data, fills = {}, {}
    for sid, x in g["selections"].items():
        cb = bins([v[1] for v in x["c"].values()])
        sb = bins([v[1] for v in x["s"].values()])
        data[sid] = {"l": x["label"], "g": x["group"], "t": x["trials"], "L": x["listed"], "m": x["multi"],
                     "r": x["regions"], "c": x["c"], "s": x["s"], "cb": cb, "sb": sb,
                     "cl": bin_labels(cb), "sl": bin_labels(sb)}
    a = g["selections"]["all"]
    cb, sb = data["all"]["cb"], data["all"]["sb"]
    world = {}
    for k, (e, r) in a["c"].items():
        iso = (names.get(k) or {}).get("iso")
        if iso and r >= world.get(iso, (None, None, -1))[2]:
            world[iso] = (bin_of(r, cb), geo_title(names[k]["name"], e, r, a["listed"]), r)
    world_svg = geo.world({k: v[:2] for k, v in world.items()}, desc="Industry trials started 2021-25, by country where they list a site")
    us_listed = a["c"].get("United States", [0, 0])[1]
    us_svg = geo.us_tiles({ab: (bin_of(r, sb), geo_title(ab, e, r, us_listed, "US trials")) for ab, (e, r) in a["s"].items()},
                          desc="Industry trials started 2021-25 with a US site, by state")
    rows = []
    for k, (e, r) in sorted(a["c"].items(), key=lambda kv: -kv[1][1]):
        ch, st = (None, None) if e < p["meta"]["min_base_low"] else (round(r / e - 1, 3), "full" if e >= base else "lower")
        rows.append({"k": k, "name": (names.get(k) or {}).get("name", k), "early": e, "recent": r,
                     "share": r / a["listed"] if a["listed"] else None, "change": change_text(ch, st)})
    reg_rows = []
    for sid in ["all"] + [f["id"] for f in p["families"]]:
        x = g["selections"][sid]
        reg_rows.append({"id": sid, "label": x["label"], "listed": x["listed"], "early": x["listed_early"],
                         "r": {k: (v / x["listed"] if x["listed"] else None) for k, v in x["regions"].items()},
                         "re": {k: (v / x["listed_early"] if x["listed_early"] else None) for k, v in x["regions_early"].items()},
                         "multi": x["multi"] / x["listed"] if x["listed"] else None})
    groups = {}
    for sid, x in g["selections"].items():
        groups.setdefault(x["group"], []).append((sid, x["label"]))
    return {"world_svg": world_svg, "us_svg": us_svg, "rows": rows, "reg_rows": reg_rows, "geo": g,
            "sel_groups": groups, "all": a, "legend": data["all"]["cl"], "us_legend": data["all"]["sl"],
            "geo_data": json.dumps({"sel": data, "names": {k: [v["iso"], v["name"]] for k, v in names.items()},
                                    "base": base, "low": p["meta"]["min_base_low"]}, separators=(",", ":"))}


def where_line(t, p):
    """The type page's one line on geography: the top countries, 2021-25, as shares of trials listing a site."""
    x = p["geography"]["selections"].get(t["id"])
    if not x or not x["listed"]:
        return None
    names = p["geography"]["countries"]
    top = sorted(x["c"].items(), key=lambda kv: -kv[1][1])[:4]
    return {"listed": x["listed"], "top": [((names.get(k) or {}).get("name", k), v[1] / x["listed"]) for k, v in top]}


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
            render("type.html.j2", f"{t['id']}.html", page=t["id"], t=t, where=where_line(t, p), **type_context(t, p))
    render("tests.html.j2", "tests.html", page="tests")
    render("cdx.html.j2", "cdx.html", page="cdx", cdx=p["cdx"], **cdx_context(p))
    render("geography.html.j2", "geography.html", page="geography", **geography_context(p))
    render("methods.html.j2", "methods.html", page="methods", prec=p["precision"], bkeys=p["biomarker_keys"])
    render("status.html.j2", "status.html", page="status")
    for f in (HERE / "static").iterdir():
        shutil.copy(f, DIST / f.name)
    (DIST / ".nojekyll").touch()
    print(f"site/dist: {sum(1 for _ in DIST.rglob('*') if _.is_file())} files{'' if release else ' (preview)'}")


if __name__ == "__main__":
    main(release="--release" in sys.argv)
