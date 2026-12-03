"""Site: the panel carries only figures that passed their checks, and the built pages link to what exists.
Needs site/data/panel.json (transform.panel) and site/dist (site/build.py); skipped when either is missing."""
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PANEL = ROOT / "site" / "data" / "panel.json"
DIST = ROOT / "site" / "dist"


@pytest.fixture(scope="module")
def p():
    if not PANEL.exists():
        pytest.skip("run transform.panel first")
    return json.loads(PANEL.read_text())


@pytest.fixture(scope="module")
def pages():
    if not (DIST / "index.html").exists():
        pytest.skip("run site/build.py first")
    return {f.name: f.read_text() for f in DIST.glob("*.html")}


def test_family_total_only_types_get_no_page(p, pages):
    hidden = [k for k, t in p["types"].items() if not t["page"]]
    assert hidden == ["vaccine_other"]
    assert "vaccine_other.html" not in pages
    vac = next(f for f in p["families"] if f["id"] == "vaccines")
    assert "vaccine_other" in vac["types"]  # counted in the family total


def test_every_page_type_has_a_page(p, pages):
    for k, t in p["types"].items():
        assert (f"{k}.html" in pages) is t["page"], k


def test_phase_groups_add_up_to_the_yearly_total(p):
    for k, t in p["types"].items():
        tr = t["trials"]
        for y, n in tr["by_year"].items():
            assert sum(v[y] for v in tr["by_phase"].values()) == n, (k, y)


def test_change_follows_the_base_rule(p):
    blocks = [t["trials"] for t in p["types"].values()] + [f["trials"] for f in p["families"]]
    for b in blocks:
        if b["early"] < p["meta"]["min_base_low"]:
            assert b["change"] is None
        else:
            assert b["strength"] == ("full" if b["early"] >= p["meta"]["min_base"] else "lower")


def test_withheld_biomarkers_never_shown(p):
    withheld = {b["key"] for b in p["biomarker_keys"] if not b["shown"]}
    assert withheld, "expected the withheld keys from docs/biomarker-cdx.md"
    for t in p["types"].values():
        assert not {b["key"] for b in t["biomarkers"]["named"]} & withheld, t["id"]


def test_paper_counts_only_where_shown(p):
    for t in p["types"].values():
        for x in t["tests"]:
            assert (x["papers"] is not None) == (x["papers_status"] == "shown"), (t["id"], x["test"])


def test_every_test_row_has_a_source_and_quote(p):
    for t in p["types"].values():
        for x in t["tests"]:
            assert x["source"]["link"].startswith("http") and x["source"]["quote"], (t["id"], x["test"])


def test_cdx_totals(p):
    c = p["cdx"]
    assert len(c["listings"]) == p["summary"]["cdx_listings"]
    assert sum(r[b] for r in c["table"] for b in c["bins"]) == p["summary"]["cdx_listings"]


def test_low_accuracy_types_are_flagged(p, pages):
    for k, t in p["types"].items():
        if t["page"] and t["precision"] and t["precision"]["low"]:
            assert "Lower accuracy" in pages[f"{k}.html"], k


def test_internal_links_and_anchors_resolve(pages):
    ids = {name: set(re.findall(r'\bid="([^"]+)"', html)) for name, html in pages.items()}
    bad = []
    for name, html in pages.items():
        for href in re.findall(r'href="([^"#:]*\.html)(?:#([^"]*))?"', html):
            target, anchor = href
            if target not in pages or (anchor and anchor not in ids[target]):
                bad.append((name, target, anchor))
    search = re.search(r"idx = (\[.*?\]);", pages["index.html"]).group(1)
    for h in json.loads(search):
        target, _, anchor = h["h"].partition("#")
        if target not in pages or (anchor and anchor not in ids[target]):
            bad.append(("search", target, anchor))
    assert not bad, bad[:10]


def test_no_em_dashes_and_the_whole_build_agrees_on_preview_or_release(pages):
    """A page is a preview, banner and noindex together, or it is released without either.

    Until the launch gate cleared this asserted noindex on every page, which is the same check while
    nothing is published. What matters now that the site can be released is that no build is half of
    each: a page carrying the banner but indexable, or indexed while still saying it is not published,
    is the failure that would put a preview into search results. The two switches are one flag
    (`site/build.py --release`, carried by `refresh.py --release`), so this holds that they stay one.
    """
    state = {}
    for name, html in pages.items():
        assert "—" not in html, name
        noindex = 'name="robots" content="noindex"' in html
        banner = '<div class="preview">' in html
        assert noindex == banner, (name, "noindex and the preview banner disagree")
        state[name] = noindex
    assert len(set(state.values())) == 1, {k: v for k, v in state.items() if v != state["index.html"]}


def test_chart_labels_fit_inside_the_chart(pages):
    """A label wider than its column is clipped at the left edge of the SVG (home chart, 2026-11-30)."""
    for name, html in pages.items():
        for svg in re.findall(r"<svg [^>]*viewBox=\"0 0 (\d+) \d+\"[^>]*>(.*?)</svg>", html, re.S):
            for x, label in re.findall(r'<text x="([\d.]+)"[^>]*text-anchor="end" class="axis lab">([^<]*)</text>', svg[1]):
                assert float(x) - len(label) * 7.3 >= 0, (name, label)


def test_platform_rows_carry_a_source_and_quote(p):
    """Nothing about a vendor reaches a page uncited, and a vendor page never supports a method claim."""
    seen = 0
    for x in p["tests"].values():
        for m in x["platforms"]:
            assert m["source"]["quote"] and m["source"]["url"].startswith("http"), (x["id"], m["id"])
            assert m["source"]["tier"] != "vendor", (x["id"], m["id"])
            for pr in m["products"]:
                assert pr["vendor"] and pr["source"]["quote"], (x["id"], pr["name"])
                seen += 1
    assert seen == p["summary"]["platform_products"]


def test_platform_products_appear_on_the_tests_page(p, pages):
    html = pages["tests.html"]
    for x in p["tests"].values():
        for m in x["platforms"]:
            for pr in m["products"]:
                assert pr["name"] in html, pr["name"]
