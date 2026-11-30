"""Sponsor grouping: a group never invents or hides a registered ClinicalTrials.gov name.

The rule the site states (Josh, 2026-11-30): the registered name stays visible with its own trial count,
grouping only changes ranking and stacking, and a merge that rests on an outside fact carries a source.
"""
import json
from pathlib import Path

import pandas as pd
import pytest

from transform import sponsors

ROOT = Path(__file__).resolve().parents[1]
PANEL = ROOT / "site" / "data" / "panel.json"
GROUPS = sponsors.load()


@pytest.fixture(scope="module")
def p():
    if not PANEL.exists():
        pytest.skip("run transform.panel first")
    return json.loads(PANEL.read_text())


@pytest.fixture(scope="module")
def registered():
    f = ROOT / "data" / "cache" / "trials.parquet"
    if not f.exists():
        pytest.skip("run transform.classify first")
    tr = pd.read_parquet(f, columns=["sponsor", "sponsor_class", "therapeutic", "start"])
    return set(tr[tr.therapeutic & tr.sponsor_class.eq("INDUSTRY")].sponsor.dropna())


def test_the_file_parses_and_every_member_is_a_real_registered_name(registered):
    assert GROUPS, "reference/sponsor_groups.yaml is empty"
    for key, g in GROUPS.items():
        assert g["label"].strip() == g["label"] and g["label"]
        assert g["members"], key
        for m in g["members"]:
            assert m["name"] in registered, (key, m["name"])


def test_no_name_is_claimed_by_two_groups():
    seen = {}
    for key, g in GROUPS.items():
        for m in g["members"]:
            assert m["name"] not in seen, (m["name"], seen.get(m["name"]), key)
            seen[m["name"]] = key


def test_every_basis_is_known_and_an_ownership_claim_carries_its_source():
    for key, g in GROUPS.items():
        for m in g["members"]:
            assert m["basis"] in sponsors.BASES, (key, m["name"], m["basis"])
            if m["basis"] == "own_name":
                assert g["label"].split()[0].lower() in m["name"].lower(), (g["label"], m["name"])
            if m["basis"] == "stated":
                # The name must say the group, or another member of it (Juno states Celgene, Celgene states BMS).
                said = [g["label"].split()[0]] + [o["name"] for o in g["members"] if o is not m]
                assert any(s.lower() in m["name"].lower() for s in said), (g["label"], m["name"])
            if m["basis"] == "ownership":
                assert m.get("note") and m.get("quote"), (key, m["name"])
                assert str(m.get("source", "")).startswith("http"), (key, m["name"])


def test_the_two_mercks_stay_apart():
    """US Merck (Merck Sharp & Dohme) and Merck KGaA are different companies; a merge would be a real error."""
    idx = sponsors.index(GROUPS)
    msd = [n for n in idx if n.startswith("Merck Sharp")]
    kgaa = [n for n in idx if "KGaA" in n or "Merck Healthcare" in n]
    for a in msd:
        for b in kgaa:
            assert idx[a][0] != idx[b][0], (a, b)


def test_simplify_only_trims_legal_entity_words():
    cases = {"Qilu Pharmaceutical Co., Ltd.": "Qilu Pharmaceutical", "Novo Nordisk A/S": "Novo Nordisk",
             "Incyte Corporation": "Incyte", "UCB Biopharma SRL": "UCB Biopharma",
             "Janssen Vaccines & Prevention B.V.": "Janssen Vaccines & Prevention",
             "Kite, A Gilead Company": "Kite, A Gilead Company", "AstraZeneca": "AstraZeneca"}
    for raw, want in cases.items():
        assert sponsors.simplify(raw) == want, raw
    assert sponsors.simplify("Inc.")  # a name of nothing but legal words is left alone, never emptied


def test_group_totals_equal_their_members_and_rows_are_ranked(p):
    for key, t in p["types"].items():
        rows = t["trials"]["sponsors"]
        assert len(rows) <= 8
        for r in rows:
            assert r["trials"] == sum(m["trials"] for m in r["members"]), (key, r["label"])
            assert r["split"] == (len(r["members"]) > 1 or sponsors.simplify(r["members"][0]["name"]) != r["label"])
        assert [r["trials"] for r in rows] == sorted((r["trials"] for r in rows), reverse=True), key
        assert t["trials"]["sponsor_groups"] <= t["trials"]["sponsor_count"]


def test_a_grouped_row_prints_its_registered_names_on_the_page(p):
    dist = ROOT / "site" / "dist"
    if not (dist / "index.html").exists():
        pytest.skip("run site/build.py first")
    for key, t in p["types"].items():
        if not t["page"]:
            continue
        html = (dist / f"{key}.html").read_text()
        for r in t["trials"]["sponsors"]:
            if r["split"]:
                for m in r["members"]:
                    assert m["name"].replace("&", "&amp;") in html, (key, m["name"])
