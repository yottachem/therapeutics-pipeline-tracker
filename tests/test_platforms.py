"""Platforms layer: every method and product is cited, and every quote appears in its source's fetched text."""
from pathlib import Path

import pytest
import yaml

from transform.platforms import load, rows

ROOT = Path(__file__).resolve().parents[1]
TEXT = ROOT / "data" / "raw" / "platform_sources"
TAX, SRCS, TESTS = load()


def text(sid):
    f = TEXT / f"{sid}.txt"
    if not f.exists():
        pytest.skip(f"run ingest.platform_sources ({sid})")
    return f.read_text()


def entries():
    for test, es in (TAX.get("platforms") or {}).items():
        for e in es:
            yield test, e


def test_every_test_id_and_method_id_exists():
    for test, e in entries():
        assert test in TESTS["tests"], test
        assert e["method"] in TAX["methods"], e["method"]


def test_every_source_is_registered():
    for test, e in entries():
        ids = [e["source"]] + [p["source"] for p in e.get("products") or []]
        for sid in ids:
            assert sid in SRCS, (test, sid)
            assert SRCS[sid]["tier"] in ("peer_reviewed", "standards", "preprint", "vendor"), sid
            assert str(SRCS[sid]["url"]).startswith("http"), sid


def test_every_quote_is_in_its_source_text():
    for test, e in entries():
        pairs = [(e["source"], e["quote"])] + [(p["source"], p["quote"]) for p in e.get("products") or []]
        for sid, q in pairs:
            assert q in text(sid), (test, sid, q[:60])


def test_products_name_their_vendor_and_are_not_duplicated():
    for test, e in entries():
        seen = set()
        for p in e.get("products") or []:
            assert p["name"] and p["vendor"], (test, p)
            key = (p["vendor"].lower(), p["name"].lower())
            assert key not in seen, (test, key)
            seen.add(key)


def test_a_vendor_source_only_supports_its_own_product():
    """A company's own page or release is evidence that it offers the product, never a method claim."""
    for test, e in entries():
        assert SRCS[e["source"]]["tier"] != "vendor", (test, e["method"])


def test_methods_are_unique_per_test():
    for test, es in (TAX.get("platforms") or {}).items():
        ms = [e["method"] for e in es]
        assert len(ms) == len(set(ms)), test


def test_rows_build():
    df = rows()
    assert len(df) and df.method_label.notna().all()


def test_a_vendor_sourced_product_is_marked_self_reported():
    """Call: cross-validated sources only, and where a vendor's own page is the sole evidence the listing says so.
    The panel flag drives the Self-reported chip on tests.html, so the marking cannot be lost in the template."""
    from transform.panel import platform_layer
    layer, _ = platform_layer()
    if not layer:
        pytest.skip("run transform.platforms")
    for test, ms in layer.items():
        for m in ms:
            for p in m["products"]:
                assert p["self_reported"] == (p["source"]["tier"] == "vendor"), (test, p["name"])
    page = ROOT / "site" / "dist" / "tests.html"
    if not page.exists():
        pytest.skip("run site/build.py")
    html = page.read_text()
    flagged = [p["name"] for ms in layer.values() for m in ms for p in m["products"] if p["self_reported"]]
    assert html.count('class="flag sr">Self-reported') == len(flagged), flagged
