"""NIH funding layer: a figure reaches a page only when its drug type passed the accuracy bar.

The rule this file enforces, from docs/funding.md: a drug type is shown when a labeled sample of the
projects its phrases return was at least LOW correct; a type with no separating phrase carries no figure
at all; and anything else says why instead of printing a number. Needs site/data/panel.json
(transform.panel) and site/dist (site/build.py); skipped when either is missing.
"""
import json
import re
from pathlib import Path

import pytest

from precision.score import LOW

ROOT = Path(__file__).resolve().parents[1]
PANEL = ROOT / "site" / "data" / "panel.json"
DIST = ROOT / "site" / "dist"
STATUSES = ("shown", "low_precision", "not_scored", "no_terms")
FIGURES = ("projects", "amount", "early", "recent", "change", "strength", "amount_change",
           "amount_recent", "projects_recent", "institutes", "organizations")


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


def block(html):
    """The funding section of a built drug type page."""
    m = re.search(r'<details class="layer"[^>]*id="funding">(.*?)</details>', html, re.S)
    return m.group(1) if m else ""


def test_every_type_carries_a_known_status(p):
    for k, t in p["types"].items():
        assert t["funding"]["status"] in STATUSES, (k, t["funding"]["status"])


def test_figures_exist_only_where_the_type_is_shown(p):
    for k, t in p["types"].items():
        f, shown = t["funding"], t["funding"]["status"] == "shown"
        for key in FIGURES:
            assert (key in f) == shown, (k, key, f["status"])


def test_a_withheld_or_unscored_type_prints_no_number(p, pages):
    """The page explains itself instead: no dollars, no project-year count, no chart."""
    for k, t in p["types"].items():
        if not t["page"] or t["funding"]["status"] == "shown":
            continue
        b = block(pages[f"{k}.html"])
        assert b, k
        assert "$" not in b, (k, t["funding"]["status"])
        assert "<svg" not in b and 'class="fig"' not in b, k
        # The only numbers a withheld type may print are the sampled accuracy and the bar it missed.
        left = b.replace(f"{int(LOW * 100)}%", "")
        if t["funding"].get("precision") is not None:
            left = left.replace(f"{round(t['funding']['precision'] * 100)}%", "")
        assert not re.search(r"\b\d[\d,]*\b", left), (k, t["funding"]["status"], left[:200])


def test_a_shown_type_passed_the_bar_and_prints_its_figures(p, pages):
    for k, t in p["types"].items():
        f = t["funding"]
        if f["status"] != "shown":
            continue
        assert f["precision"] is not None and f["precision"] >= LOW, (k, f["precision"])
        assert f["terms"], k
        if t["page"]:
            b = block(pages[f"{k}.html"])
            assert "NIH RePORTER" in b and p["meta"]["snapshots"]["reporter"] in b, k


def test_withheld_types_say_why_on_the_page(p, pages):
    said = {"low_precision": "Withheld", "not_scored": "Not shown yet", "no_terms": "No funding figure"}
    for k, t in p["types"].items():
        if not t["page"] or t["funding"]["status"] == "shown":
            continue
        assert said[t["funding"]["status"]] in block(pages[f"{k}.html"]), (k, t["funding"]["status"])


def test_a_catch_all_type_has_no_phrase(p):
    """Same rule as the paper counts: a type no phrase separates carries no funding figure."""
    import yaml
    terms = yaml.safe_load((ROOT / "taxonomy" / "literature_terms.yaml").read_text())["drug_types"]
    for k, t in p["types"].items():
        if not terms.get(k):
            assert t["funding"]["status"] == "no_terms", k


def test_yearly_figures_add_up(p):
    for k, t in p["types"].items():
        f = t["funding"]
        if f["status"] != "shown":
            continue
        assert f["recent"] == sum(v for y, v in f["projects"].items() if 2021 <= int(y) <= 2025), k
        assert f["early"] == sum(v for y, v in f["projects"].items() if 2016 <= int(y) <= 2020), k
        assert f["projects_recent"] == f["recent"], k
        assert f["amount_recent"] == sum(v for y, v in f["amount"].items() if 2021 <= int(y) <= 2025), k


def test_the_headline_is_dollars_only(p, pages):
    """Josh's call 1, 2026-12-01: dollars, and a change in dollars. No project-year count in the headline.

    The change is still gated on the project-year base, so a type too thin for a trial-style change
    figure carries no funding change either, however large its dollars.
    """
    for k, t in p["types"].items():
        f = t["funding"]
        if f["status"] != "shown":
            continue
        early = sum(v for y, v in f["amount"].items() if 2016 <= int(y) <= 2020)
        if f["change"] is None or not early:
            assert f["amount_change"] is None, k
        else:
            assert f["amount_change"] == round(f["amount_recent"] / early - 1, 3), k
        if t["page"]:
            b = block(pages[f"{k}.html"])
            head = b[:b.index('class="cw"')]
            assert head.count('class="fig"') == 2, k
            assert "project-year" not in head.lower(), k
            assert "Obligations 2021-25 vs 2016-20" in head, k


def test_the_summary_counts_only_shown_types(p):
    shown = [t for t in p["types"].values() if t["funding"]["status"] == "shown"]
    s = p["summary"]
    assert s["funding_types"] == len(shown)
    assert s["funding_projects"] == sum(t["funding"]["projects_recent"] for t in shown)
    assert s["funding_amount"] == sum(t["funding"]["amount_recent"] for t in shown)


def test_the_methods_page_states_the_rule(pages):
    m = pages["methods.html"]
    assert 'id="funding">NIH funding' in m
    assert "Project-years, not grants" in m and "intramural" in m
