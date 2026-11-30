"""Companion diagnostic layer: every FDA-listed device has a platform backed by FDA text, every listing a drug
type, a date and a biomarker group."""
import re
from pathlib import Path

import pandas as pd
import pytest
import yaml

from ingest.cdx import app_text, summary_text
from transform.cdx import TAX

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "cache"
pytestmark = pytest.mark.skipif(not (CACHE / "cdx_layer.csv").exists(), reason="run transform.cdx first")


@pytest.fixture(scope="module")
def cfg():
    return yaml.safe_load(TAX.read_text())


@pytest.fixture(scope="module")
def plat():
    return pd.read_csv(CACHE / "cdx_platforms.csv", dtype=str).fillna("")


@pytest.fixture(scope="module")
def layer():
    return pd.read_csv(CACHE / "cdx_layer.csv", dtype=str).fillna("")


def test_mapped_platforms_are_defined(cfg):
    names = set(cfg["platforms"])
    assert set(cfg["product_codes"].values()) <= names
    assert set(cfg["apps"].values()) <= names


def test_every_application_has_a_platform_and_a_quote(plat):
    assert (plat.platform != "").all(), plat[plat.platform == ""].base_app.tolist()
    assert (plat.quote != "").all(), plat[plat.quote == ""].base_app.tolist()
    assert (plat.source_url != "").all()


def test_quotes_are_in_the_fda_text_and_match_the_platform(cfg, plat):
    extra = cfg.get("extra_sources", {})
    for r in plat.itertuples():
        texts = [r.generic, summary_text(r.base_app), app_text(r.base_app)]
        if r.base_app in extra:
            texts.append((ROOT / extra[r.base_app]["file"]).read_text(errors="ignore"))
        texts = [re.sub(r"\s+", " ", t) for t in texts]
        assert any(r.quote in t for t in texts), r.base_app
        assert re.search(cfg["platforms"][r.platform]["pattern"], r.quote, re.I), r.base_app


def test_per_application_entries_are_listed_devices(cfg, plat):
    stale = set(cfg["apps"]) - set(plat.base_app)
    assert not stale, f"cdx_platforms.yaml apps no longer on FDA's list: {sorted(stale)}"


def test_every_listing_has_drug_type_and_date(layer):
    assert (layer.drug_type != "").all(), layer[layer.drug_type == ""].drug.tolist()
    assert (layer.listed != "").all()
    assert (layer.platform != "").all()


def test_every_listing_has_a_biomarker_group(layer):
    assert (layer.biomarker_id != "").all(), layer[layer.biomarker_id == ""][["biomarker", "drug"]].values.tolist()


def test_listing_dates_are_plausible(layer):
    years = layer.listed.str[:4].astype(int)
    assert years.between(1990, 2100).all(), layer[~years.between(1990, 2100)][["base_app", "listed"]].values.tolist()


def test_date_fixes_are_backed_by_fda_pages(cfg):
    for app, f in cfg.get("date_fixes", {}).items():
        page = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", (ROOT / f["file"]).read_text(errors="ignore")))
        assert f["quote"] in page, app
        m, d_, y = f["quote"].split()[-1].split("/")
        assert f["fixed"] == f"{y}-{m}-{d_}", app


def test_specimens_filled_from_fda_text_are_quoted(layer):
    filled = layer[layer.sample_source.ne("FDA list")]
    assert (filled["sample"] != "not stated").all(), filled.base_app.tolist()
    for r in filled.itertuples():
        text = summary_text(r.base_app) if r.sample_source == "FDA summary" else app_text(r.base_app)
        assert r.sample_quote in re.sub(r"\s+", " ", text), r.base_app
