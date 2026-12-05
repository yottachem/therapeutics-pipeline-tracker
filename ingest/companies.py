"""Company figures for the lead-sponsor groups the site shows: market value for listed companies, SEC Form D
amounts for US private ones. The registry, reference/companies.yaml, says which company each sponsor is and how it
gets its figure; nothing here guesses a match.

Sources:
- Shares outstanding: SEC company facts (dei:EntityCommonStockSharesOutstanding, the cover-page count of every
  10-K, 10-Q and 20-F), summed over classes in the latest filing. Where company facts lag the newest periodic
  filing (they omit counts tagged by share class), the count is read from that filing's XBRL instance. Non-SEC listed companies carry a share count cited
  from their annual report in the registry instead (Josh, 2026-12-04).
- Prices: Yahoo Finance's chart endpoint (unofficial, unkeyed), last daily close in the listing's currency.
  GBp (pence) is converted to GBP. Exchange rates to USD from the same endpoint ("EURUSD=X").
- Form D: data.sec.gov submissions, then each filing's primary_doc.xml. Form D reports the amount sold in one
  offering, so amendments (D/A) replace the offering they amend and distinct offerings are summed.

SEC asks for a contact email in the User-Agent: CONTACT_EMAIL (Actions secret) or the Mac's Keychain item
lifesci-tracker-contact. It is never written to disk.

Writes data/raw/companies/companies-YYYY-MM-DD.json. Run: uv run python -m ingest.companies
"""
import json
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "reference" / "companies.yaml"
OUT = ROOT / "data" / "raw" / "companies"
TICKERS = "https://www.sec.gov/files/company_tickers.json"
FACTS = "https://data.sec.gov/api/xbrl/companyfacts/CIK{:010d}.json"
SUBS = "https://data.sec.gov/submissions/CIK{:010d}.json"
DOC = "https://www.sec.gov/Archives/edgar/data/{}/{}/primary_doc.xml"
CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{}?range=2y&interval=1d&events=split"
YAHOO = {"User-Agent": "Mozilla/5.0 (therapeutics-pipeline-tracker data client)"}
MINOR = {"GBp": ("GBP", 100), "GBX": ("GBP", 100), "ZAc": ("ZAR", 100), "ILA": ("ILS", 100)}


