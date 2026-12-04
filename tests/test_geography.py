"""Geography layer and page: the counts hold together, every country that matters lands on the map, and the
maps draw every shape once."""
import hashlib
import json
import re
import sys
from pathlib import Path

import pytest

from transform import geography

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "site"))
import build  # noqa: E402
import geo  # noqa: E402

PANEL = ROOT / "site" / "data" / "panel.json"
DIST = ROOT / "site" / "dist" / "geography.html"
NE_MD5 = "21abb20e7c74fc0c66b8dd955f8f7f73"  # ne_110m_admin_0_countries.geojson, downloaded 2026-12-04


@pytest.fixture(scope="module")
def g():
    if not PANEL.exists():
        pytest.skip("no panel built")
    p = json.loads(PANEL.read_text())
    if "geography" not in p:
        pytest.skip("panel built before the geography layer")
    return p["geography"]


def test_tile_grid_has_every_state_once():
    assert set(geo.US_TILES) == set(geography.US_NAMES.values())
    assert len(set(geo.US_TILES.values())) == len(geo.US_TILES) == 51


def test_equal_earth_bounds():
    assert geo.equal_earth(0, 0) == (0, 0)
    x, _ = geo.equal_earth(180, 0)
    _, y = geo.equal_earth(0, 90)
    assert x == pytest.approx(2.7066, abs=1e-3) and y == pytest.approx(1.3174, abs=1e-3)


def test_pinned_outlines_match_their_record():
    d = json.loads((ROOT / "reference" / "geo" / "countries-110m.json").read_text())
    assert d["md5"] == NE_MD5, "the outlines were rebuilt from a different Natural Earth file: update NE_MD5 and the folder's notes"
    isos = [c["iso"] for c in d["countries"]]
    assert len(isos) == len(set(isos)) == 175


def test_bins_are_increasing_and_cover_every_count():
    vals = [1, 2, 3, 5, 8, 13, 40, 90, 200, 900, 5000]
    edges = build.bins(vals)
    assert edges == sorted(set(edges)) and edges[0] > 1 and len(edges) <= 4
    assert {build.bin_of(v, edges) for v in vals} <= {f"m{i}" for i in range(1, 6)}
    assert build.bin_of(0, edges) == "m0"
    assert len(build.bin_labels(edges)) == len(edges) + 1


def test_every_country_with_trials_has_a_code(g):
    """A country name without a code would be missing from the map and from its region: any name with 20 or more
    trials in a period must be in ctgov_countries.yaml with an ISO code."""
    a = g["selections"]["all"]["c"]
    big = {k for k, (e, r) in a.items() if max(e, r) >= 20}
    missing = sorted(k for k in big if not (g["countries"].get(k) or {}).get("iso"))
    assert not missing, missing


def test_every_coded_country_is_drawn_or_named_small(g):
    shapes = {c["iso"] for c in geo.countries()}
    small = set(geography.countries_small())
    for k, v in g["countries"].items():
        if v["iso"]:
            assert v["iso"] in shapes or v["iso"] in small, (k, v["iso"])


def test_counts_hold_together(g):
    for sid, x in g["selections"].items():
        assert x["listed"] <= x["trials"], sid
        assert x["multi"] <= x["listed"], sid
        for k, (e, r) in x["c"].items():
            assert r <= x["listed"] and e <= x["listed_early"], (sid, k)
        assert x["regions"]["XX"] <= x["listed"], sid
        us = x["c"].get("United States", [0, 0])
        assert x["regions"]["US"] == us[1], sid
        for ab, (e, r) in x["s"].items():
            assert r <= us[1] and e <= us[0], (sid, ab)


def test_every_page_type_has_a_selection(g):
    p = json.loads(PANEL.read_text())
    pages = {k for k, t in p["types"].items() if t["page"]}
    assert pages <= set(g["selections"])
    assert {f["id"] for f in p["families"]} <= set(g["selections"])


def test_page_draws_each_shape_once():
    if not DIST.exists():
        pytest.skip("site not built")
    html = DIST.read_text()
    world = html[html.index('<svg class="chart map"'):]
    world = world[:world.index("</svg>")]
    keys = re.findall(r'<path class="m\d" data-k="([^"]+)"', world)
    assert len(keys) == len(set(keys)) == 175
    tiles = re.findall(r'<g class="m\d" data-k="([A-Z]{2})"', html)
    assert sorted(tiles) == sorted(geo.US_TILES)
    assert "—" not in html
