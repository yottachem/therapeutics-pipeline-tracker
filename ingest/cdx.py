"""FDA companion diagnostics: the List of Cleared or Approved Companion Diagnostic Devices, plus each listed
device application's FDA database entry (generic name, product code), which is the reference for its platform.

Page: PAGE (saved to data/raw/cdx/fda-cdx-list-<date>.html). Table 1 has one row per device, indication and
drug; table 2 has group claims (a device for a class of drugs, e.g. "BRAF inhibitors"), whose drugs are the
NDA/BLA numbers named in the claim text.

Per row:
- listed: the first date in the application cell, i.e. when that claim was first listed. Later dates in the
  same cell are updates or group-labeling supplements.
- apps: every application number in the cell. base_app (first number, supplement suffix dropped) is the one
  looked up in FDA's device database.
- drug_apps: NDA/BLA numbers named for the drug. A combination row ("Talzenna in combination with Xtandi")
  names the CDx drug first; group rows take the numbers in their claim text.

Application pages are cached in data/raw/cdx/apps/ (they do not change), so a monthly run fetches only new ones.
Writes data/cache/cdx.parquet (one row per listing) and data/cache/cdx_apps.parquet (one row per base_app).
Run: uv run python -m ingest.cdx [--offline]   (--offline parses the newest saved page without downloading)
"""
import html as htmllib
import io
import re
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "cdx"
APPS = RAW / "apps"
SSED = RAW / "ssed"
PAGE = ("https://www.fda.gov/medical-devices/in-vitro-diagnostics/"
        "list-cleared-or-approved-companion-diagnostic-devices-in-vitro-and-imaging-tools")
DB = "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs"
APP_URL = {"P": DB + "/cfpma/pma.cfm?id={}", "K": DB + "/cfpmn/pmn.cfm?ID={}",
           "DEN": DB + "/cfpmn/denovo.cfm?id={}", "H": DB + "/cfhde/hde.cfm?id={}"}
UA = {"User-Agent": "Mozilla/5.0 (research script)"}
APP_RE = re.compile(r"\b(DEN\d{6}|B[KR]\d{6}|[PKH]\d{6})(?:/S(\d{3}))?")
DATE_RE = re.compile(r"\((\d{1,2})/(\d{1,2})/\s*(\d{4})\)")
SUMMARY_PDF = r"B\.pdf$|/reviews/|/(?:DEN|K)\d{6}\.pdf$"  # SSED/SSPB, De Novo decision summary, 510(k) summary
DRUG_RE = re.compile(r"\b(?:NDA|BLA)\s*(\d{6})")


def fetch_page():
    r = requests.get(PAGE, headers=UA, timeout=60)
    r.raise_for_status()
    RAW.mkdir(parents=True, exist_ok=True)
    p = RAW / f"fda-cdx-list-{date.today().isoformat()}.html"
    p.write_text(r.text)
    return p


def page_date(h):
    m = re.search(r'Content current as of:</h2>.*?<time datetime="(\d{4}-\d{2}-\d{2})', h, re.S)
    return m.group(1) if m else None


def first_date(cell):
    m = DATE_RE.search(cell)
    return pd.Timestamp(int(m.group(3)), int(m.group(1)), int(m.group(2))) if m else pd.NaT


def strip_maker(device):
    m = re.match(r"^(.*?)\s*\(([^()]*(?:\([^()]*\)[^()]*)*)\)\s*$", device.strip())
    return (m.group(1), m.group(2)) if m else (device.strip(), "")


def sample_type(indication):
    parts = re.split(r"\s+[-–]\s+", indication.strip())
    return parts[-1] if len(parts) > 1 else ""


def parse(path):
    h = path.read_text()
    t1, t2 = pd.read_html(io.StringIO(h))[:2]
    t1.columns = ["device", "indication", "drug", "biomarker", "biomarker_detail", "application"]
    t2.columns = ["device", "indication", "application", "drug"]
    t1["group_claim"], t2["group_claim"] = False, True
    t2["biomarker"] = t2["biomarker_detail"] = ""
    df = pd.concat([t1, t2], ignore_index=True)
    df = df.fillna("").astype({c: str for c in ["device", "indication", "drug", "biomarker", "biomarker_detail",
                                                 "application"]})
    df["device_name"], df["manufacturer"] = zip(*df.device.map(strip_maker))
    df["sample_type"] = df.indication.map(sample_type)
    df["apps"] = df.application.map(lambda c: ["".join(x for x in m.groups() if x) if not m.group(2)
                                                else f"{m.group(1)}/S{m.group(2)}" for m in APP_RE.finditer(c)])
    df["base_app"] = df.application.map(lambda c: (APP_RE.search(c) or [None, None])[1])
    df["listed"] = df.application.map(first_date)
    df["drug_apps"] = df.drug.map(lambda c: DRUG_RE.findall(c))
    # group-labeling rows in table 1 with no NDA/BLA take the numbers of the matching table-2 claim
    g = df[df.group_claim].groupby("base_app").drug_apps.sum()
    df["drug_apps"] = [d if d else list(dict.fromkeys(g.get(a, []))) for d, a in zip(df.drug_apps, df.base_app)]
    df["page_current_as_of"] = page_date(h)
    df["source_page"] = path.name
    return df.drop(columns=["device"])


