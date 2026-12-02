"""Milestone news: FDA and sponsor feeds -> data/review/news_items.csv, and new items into the review queue.

Scope is milestones only (reference/news_sources.yaml): approvals and regulatory actions, trial readouts,
clinical holds, deals and acquisitions, and new testing-product launches. Quarterly results, investor
conferences, personnel moves and awards are dropped at ingest.

What is stored: the headline, its link, its date, the publisher and the milestone types the headline
matches. Never article text, and not the feed summary either: this step keeps nothing but what the site
would show, a headline and a link to its source.

This step does not decide anything. Reading a headline onto a drug type is transform.news, and publishing
one is a hand review (transform.news_review), as the discovery notes require.

Writes data/raw/news/<YYYY-MM-DD>.jsonl (every fetched item, milestone or not, so a dropped headline can
be checked later) and data/review/news_items.csv (one row per milestone, deduplicated by link and
headline).

Run: uv run python -m ingest.news [--sources fda_press,lilly] [--days 30], then transform.news
"""
import argparse
import csv
import hashlib
import json
import re
import time
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "reference" / "news_sources.yaml"
RAW = ROOT / "data" / "raw" / "news"
ITEMS = ROOT / "data" / "review" / "news_items.csv"
COLUMNS = ["nid", "date", "source", "tier", "publisher", "title", "url", "events", "found"]
UA = {"User-Agent": "Mozilla/5.0 (compatible; therapeutics-pipeline-tracker)"}
ATOM = "{http://www.w3.org/2005/Atom}"
PAUSE = 1.0
DAYS = 30

# Milestone types. A headline with none of these is not a milestone and is dropped.
MILESTONES = {
    "approval": r"\b(approv\w+|authoriz\w+|licens(?:e|ed|ure)|clear(?:s|ed|ance)|"
                r"(?:BLA|NDA|sBLA|sNDA|MAA|NDA submission) (?:approv\w+|accept\w+)|"
                r"marketing authoriz\w+|conditional approval|emergency use)\b",
    "regulatory": r"\b(Priority Review|Breakthrough Therapy|Fast Track|RMAT|orphan drug designation|"
                  r"accelerated approval pathway|PDUFA|Complete Response Letter|CRL|"
                  r"(?:accepts?|accepted|files?|filed|submits?|submitted) (?:a |an |its )?"
                  r"(?:BLA|NDA|sBLA|sNDA|MAA|IND|application)|advisory committee|AdCom|"
                  r"refuse to file|CHMP (?:opinion|recommend\w+))\b",
    "readout": r"\b(Phase [1-4I]{1,3}(?:/[1-4I]{1,3})?|topline|primary endpoint|interim (?:data|results|analysis)|"
               r"pivotal (?:data|results|trial)|met (?:the |its )?(?:primary|key) endpoint|"
               r"failed to meet|did not meet|statistically significant|first patient dosed|"
               r"(?:positive|negative) (?:data|results)|long-term (?:data|results)|"
               r"(?:presents?|reports?|announces?) (?:new |additional |updated )?(?:data|results))\b",
    "hold": r"\b(clinical hold|partial hold|lift(?:s|ed)? the (?:clinical )?hold|"
            r"(?:pauses?|paused|halts?|halted|suspend(?:s|ed)) (?:the |its |enrollment|dosing|a )"
            r"|discontinues? (?:the |its )?(?:trial|study|program)|study (?:pause|termination))\b",
    "deal": r"\b(acquir\w+|acquisition|to buy|buys|merger|merges with|takeover|"
            r"licens(?:ing|e) (?:agreement|deal)|exclusive licen\w+|option (?:and|to) licen\w+|"
            r"collaboration (?:agreement|and licen\w+)|strategic (?:partnership|collaboration)|"
            r"(?:upfront|milestone) payments?|divest\w+)\b",
    "product": r"\b(launch\w+|introduc\w+|unveil\w+|debuts?|commercial(?:ly)? available|"
               r"(?:new|next-generation) (?:assay|instrument|platform|system|kit|test))\b",
}
RX = {k: re.compile(v, re.I) for k, v in MILESTONES.items()}

