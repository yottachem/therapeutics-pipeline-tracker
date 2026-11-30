"""Demand-signal terms: keys resolve, phrases are filter-safe, excluded pairs are real tests-layer pairs."""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
TERMS = yaml.safe_load((ROOT / "taxonomy" / "literature_terms.yaml").read_text())
TYPES = yaml.safe_load((ROOT / "taxonomy" / "drug_types.yaml").read_text())["drug_types"]
TESTS = yaml.safe_load((ROOT / "taxonomy" / "tests.yaml").read_text())["tests"]
# Catch-alls and types no phrase separates: no terms, no demand signal (see the file header).
NO_TERMS = {"other_cell", "other_t_cell", "other_viral_vector", "other_oligo", "other_peptide", "vaccine_other",
            "small_molecule", "hormone_cytokine"}
FORBIDDEN = re.compile(r"[(),/'\"]")


def test_drug_type_keys_resolve():
    assert set(TERMS["drug_types"]) <= set(TYPES)
    assert set(TYPES) - set(TERMS["drug_types"]) == NO_TERMS


def test_every_catalog_test_has_terms():
    assert set(TERMS["tests"]) == set(TESTS)
    assert all(TERMS["tests"][t] for t in TESTS)


def test_phrases_are_filter_safe():
    for side in ("drug_types", "tests"):
        for k, ps in TERMS[side].items():
            assert len(ps) == len(set(p.lower() for p in ps)), (k, "duplicate phrase")
            for p in ps:
                assert p == p.strip() and not FORBIDDEN.search(p), (k, p)


def test_excluded_pairs_are_tests_layer_pairs():
    from transform.tests_layer import matrix
    m = matrix()
    real = {f"{r.drug_type}|{r.test}" for r in m.itertuples()}
    assert set(TERMS.get("exclude_pairs", [])) <= real