def cber(app):
    """CBER clearances (BK/BR) are not in the CDRH database; their reference is set in taxonomy/cdx_platforms.yaml."""
    return app.startswith("B")


def app_text(app):
    p = APPS / f"{app}.html"
    if cber(app):
        return ""
    if not p.exists():
        prefix = "DEN" if app.startswith("DEN") else app[0]
        r = requests.get(APP_URL[prefix].format(app), headers=UA, timeout=60)
        r.raise_for_status()
        APPS.mkdir(parents=True, exist_ok=True)
        p.write_text(r.text)
        time.sleep(0.5)
    t = re.sub(r"<[^>]+>", " ", p.read_text(errors="ignore"))
    return re.sub(r"\s+", " ", htmllib.unescape(t))


FIELDS = ["Generic Name", "Product Code", "Regulation Number", "Applicant", "Decision Date", "Device Name",
          "Trade Name", "Classification Name", "Device Classification Name"]


def summary_text(app):
    """Text of the FDA summary PDF linked from the application page (SSED, SSPB, De Novo decision summary or
    510(k) summary), first 8 pages; "" when the page links none. PDFs are cached in data/raw/cdx/ssed/."""
    txt = SSED / f"{app}.txt"
    if txt.exists():
        return re.sub(r"\s+", " ", txt.read_text(errors="ignore"))
    page = APPS / f"{app}.html"
    if not page.exists():
        return ""
    links = re.findall(r'https?://www\.accessdata\.fda\.gov/cdrh_docs/[^"]+\.pdf', page.read_text(errors="ignore"))
    link = next((u for u in links if re.search(SUMMARY_PDF, u)), None)
    if not link:
        return ""
    r = requests.get(link, headers=UA, timeout=120)
    r.raise_for_status()
    SSED.mkdir(parents=True, exist_ok=True)
    pdf = SSED / f"{app}.pdf"
    pdf.write_bytes(r.content)
    subprocess.run(["pdftotext", "-l", "8", str(pdf), str(txt)], check=True)
    time.sleep(0.5)
    return re.sub(r"\s+", " ", txt.read_text(errors="ignore"))


def summary_url(app):
    page = APPS / f"{app}.html"
    if not page.exists():
        return ""
    links = re.findall(r'https?://www\.accessdata\.fda\.gov/cdrh_docs/[^"]+\.pdf', page.read_text(errors="ignore"))
    return next((u for u in links if re.search(SUMMARY_PDF, u)), "")


def app_fields(app):
    if cber(app):
        return {"base_app": app, "url": "", "generic": "", "product_code": "", "decision_date": "", "withdrawn": "",
                "summary_url": ""}
    t = app_text(app)
    stop = "|".join(re.escape(f) for f in FIELDS + ["PMA Number", "Date Received", "Docket Number",
                                                     "Notice Date", "Advisory Committee", "Clinical Trials",
                                                     "Expedited Review", "Combination Product", "Approval Order",
                                                     "Summary", "Contact", "Correspondent", "510k Number",
                                                     "De Novo Number", "HDE Number", "Supplement"])
    out = {"base_app": app, "url": APP_URL["DEN" if app.startswith("DEN") else app[0]].format(app)}
    for f in FIELDS:
        m = re.search(rf"\b{re.escape(f)}\s+(.*?)\s+(?:{stop})\b", t)
        out[f.lower().replace(" ", "_")] = m.group(1).strip()[:200] if m else ""
    out["generic"] = re.sub(r"\s+510\(k\) Number.*$", "", out["generic_name"] or out["device_classification_name"]
                            or out["classification_name"])
    out["product_code"] = out["product_code"].split(" [")[0].strip()
    m = re.match(r"(\d{2}/\d{2}/\d{4})", out["decision_date"])
    w = re.search(r"Withdrawal Date (\d{2}/\d{2}/\d{4})", t)
    out["decision_date"] = m.group(1) if m else ""
    out["withdrawn"] = w.group(1) if w else ""
    out["summary_url"] = summary_url(app) if summary_text(app) else ""
    return out


def run(offline=False):
    path = sorted(RAW.glob("fda-cdx-list-*.html"))[-1] if offline else fetch_page()
    df = parse(path)
    apps = pd.DataFrame([app_fields(a) for a in sorted(df.base_app.dropna().unique())])
    out = ROOT / "data" / "cache"
    df.to_parquet(out / "cdx.parquet", index=False)
    apps.to_parquet(out / "cdx_apps.parquet", index=False)
    print(f"{len(df)} listings ({int(df.group_claim.sum())} group claims), {df.device_name.nunique()} devices, "
          f"{len(apps)} applications; page current as of {df.page_current_as_of.iloc[0]}")
    return df, apps


if __name__ == "__main__":
    run(offline="--offline" in sys.argv)