# Headlines that are not milestones however they are worded, checked before the milestone patterns.
NOISE = re.compile(r"\b(quarter(?:ly)? (?:results|report)|first quarter|second quarter|third quarter|"
                   r"fourth quarter|full[- ]year results|financial results|earnings|"
                   r"investor (?:conference|day|event)s?|to (?:present|participate) at|webcast|"
                   r"annual meeting of (?:share|stock)holders|inducement grant|"
                   r"appoint\w+|to join|names? .{0,30}(?:chief|officer|president|board)|"
                   r"board of directors|retire\w*|steps? down|dividend|share repurchase|"
                   r"prices? (?:public )?offering|at-the-market|notes? offering|"
                   r"(?:named|recognized) (?:among|as one of)|award for)\b", re.I)


def feeds(only=()):
    s = yaml.safe_load(SOURCES.read_text())["feeds"]
    return [f for f in s if not only or f["id"] in only]


def milestones(title):
    """The milestone types a headline matches, [] when it is not a milestone."""
    if NOISE.search(title):
        return []
    return [k for k in MILESTONES if RX[k].search(title)]


def when(item):
    """The item's date as YYYY-MM-DD, or "" when the feed gives none."""
    raw = (item.findtext("pubDate") or item.findtext("{http://purl.org/dc/elements/1.1/}date")
           or item.findtext(ATOM + "updated") or item.findtext(ATOM + "published") or "").strip()
    for parse in (parsedate_to_datetime, datetime.fromisoformat):
        try:
            return parse(raw).date().isoformat()
        except (TypeError, ValueError):
            pass
    return ""


def link(item):
    href = (item.findtext("link") or "").strip()
    if href:
        return href
    for a in item.findall(ATOM + "link"):
        if a.get("rel", "alternate") == "alternate" and a.get("href"):
            return a.get("href")
    return ""


def fetch(feed, session):
    r = session.get(feed["url"], headers=UA, timeout=30, allow_redirects=True)
    r.raise_for_status()
    root = ET.fromstring(r.content)
    return root.findall(".//item") or root.findall(ATOM + "entry")


def nid_of(url, title):
    return hashlib.sha1(f"{url}\n{title}".encode()).hexdigest()[:12]


def read_csv(path, columns):
    if not path.exists():
        return []
    with path.open() as f:
        return [{c: r.get(c, "") for c in columns} for r in csv.DictReader(f)]


def write_csv(path, columns, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, columns)
        w.writeheader()
        w.writerows(rows)


def run(only=(), days=DAYS):
    today = date.today().isoformat()
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).date().isoformat()
    items = read_csv(ITEMS, COLUMNS)
    seen = {r["nid"] for r in items}
    session, fetched, new = requests.Session(), [], 0
    for feed in feeds(only):
        try:
            entries = fetch(feed, session)
        except Exception as e:
            print(f"  {feed['id']:14} FAILED {type(e).__name__}")
            continue
        kept = 0
        for it in entries:
            title = " ".join((it.findtext("title") or it.findtext(ATOM + "title") or "").split())
            url, day = link(it), when(it)
            if not (title and url) or (day and day < cutoff):
                continue
            ev = milestones(title)
            fetched.append({"source": feed["id"], "date": day, "title": title, "url": url, "events": ev})
            nid = nid_of(url, title)
            if not ev or nid in seen:
                continue
            seen.add(nid)
            items.append({"nid": nid, "date": day, "source": feed["id"], "tier": feed["tier"],
                          "publisher": feed["label"], "title": title, "url": url,
                          "events": " ".join(ev), "found": today})
            kept += 1
        new += kept
        print(f"  {feed['id']:14} {len(entries):4} items, {kept} new milestones")
        time.sleep(PAUSE)
    items.sort(key=lambda r: (r["date"], r["nid"]), reverse=True)
    write_csv(ITEMS, COLUMNS, items)
    RAW.mkdir(parents=True, exist_ok=True)
    with (RAW / f"{today}.jsonl").open("w") as f:
        for r in fetched:
            f.write(json.dumps(r) + "\n")
    print(f"{len(fetched)} items fetched, {new} new milestones, {len(items)} stored. "
          f"Next: uv run python -m transform.news")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sources", default="")
    ap.add_argument("--days", type=int, default=DAYS)
    a = ap.parse_args()
    run({s for s in a.sources.split(",") if s}, a.days)
