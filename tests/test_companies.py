"""Company figures: every figure traces to a share count and a price, stale or unsourced inputs show nothing,
and a parent's figure appears only with the ownership cited."""
from datetime import date

from ingest import companies as ingest
from transform import companies as C

TODAY = date(2026, 12, 4)


def px(close, cur="USD", d="2026-12-03", splits=()):
    return {"close": close, "date": d, "currency": cur, "splits": list(splits)}


RAW = {"fetched": "2026-12-04",
       "shares": {"AAA": {"value": 1_000_000, "end": "2026-10-31", "form": "10-Q", "filed": "2026-11-05"},
                  "OLD": {"value": 5_000_000, "end": "2024-02-01", "form": "10-K", "filed": "2024-02-20"},
                  "TWO": {"value": 300, "end": "2025-12-31", "form": "20-F", "filed": "2026-04-01",
                          "by_class": [{"class": "ifrs-full:OrdinarySharesMember", "value": 200, "end": "2025-12-31"},
                                       {"class": "ifrs-full:PreferenceSharesMember", "value": 100, "end": "2025-12-31"}]}},
       "prices": {"AAA": px(10.0), "OLD": px(1.0), "SPL": px(2.0, splits=[{"date": "2026-08-01", "numerator": 1.0, "denominator": 10.0}]),
                  "X.SW": px(100.0, "CHF"), "Y.SW": px(50.0, "CHF"), "STALE": px(3.0, d="2026-09-01"),
                  "A.MC": px(10.0, "EUR"), "B.MC": px(5.0, "EUR")},
       "fx": {"CHF": {"close": 1.25}, "EUR": {"close": 1.1}},
       "form_d": {"123": [{"accn": "a", "filed": "2023-05-01", "sold": 50e6}, {"accn": "b", "filed": "2025-03-01", "sold": 29e6},
                          {"accn": "c", "filed": "2025-09-01", "sold": None}]}}


def test_money():
    assert C.money(1.34e12) == "$1.3T"
    assert C.money(212e9) == "$212B"
    assert C.money(4.5e9) == "$4.5B"
    assert C.money(45e6) == "$45M"


def test_sec_count_times_price():
    v, detail = C.market_value({"yahoo": "AAA", "sec": "AAA"}, RAW, TODAY)
    assert v == 10_000_000 and "10-Q cover page" in detail


def test_cited_classes_in_local_currency_less_treasury():
    c = {"yahoo": "X.SW;Y.SW", "shares": [
        {"listing": "X.SW", "value": 1000, "as_of": "2026-03-11", "basis": "issued", "less_treasury": 100, "source": "s"},
        {"listing": "Y.SW", "value": 2000, "as_of": "2026-03-11", "basis": "outstanding", "source": "s"}]}
    v, detail = C.market_value(c, RAW, TODAY)
    assert v == (900 * 100 + 2000 * 50) * 1.25 and "less treasury" in detail


def test_class_map_prices_each_class_on_its_listing():
    c = {"yahoo": "A.MC;B.MC", "sec": "TWO", "classes": {"OrdinarySharesMember": "A.MC", "PreferenceSharesMember": "B.MC"}}
    v, _ = C.market_value(c, RAW, TODAY)
    assert round(v, 6) == round((200 * 10 + 100 * 5) * 1.1, 6)


def test_split_after_the_count_is_applied_and_said():
    c = {"yahoo": "SPL", "shares": [{"listing": "SPL", "value": 1000, "as_of": "2026-06-30", "basis": "outstanding", "source": "s"}]}
    v, detail = C.market_value(c, RAW, TODAY)
    assert v == 100 * 2.0 and "1-for-10 split on 2026-08-01" in detail


def test_stale_inputs_give_no_figure():
    assert C.market_value({"yahoo": "OLD", "sec": "OLD"}, RAW, TODAY)[0] is None
    c = {"yahoo": "STALE", "shares": [{"listing": "STALE", "value": 1, "as_of": "2026-06-30", "basis": "outstanding", "source": "s"}]}
    assert C.market_value(c, RAW, TODAY)[0] is None
    assert C.market_value({"yahoo": "X.SW;Y.SW", "sec": "AAA"}, RAW, TODAY)[0] is None  # one count, two listings


def test_form_d_is_the_latest_offering_not_a_sum():
    last, n, first = C.form_d({"cik": 123}, RAW)
    assert last["sold"] == 29e6 and n == 2 and first == "2023"


def test_part_of_needs_a_cited_source(monkeypatch):
    reg = {"Parent": {"status": "listed", "yahoo": "AAA", "sec": "AAA"},
           "Cited": {"status": "part_of", "parent": "Parent", "source": "https://x", "quote": "q", "since": "2024"},
           "Uncited": {"status": "part_of", "parent": "Parent"},
           "Priv": {"status": "private_us", "cik": 123},
           "State": {"status": "state"}, "Unknown": {"status": "check"}}
    monkeypatch.setattr(C, "latest", lambda: RAW)
    monkeypatch.setattr(C, "registry", lambda: reg)
    out = C.build(reg)
    assert out["Cited"]["short"] == "Parent, $10M" and "since 2024" in out["Cited"]["title"]
    assert "Uncited" not in out and "Unknown" not in out
    assert out["Priv"]["short"] == "private, $29M (2025)"
    assert out["State"]["short"] == "state-owned"


def test_depositary_receipts_and_warrants_are_not_more_shares():
    for m in ("dei:AdrMember", "tak:ADSMember", "fdmt:PreFundedWarrantsMember", "ifrs-full:PreferenceSharesMember"):
        assert ingest.NOT_COMMON.search(m), m
    for m in ("us-gaap:CommonClassAMember", "nvo:BShareCapitalMember", "ifrs-full:OrdinarySharesMember"):
        assert not ingest.NOT_COMMON.search(m), m
