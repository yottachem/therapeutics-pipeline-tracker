"""Milestone news: only reviewed headlines publish, and only onto a drug type that was read from evidence.

Needs site/data/panel.json (transform.panel) and site/dist (site/build.py); skipped when either is missing.
"""
import csv
import json
import re
from pathlib import Path

import pytest

from ingest.news import COLUMNS, ITEMS, milestones, read_csv
from transform.news import QUEUE, QUEUE_COLUMNS, TAGS, TAG_COLUMNS, name_index, phrase_index, tag

ROOT = Path(__file__).resolve().parents[1]
PANEL = ROOT / "site" / "data" / "panel.json"
DIST = ROOT / "site" / "dist"
NEWS = ROOT / "data" / "cache" / "news.csv"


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


@pytest.fixture(scope="module")
def queue():
    return read_csv(QUEUE, QUEUE_COLUMNS)


def test_only_accepted_items_publish(p, queue):
    """The published layer is exactly the accepted queue rows, type by type."""
    accepted = {(q["qid"], dt) for q in queue if q["status"] == "accepted"
                for dt in (q["types"] or q["suggested_type"]).split()}
    items = {r["nid"]: r for r in read_csv(ITEMS, COLUMNS)}
    published = set()
    if NEWS.exists():
        with NEWS.open() as f:
            published = {(r["nid"], r["drug_type"]) for r in csv.DictReader(f)}
    assert published <= accepted, published - accepted
    assert all(nid in items for nid, _ in published)


def test_an_open_or_rejected_headline_is_on_no_page(p, pages, queue):
    items = {r["nid"]: r for r in read_csv(ITEMS, COLUMNS)}
    undecided = [items[q["qid"]]["title"] for q in queue if q["status"] != "accepted" and q["qid"] in items]
    html = "\n".join(pages.values())
    for title in undecided:
        head = re.escape(title[:60])
        assert not re.search(head, html), title


def test_every_published_item_names_its_source_and_links_out(p, pages):
    for k, t in p["types"].items():
        for n in t["news"]:
            assert n["url"].startswith("http") and n["publisher"] and n["date"], (k, n)
            assert n["events"], (k, n["title"])
            if t["page"]:
                assert n["url"] in pages[f"{k}.html"], (k, n["url"])


def test_a_type_with_no_news_says_so(p, pages):
    for k, t in p["types"].items():
        if t["page"] and not t["news"]:
            page = pages[f"{k}.html"]
            assert "No milestone news published for this drug type yet" in page, k


def test_the_milestone_filter_drops_routine_announcements():
    for title in ["Lilly Reports Third Quarter 2026 Financial Results",
                  "Vertex to Present at Investor Conference",
                  "Biogen Announces Appointment of Chief Medical Officer",
                  "Amgen Announces Pricing of Senior Notes Offering",
                  "Iovance Biotherapeutics Reports Inducement Grants under NASDAQ Rule"]:
        assert milestones(title) == [], title
    for title, want in [("FDA Approves First Treatment for Limb-Girdle Muscular Dystrophy", "approval"),
                        ("Company Announces Positive Phase 3 Results in Lupus", "readout"),
                        ("FDA places clinical hold on the gene therapy trial", "hold"),
                        ("BigCo to acquire SmallCo for $2 billion", "deal"),
                        ("Orpathys granted Priority Review in the US", "regulatory")]:
        assert want in milestones(title), title


def test_a_headline_is_read_onto_a_type_only_from_evidence():
    pats, idx = phrase_index(), name_index()
    found, matched = tag("Legend Biotech Announces First Patient Dosed in Trial of an In Vivo CAR-T Therapy", pats, idx)
    assert found.get("car_t") == "phrase" and not matched
    found, matched = tag("Libtayo (cemiplimab) Approved in the European Union", pats, idx)
    assert found.get("monoclonal_antibody") == "drug" and "cemiplimab" in matched
    found, _ = tag("FDA Launches New Program to Advance Neuroscience Medical Product Development", pats, idx)
    assert found == {}


def test_the_drug_name_index_holds_no_class_words_or_phrases():
    """Modality words are left to the phrase rule, and dictionary phrases are not drug names."""
    idx = name_index()
    for bad in ("immunoglobulin", "treatment", "treatment f", "drug a", "factor x", "lifileucel"):
        assert bad not in idx, bad
    assert "cemiplimab" in idx and idx["cemiplimab"] == "monoclonal_antibody"
    assert "excluded" not in set(idx.values())


def test_the_tags_file_covers_every_stored_milestone():
    items = {r["nid"] for r in read_csv(ITEMS, COLUMNS)}
    tags = {r["nid"] for r in read_csv(TAGS, TAG_COLUMNS)}
    assert items == tags, items ^ tags


def test_the_methods_page_states_the_news_rule(pages):
    m = pages["methods.html"]
    assert 'id="news">Milestone news' in m
    assert "Reviewed by hand" in m and "No article text" in m


def test_a_hand_tagged_milestone_is_open_with_no_suggestion(queue):
    """Josh's call 3: an untagged milestone reaches the queue only by hand, and still needs an accept.

    A hand tag leaves suggested_type empty, which is what tells the two apart: every other row carries
    the type the headline itself proposed. Neither kind publishes before someone accepts it.
    """
    items = {r["nid"]: r for r in read_csv(ITEMS, COLUMNS)}
    tags = {r["nid"]: r for r in read_csv(TAGS, TAG_COLUMNS)}
    by_hand = [q for q in queue if not q["suggested_type"]]
    assert by_hand, "the 20 FDA and company milestones with no automatic tag were tagged by hand"
    types = set(json.loads(PANEL.read_text())["types"]) if PANEL.exists() else None
    for q in by_hand:
        assert q["qid"] in items, q["qid"]
        assert q["types"], q["qid"]
        assert not tags.get(q["qid"], {}).get("drug_types"), (q["qid"], "has an automatic tag too")
        if types is not None:
            for dt in q["types"].split():
                assert dt in types, (q["qid"], dt)
