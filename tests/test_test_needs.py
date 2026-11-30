"""Tests layer: every need cites a registered source, and its quote appears verbatim on the stated page."""
import re
from pathlib import Path

import pytest
import yaml

from ingest.test_sources import OUT, normalize
from transform.source_pages import pages

ROOT = Path(__file__).resolve().parents[1]
SOURCES = yaml.safe_load((ROOT / "reference" / "test_sources.yaml").read_text())
CAT = yaml.safe_load((ROOT / "taxonomy" / "tests.yaml").read_text())
NEEDS = yaml.safe_load((ROOT / "taxonomy" / "test_needs.yaml").read_text())
TYPES = yaml.safe_load((ROOT / "taxonomy" / "drug_types.yaml").read_text())["drug_types"]
TRACKER = {"qpcr_dpcr", "flow_cytometry", "ms_proteomics", "affinity_proteomics", "protein_sequencing",
           "short_read_ngs", "long_read_sequencing", "single_cell", "spatial_transcriptomics", "spatial_proteomics"}
STAGES = {"release", "characterization", "nonclinical", "clinical", "patient_selection", "follow_up"}
# Types with no tests-layer entry, on purpose. vaccine_other: platform unknown, shown as a family total only.
UNCOVERED = {"vaccine_other"}


def expand(types):
    out = []
    for t in types:
        out += NEEDS["groups"][t[6:]] if t.startswith("group:") else [t]
    return out


def squash(s):
    return re.sub(r"\s+", " ", normalize(s)).strip()


def test_groups_name_real_types():
    for g, ts in NEEDS["groups"].items():
        assert set(ts) <= set(TYPES), (g, set(ts) - set(TYPES))


@pytest.mark.parametrize("i", range(len(NEEDS["needs"])))
def test_need_fields_resolve(i):
    n = NEEDS["needs"][i]
    assert set(expand(n["types"])) <= set(TYPES), n
    assert n["test"] in CAT["tests"], n["test"]
    assert n["stage"] in STAGES, n["stage"]
    assert n["source"] in SOURCES, n["source"]
    assert 20 <= len(n["quote"]) <= 400, "quote should be one short passage"


@pytest.mark.parametrize("i", range(len(NEEDS["needs"])))
def test_quote_is_verbatim_on_page(i):
    n = NEEDS["needs"][i]
    sid = n["source"]
    if not (OUT / f"{sid}.txt").exists():
        pytest.skip(f"{sid} not downloaded (uv run python -m ingest.test_sources)")
    q, pg = squash(n["quote"]), pages(sid)
    if (OUT / f"{sid}.pdf").exists():
        assert "page" in n, f"{sid} is a PDF: give the page"
        k = n["page"] - 1
        span = " ".join(pg[k:k + 2])   # a quote may run onto the next page
        assert q in squash(span), f"quote not on p. {n['page']} of {sid}: {q[:80]}"
        assert q[:40] in squash(pg[k]), f"quote should start on p. {n['page']} of {sid}"
    else:
        assert "page" not in n, f"{sid} is one web/XML page: no page number"
        assert q in squash(pg[0]), f"quote not in {sid}: {q[:80]}"


def test_every_source_and_test_is_used():
    used_src = {n["source"] for n in NEEDS["needs"]}
    used_test = {n["test"] for n in NEEDS["needs"]}
    assert set(SOURCES) - used_src == set(), "uncited sources"
    assert set(CAT["tests"]) - used_test == set(), "catalog tests with no need"


def test_catalog_methods_and_tracker_ids():
    for tid, t in CAT["tests"].items():
        assert t["method"] in CAT["methods"], tid
        assert set(t.get("tracker", [])) <= TRACKER, tid


def test_source_registry_fields():
    for sid, s in SOURCES.items():
        assert {"title", "issuer", "year", "tier", "status", "url"} <= set(s), sid
        assert s["tier"] in {"guidance", "consensus", "review"}, sid
        if s["tier"] == "review":
            assert s.get("doi") and s.get("link"), f"{sid}: reviews cite a DOI link"


def test_coverage_is_explicit():
    covered = {t for n in NEEDS["needs"] for t in expand(n["types"])}
    assert set(TYPES) - covered == UNCOVERED


def test_catalog_entries_have_only_known_fields():
    """An unquoted comma in a flow-style YAML value splits it into a stray key (and truncates the label)."""
    for k, v in CAT["tests"].items():
        assert set(v) <= {"label", "method", "tracker", "note"}, (k, set(v))
        assert isinstance(v["label"], str) and v["method"] in CAT["methods"], k
