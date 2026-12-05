"""Company figure per lead-sponsor group: a short muted label for the sponsor table and a hover line with sources.

Inputs: reference/companies.yaml (which company, how it gets a figure, cited facts) and the newest
data/raw/companies/companies-*.json (ingest.companies: SEC share counts, prices, exchange rates, Form D filings).

Rules (Josh, 2026-12-04; every figure from a real reference, nothing estimated):
- Listed: market value = sum over share classes of shares x last close, in USD at the same day's rate. Shares come
  from the SEC cover page or a count cited from an annual report. No figure when the price is more than 31 days old
  (a delisted or suspended stock) or the share count is more than 15 months old.
- Part of another company: the parent's figure, labeled with the parent's name; the ownership fact is cited.
- US private with a confirmed CIK: the latest SEC Form D offering's amount sold, with its filing date. Offerings are
  not summed: a company often files a new Form D for a continuing round, so a sum can count one round twice.
- Everything else (non-US private, state-owned, unresolved): a word, or nothing.

Called by transform.panel; not a refresh step of its own.
"""
import json
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "reference" / "companies.yaml"
RAW = ROOT / "data" / "raw" / "companies"
MAX_PRICE_AGE, MAX_SHARES_AGE = 31, 456
EXCHANGES = {"SW": "SIX Swiss", "L": "London", "PA": "Euronext Paris", "BR": "Euronext Brussels", "CO": "Nasdaq Copenhagen",
             "DE": "Xetra", "MC": "Madrid", "T": "Tokyo", "HK": "Hong Kong", "SS": "Shanghai", "SZ": "Shenzhen",
             "KS": "KOSPI", "KQ": "KOSDAQ", "TWO": "Taipei Exchange", "AX": "ASX", "ST": "Nasdaq Stockholm"}


def registry():
    return yaml.safe_load(REGISTRY.read_text())["companies"]


def latest():
    fs = sorted(RAW.glob("companies-*.json"))
    return json.loads(fs[-1].read_text()) if fs else None


def money(v):
    for div, unit in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if v >= div:
            x = v / div
            return f"${x:.1f}{unit}" if x < 10 else f"${x:.0f}{unit}"
    return f"${v:.0f}"


def listing(symbol):
    if "." not in symbol:
        return f"{symbol} (US)"
    t, sfx = symbol.rsplit(".", 1)
    return f"{t} ({EXCHANGES.get(sfx, sfx)})"


def age(d, today):
    return (today - date.fromisoformat(str(d))).days


def market_value(c, raw, today):
    """(usd, detail) or (None, reason)."""
    symbols = [s for s in str(c.get("yahoo", "")).split(";") if s]
    if c.get("shares"):
        classes = [(x["listing"], x["value"] - x.get("less_treasury", 0), x["as_of"],
                    f"{x['basis']} shares" + (" less treasury" if x.get("less_treasury") else "")
                    + (f", {x['note']}" if x.get("note") else "") + f", {x['source']}")
                   for x in c["shares"]]
    elif c.get("sec") and (s := raw["shares"].get(c["sec"])) and c.get("classes"):
        # Several share classes, each priced on its own listing: registry maps the filing's class to the symbol.
        src = f"SEC {s['form']} cover page, filed {s['filed']}"
        by = {k["class"].split(":")[-1]: k for k in s.get("by_class", []) if k["class"]}
        if any(m not in by for m in c["classes"]):
            return None, "a share class is missing from the filing"
        classes = [(sym, by[m]["value"], by[m]["end"], src) for m, sym in c["classes"].items()]
    elif c.get("sec") and (s := raw["shares"].get(c["sec"])):
        if len(symbols) != 1:
            return None, "several listings need a count per class"
        classes = [(symbols[0], s["value"], s["end"], f"SEC {s['form']} cover page, filed {s['filed']}")]
    else:
        return None, "no share count"
    total, parts = 0.0, []
    for sym, n, as_of, src in classes:
        p = raw["prices"].get(sym)
        if not p or age(p["date"], today) > MAX_PRICE_AGE:
            return None, f"no current price for {sym}"
        if age(as_of, today) > MAX_SHARES_AGE:
            return None, f"share count from {as_of}"
        # A split after the count's date (a microcap's 1-for-15 reverse split) puts the count on another basis
        # than the price: bring the count to the price's basis with the split's own ratio, and say so.
        for sp in p.get("splits", []):
            if str(as_of) < sp["date"] <= p["date"]:
                n = round(n * sp["numerator"] / sp["denominator"])
                src += f"; adjusted for a {sp['numerator']:g}-for-{sp['denominator']:g} split on {sp['date']}"
        rate = 1.0 if p["currency"] == "USD" else (raw["fx"].get(p["currency"]) or {}).get("close")
        if not rate:
            return None, f"no {p['currency']} rate"
        total += n * p["close"] * rate
        fx = "" if p["currency"] == "USD" else f", at {rate:.4g} USD per {p['currency']}"
        parts.append(f"{listing(sym)} close {p['close']:,.2f} {p['currency']} on {p['date']} x {n:,} shares "
                     f"(as of {as_of}; {src}){fx}")
    return total, "; ".join(parts)


def form_d(c, raw):
    offers = [o for o in raw["form_d"].get(str(c.get("cik")), []) if o.get("sold")]
    if not offers:
        return None
    last = max(offers, key=lambda o: o["filed"])
    first = min(o["filed"] for o in offers)[:4]
    return last, len(offers), first


def build(labels):
    """{sponsor label: {short, title}} for the labels the site shows."""
    raw = latest()
    if raw is None:
        return {}
    reg, today = registry(), date.fromisoformat(raw["fetched"])
    out = {}
    for label in labels:
        c = reg.get(label)
        if not c:
            continue
        st = c["status"]
        if st == "listed":
            v, detail = market_value(c, raw, today)
            if v:
                name = f"{label}, now {c['renamed']}" if c.get("renamed") else label
                out[label] = {"short": money(v), "title": f"{name}: market value {money(v)}. {detail}"}
        elif st == "part_of":
            parent = c["parent"]
            if not c.get("source") or parent not in reg:
                continue  # ownership not cited yet: show nothing rather than an unsourced claim
            v, detail = market_value(reg[parent], raw, today) if reg[parent]["status"] == "listed" else (None, "")
            since = f" since {c['since']}" if c.get("since") else ""
            owned = f", {c['owned']} owned" if c.get("owned") else ""
            own = f"{label} is part of {parent}{since}{owned} (source: {c['source']})"
            out[label] = {"short": f"{parent}, {money(v)}" if v else f"part of {parent}",
                          "title": f"{own}. {parent} market value {money(v)}. {detail}" if v else own + "."}
        elif st == "private_us":
            fd = form_d(c, raw)
            if fd:
                last, n, first = fd
                out[label] = {"short": f"private, {money(last['sold'])} ({last['filed'][:4]})",
                              "title": f"Private. Latest SEC Form D, filed {last['filed']}: {money(last['sold'])} sold "
                                       f"in the offering. {n} Form D offering{'s' if n > 1 else ''} with an amount, "
                                       f"since {first}. Form D gives amounts, not round names. CIK {c['cik']}."}
            else:
                out[label] = {"short": "private", "title": "Private; no SEC Form D amount found."}
        elif st == "private":
            out[label] = {"short": "private", "title": "Private" + (f": {c['note']}" if c.get("note") else "") + "."}
        elif st == "state":
            out[label] = {"short": "state-owned", "title": "State-owned; no market value."}
    return out