def contact():
    if e := os.environ.get("CONTACT_EMAIL"):
        return e
    try:
        return subprocess.run(["security", "find-generic-password", "-s", "lifesci-tracker-contact", "-w"],
                              capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def registry():
    return yaml.safe_load(REGISTRY.read_text())["companies"]


class Sec:
    """data.sec.gov at most 10 requests a second; this stays near 5."""
    def __init__(self, email):
        self.h = {"User-Agent": f"therapeutics-pipeline-tracker {email}"}

    def get(self, url, as_json=True):
        for attempt in range(4):
            time.sleep(0.2)
            try:
                r = requests.get(url, headers=self.h, timeout=60)
                if r.status_code == 404:
                    return None
                r.raise_for_status()
                return r.json() if as_json else r.text
            except requests.RequestException:
                time.sleep(2 * 2 ** attempt)
        raise RuntimeError(f"SEC {url} failed")


def sec_shares(facts):
    """Latest cover-page share count, all classes of the latest filing summed: {value, end, accn, form, filed}."""
    rows = facts.get("facts", {}).get("dei", {}).get("EntityCommonStockSharesOutstanding", {}).get("units", {}).get("shares", [])
    if not rows:
        return None
    last = max(rows, key=lambda r: (r["filed"], r["end"]))
    same = [r for r in rows if r["accn"] == last["accn"] and r["end"] == last["end"]]
    return {"value": sum(r["val"] for r in same), "classes": len(same), "end": last["end"], "accn": last["accn"],
            "form": last.get("form"), "filed": last["filed"]}


PERIODIC = ("10-K", "10-Q", "20-F", "40-F")
XBRLI = "{http://www.xbrl.org/2003/instance}"
# Cover-page lines that are not more common shares: depositary receipts restate shares already counted (Genmab
# reports its ordinary shares and again the ADSs), pre-funded warrants are not shares, and preference shares are
# priced on their own line where they trade (registry `classes`).
NOT_COMMON = re.compile(r"(Adr|ADS|AmericanDepositar|Depositary|Warrant|Preference|Preferred)", re.I)


def latest_periodic(sec, cik):
    """(accession, form, filing date) of the newest 10-K, 10-Q, 20-F or 40-F, or None."""
    subs = sec.get(SUBS.format(cik))
    r = (subs or {}).get("filings", {}).get("recent", {})
    for accn, form, filed in zip(r.get("accessionNumber", []), r.get("form", []), r.get("filingDate", [])):
        if form in PERIODIC:
            return accn, form, filed
    return None


def filing_shares(sec, cik, accn, form, filed):
    """Cover-page share count read from one filing's XBRL instance, every class summed.

    Company facts leave out facts tagged by share class, so a company with two classes (Regeneron's common and
    Class A) stops appearing there; its filings still carry the count, one fact per class."""
    folder = f"https://www.sec.gov/Archives/edgar/data/{cik}/{accn.replace('-', '')}/"
    idx = sec.get(folder + "index.json")
    names = [i["name"] for i in (idx or {}).get("directory", {}).get("item", [])]
    inst = next((n for n in names if n.endswith("_htm.xml")), None)
    if not inst:
        return None
    x = ET.fromstring(sec.get(folder + inst, as_json=False))
    ctx = {c.get("id"): c for c in x.iter(XBRLI + "context")}
    facts = [e for e in x.iter() if e.tag.endswith("}EntityCommonStockSharesOutstanding") and (e.text or "").strip()]
    if not facts:
        return None
    plain = [e for e in facts if ctx[e.get("contextRef")].find(f".//{XBRLI}segment") is None]
    use = plain[:1] if plain else facts
    classes = []
    for e in use:
        c = ctx[e.get("contextRef")]
        member = c.find(f".//{XBRLI}segment")
        name = "".join(member.itertext()).strip() if member is not None else None
        classes.append({"value": int(float(e.text)), "end": c.findtext(f".//{XBRLI}instant"), "class": name,
                        "counted": not (name and NOT_COMMON.search(name))})
    return {"value": sum(k["value"] for k in classes if k["counted"]), "classes": sum(k["counted"] for k in classes),
            "by_class": classes,
            "end": max(k["end"] for k in classes if k["end"]), "accn": accn, "form": form, "filed": filed,
            "source": folder + inst}


def price(symbol):
    """Last close: {close, date, currency, splits} with minor units converted (GBp -> GBP), or None. Splits of
    the last two years let the layer bring an older share count to the price's basis."""
    for attempt in range(3):
        try:
            r = requests.get(CHART.format(symbol), headers=YAHOO, timeout=30)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            res = r.json()["chart"]["result"][0]
            pts = [(t, c) for t, c in zip(res.get("timestamp") or [], res["indicators"]["quote"][0].get("close") or [])
                   if c is not None]
            if not pts:
                return None
            t, c = pts[-1]
            cur = res["meta"].get("currency") or ""
            if cur in MINOR:
                cur, div = MINOR[cur]
                c = c / div
            splits = [{"date": datetime.fromtimestamp(s["date"], timezone.utc).date().isoformat(),
                       "numerator": s["numerator"], "denominator": s["denominator"]}
                      for s in ((res.get("events") or {}).get("splits") or {}).values()]
            return {"close": round(c, 6), "date": datetime.fromtimestamp(t, timezone.utc).date().isoformat(),
                    "currency": cur, "splits": sorted(splits, key=lambda s: s["date"])}
        except (requests.RequestException, KeyError, IndexError, TypeError, ValueError):
            time.sleep(2 * 2 ** attempt)
    return None


def form_d(sec, cik):
    """Distinct Form D offerings, each at its latest amendment: [{accn, filed, sold, offered, first_sale}]."""
    subs = sec.get(SUBS.format(cik))
    if not subs:
        return []
    r = subs["filings"]["recent"]
    filings = [(a, f, d) for a, f, d in zip(r["accessionNumber"], r["form"], r["filingDate"]) if f in ("D", "D/A")]
    offers, replaced = {}, set()
    for accn, form, filed in sorted(filings, key=lambda x: x[2]):
        xml = sec.get(DOC.format(cik, accn.replace("-", "")), as_json=False)
        if not xml:
            continue
        x = ET.fromstring(xml)
        sold = x.findtext(".//offeringSalesAmounts/totalAmountSold")
        offered = x.findtext(".//offeringSalesAmounts/totalOfferingAmount")
        prev = x.findtext(".//previousAccessionNumber")
        if form == "D/A" and prev:
            replaced.add(prev.strip())
        offers[accn] = {"accn": accn, "form": form, "filed": filed, "amends": (prev or "").strip() or None,
                        "sold": float(sold) if sold and sold.replace(".", "").isdigit() else None,
                        "offered": offered if offered else None,
                        "first_sale": x.findtext(".//dateOfFirstSale/value")}
    return [o for a, o in offers.items() if a not in replaced]


def main():
    reg = registry()
    email = contact()
    if not email:
        sys.exit("SEC needs a contact email: set CONTACT_EMAIL or Keychain item lifesci-tracker-contact")
    sec = Sec(email)
    ciks = {v["ticker"]: v["cik_str"] for v in sec.get(TICKERS).values()}
    out = {"fetched": date.today().isoformat(), "shares": {}, "prices": {}, "fx": {}, "form_d": {}, "errors": []}

    for name, c in reg.items():
        if c["status"] == "listed" and c.get("sec"):
            cik = ciks.get(c["sec"])
            if not cik:
                out["errors"].append(f"{name}: {c['sec']} not in SEC ticker list")
                continue
            facts = sec.get(FACTS.format(cik))
            s = sec_shares(facts or {})
            last = latest_periodic(sec, cik)
            if last and (not s or s["filed"] < last[2]):
                try:
                    s = filing_shares(sec, cik, *last) or s
                except (ET.ParseError, RuntimeError, KeyError) as e:
                    out["errors"].append(f"{name}: filing {last[0]} unreadable ({type(e).__name__})")
            if s:
                out["shares"][c["sec"]] = {**s, "cik": cik, "entity": (facts or {}).get("entityName")}
            else:
                out["errors"].append(f"{name}: no cover-page share count")
    symbols = sorted({s for c in reg.values() if c["status"] == "listed" for s in str(c.get("yahoo", "")).split(";") if s})
    with ThreadPoolExecutor(4) as pool:
        for s, p in zip(symbols, pool.map(price, symbols)):
            if p:
                out["prices"][s] = p
            else:
                out["errors"].append(f"{s}: no price")
    for cur in sorted({p["currency"] for p in out["prices"].values()} - {"USD"}):
        if p := price(f"{cur}USD=X"):
            out["fx"][cur] = p
        else:
            out["errors"].append(f"{cur}: no exchange rate")
    for name, c in reg.items():
        if c["status"] == "private_us" and c.get("cik"):
            out["form_d"][str(c["cik"])] = form_d(sec, int(c["cik"]))

    listed = [c for c in reg.values() if c["status"] == "listed"]
    if listed and len(out["prices"]) < 0.5 * len(symbols):
        sys.exit(f"only {len(out['prices'])} of {len(symbols)} prices: keeping last month's file")
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / f"companies-{date.today().isoformat()}.json"
    f.write_text(json.dumps(out, indent=1))
    print(f"{len(out['shares'])} SEC share counts, {len(out['prices'])}/{len(symbols)} prices, {len(out['fx'])} currencies, "
          f"{len(out['form_d'])} Form D filers; {len(out['errors'])} errors", file=sys.stderr)
    for e in out["errors"]:
        print("  " + e, file=sys.stderr)


if __name__ == "__main__":
    main()
