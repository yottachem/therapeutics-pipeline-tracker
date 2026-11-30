"""Biomarker/assay trial counts: the terms resolve, the matching rules behave on known criteria lines, and every
shown key has a complete precision sample at or above the bar."""
from pathlib import Path

import pandas as pd
import pytest

from ingest.ctgov_biomarkers import terms
from transform.biomarker_trials import LOW, counting_match, phrase_rx, rule

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "cache"
T = terms()


def counts(kind, key, text):
    return counting_match(text, *rule(kind, T[kind][key])) is not None


def test_every_cdx_biomarker_has_an_entry():
    layer = CACHE / "cdx_layer.csv"
    if not layer.exists():
        pytest.skip("run transform.cdx first")
    ids = set(pd.read_csv(layer, dtype=str).biomarker_id.str.split("; ").explode())
    assert ids <= set(T["biomarkers"]), sorted(ids - set(T["biomarkers"]))
    assert set(T["group_claims"]) <= set(T["biomarkers"])


def test_every_trials_entry_compiles():
    for kind in ("biomarkers", "assays"):
        for k, v in T[kind].items():
            if v.get("trials"):
                rule(kind, v)


@pytest.mark.parametrize("phrases,text,hit", [
    (["FISH"], "HER2 amplified by FISH", True),
    (["FISH"], "known fish allergy", False),
    (["ctDNA"], "detectable ctDNAs at baseline", True),
    (["MSS"], "microsatellite stable (mss)", False),
])
def test_phrase_rx(phrases, text, hit):
    assert bool(phrase_rx(phrases).search(text)) is hit


@pytest.mark.parametrize("kind,key,text,hit", [
    # selection on a result counts
    ("biomarkers", "her2", "* HER2-positive breast cancer (IHC 3+ or ISH+)", True),
    ("biomarkers", "egfr", "* No known sensitizing EGFR mutation", True),
    ("biomarkers", "fgfr", "4. Documentation of FGFR2 gene alteration and must have failed one FGFR inhibitor.", True),
    # drug classes and prior therapy do not
    ("biomarkers", "her2", "* Prior anti-HER2 therapy is allowed", False),
    ("biomarkers", "ezh2", "* No prior EZH2 inhibitor", False),
    ("biomarkers", "esr1", "* Prior therapy targeting estrogen receptor 1 (ESR1)", False),
    ("biomarkers", "alk", "* Subjects with a known ALK translocation must have received an ALK inhibitor", False),
    ("biomarkers", "ras", "* Prior treatment with oxaliplatin, and cetuximab for patients who had KRAS wild-type tumours",
     False),
    # status irrelevant or optional does not
    ("biomarkers", "pi3k_akt", "* Participants with lymphoma, regardless of PIK3CA mutation status", False),
    ("biomarkers", "pdl1", "* Patients may have ANY PD-L1 expression", False),
    ("biomarkers", "hrd", "* Tissue for HRD testing (optional);", False),
    # assays: PCR needs a genetic marker on the line and never counts infection or cell persistence
    ("assays", "pcr", "* MSI-H by PCR or NGS", True),
    ("assays", "pcr", "* Negative SARS-CoV-2 PCR test", False),
    ("assays", "pcr", "* Contraception until CAR T-cells are no longer present by PCR after infusion", False),
    ("assays", "ish", "* Uncontrolled hypertension (WHO-ISH guidelines)", False),
])
def test_counting_rules(kind, key, text, hit):
    assert counts(kind, key, text) is hit


@pytest.fixture(scope="module")
def summary():
    f = ROOT / "precision" / "biomarker_summary.csv"
    if not f.exists():
        pytest.skip("run precision.score_biomarkers first")
    return pd.read_csv(f)


def test_every_key_and_the_union_is_sampled(summary):
    keys = {(kind, k) for kind in ("biomarkers", "assays") for k, v in T[kind].items() if v.get("trials")}
    have = set(zip(summary.kind, summary.key))
    assert keys - have == set(), sorted(keys - have)
    assert ("union", "any_biomarker") in have


def test_current_sample_is_fully_labeled():
    d = pd.read_csv(ROOT / "precision" / "biomarker_labels.csv", dtype=str).fillna("")
    open_ = d[d.current.eq("True") & d.label.eq("")]
    assert open_.empty, open_[["key", "nct"]].values.tolist()


def test_shown_rows_meet_the_bar(summary):
    f = CACHE / "biomarker_trials.csv"
    if not f.exists():
        pytest.skip("run transform.biomarker_trials first")
    d = pd.read_csv(f)
    assert d[d.shown].precision.ge(LOW).all()
    low = set(summary[summary.precision < LOW].key)
    assert not (set(d[d.shown].key) & low)
    share = pd.read_csv(CACHE / "biomarker_selected_share.csv")
    assert share.shown.all() and share.precision.ge(LOW).all()
