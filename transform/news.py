"""Read milestone headlines onto drug types, queue them for review, and publish the accepted ones.

Two ways a headline reaches a drug type, both from evidence already in the repo:

  phrase  the headline names the drug type itself ("CAR-T", "mRNA vaccine"): the same phrases the paper
          and funding layers use (taxonomy/literature_terms.yaml).
  drug    the headline names a drug this repo has already typed: an intervention from a classified trial
          (data/cache/interventions.parquet) or an approved brand or ingredient (approvals.parquet). The
          drug's own classification carries over to the headline.

The drug index is filtered hard, because registry intervention names are messy. A name is used only when
it is at least MIN_NAME characters, has no dictionary word in it (so "treatment for", "factor x" and
"drug a" are dropped), is not built only of modality words (so "immunoglobulin" is left to the phrase
rule, which knows what it means), and its records agree on one drug type at least AGREE of the time.
Names of excluded (non-therapeutic) types are dropped.

Nothing publishes from a tag. A newly tagged headline enters the review queue at data/review/queue.csv as
open, and only transform.news_review accepts, retags or rejects it. The published layer is the accepted
rows, so every news item on the site was read by a person first: that hand review is this layer's
accuracy check, in place of the sampled precision the counted layers carry.

The queue lives at data/review/queue.csv with the column names the other trackers use (qid, status,
title, url, date, source, publisher, kind, suggested_type), so status.local renders it and the node
applies decisions to it the same way, with no special case for this repo.

Writes data/cache/news_tags.csv (what each headline matched), data/review/queue.csv (open rows for new
items) and data/cache/news.csv (the accepted rows the panel publishes).

Run: uv run python -m transform.news
"""
import collections
import csv
import json
import re
import sys
from pathlib import Path

import pandas as pd
import yaml

from ingest.news import ITEMS, COLUMNS, read_csv, write_csv

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "cache"
TAGS = CACHE / "news_tags.csv"
QUEUE = ROOT / "data" / "review" / "queue.csv"
OUT = CACHE / "news.csv"
NAMES = CACHE / "news_names.json"
WORDS = ROOT / "reference" / "wordlist" / "american-english"
TAG_COLUMNS = ["nid", "drug_types", "basis", "matched"]
QUEUE_COLUMNS = ["qid", "status", "date", "source", "publisher", "title", "url", "kind",
                 "suggested_type", "types", "decided", "note"]
OUT_COLUMNS = ["nid", "drug_type", "date", "title", "url", "publisher", "tier", "events"]
MIN_NAME = 7
AGREE = 0.8
EXCLUDED = ("excluded",)


def words():
    """Common English words, used to throw out registry names that are really phrases.

    The list is pinned in the repo (reference/wordlist/, with its license and provenance) because this
    was read from the host and the hosts disagree. Read from `/usr/share/dict/words` it was Webster's
    1934 on the Mac and nothing at all on a bare Ubuntu runner, where the loader returned an empty set
    and switched the filter off without saying so: the first CI build admitted "factor x" and "in vivo
    car-t therapy" as drug names. Installing a package fixed the silence but not the disagreement, since
    the two lists build indexes that differ by about 11% (measured 2026-12-03, see the folder's README).

    An index built from a different list is a different index, so a missing list still stops the build,
    and the build now reads no word list outside the repo at all.
    """
    if not WORDS.exists():
        sys.exit(f"{WORDS} is missing from the repo: restore it (see reference/wordlist/README.md). "
                 "The drug-name index is built against it, so building without it would publish "
                 "a different index.")
    return {w.strip().lower() for w in WORDS.read_text(errors="ignore").splitlines() if len(w.strip()) > 2}


def modality_words():
    """Every word used in a drug-type phrase. A name made only of these is a class, not a drug."""
    t = yaml.safe_load((ROOT / "taxonomy" / "literature_terms.yaml").read_text())["drug_types"]
    return {w for v in (t or {}).values() for p in (v or []) for w in re.split(r"[\s\-]+", p.lower())
            if w.isalpha()}


def name_index(rebuild=False):
    """{drug name: drug type} from the trials and approvals this repo has already classified."""
    if NAMES.exists() and not rebuild:
        return json.loads(NAMES.read_text())
    iv = pd.read_parquet(CACHE / "interventions.parquet").dropna(subset=["drug_type"])
    ap = pd.read_parquet(CACHE / "approvals.parquet").dropna(subset=["drug_type"])
    pairs = ([(n, t) for n, t in zip(iv.name, iv.drug_type)]
             + [(n, t) for n, t in zip(ap.brand, ap.drug_type)]
             + [(n, t) for n, t in zip(ap.ingredient, ap.drug_type)])
    counts, stop, classes = collections.defaultdict(collections.Counter), words(), modality_words()
    for name, dt in pairs:
        n = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 -]", " ", str(name).lower())).strip()
        if len(n) < MIN_NAME or not re.fullmatch(r"[a-z][a-z0-9 -]+", n):
            continue
        parts = re.split(r"[\s-]+", n)
        if any(w in stop for w in parts) or all(w in classes for w in parts):
            continue
        counts[n][dt] += 1
    idx = {}
    for n, c in counts.items():
        dt, top = c.most_common(1)[0]
        if top / sum(c.values()) >= AGREE and dt not in EXCLUDED:
            idx[n] = dt
    NAMES.write_text(json.dumps(idx, sort_keys=True))
    return idx


def phrase_index():
    """{drug type: compiled pattern} over the shared drug-type phrases."""
    t = yaml.safe_load((ROOT / "taxonomy" / "literature_terms.yaml").read_text())["drug_types"]
    out = {}
    for k, v in (t or {}).items():
        if not v:
            continue
        alts = [r"[\s-]+".join(re.escape(w) for w in re.split(r"[\s-]+", p)) for p in v]
        out[k] = re.compile(r"(?<![\w])(?:" + "|".join(alts) + r")(?![\w])", re.I)
    return out


def normalize(title):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 -]", " ", title.lower())).strip()


def tag(title, pats, idx):
    """({drug type: basis}, [matched name, ...]) for one headline."""
    text, found, matched = normalize(title), {}, []
    for k, rx in pats.items():
        if rx.search(title):
            found[k] = "phrase"
    for n, dt in idx.items():
        if n in text and re.search(rf"(?<![a-z0-9]){re.escape(n)}(?![a-z0-9])", text):
            matched.append(n)
            found.setdefault(dt, "drug")
    return found, sorted(set(matched))


def run():
    items = {r["nid"]: r for r in read_csv(ITEMS, COLUMNS)}
    pats, idx = phrase_index(), name_index()
    tags, queue = [], read_csv(QUEUE, QUEUE_COLUMNS)
    known = {r["qid"] for r in queue}
    for nid, r in items.items():
        found, matched = tag(r["title"], pats, idx)
        types = sorted(found)
        tags.append({"nid": nid, "drug_types": " ".join(types),
                     "basis": " ".join(found[t] for t in types), "matched": "; ".join(matched)})
        if types and nid not in known:
            queue.append({"qid": nid, "status": "open", "date": r["date"], "source": r["source"],
                          "publisher": r["publisher"], "title": r["title"], "url": r["url"],
                          "kind": r["events"], "suggested_type": " ".join(types), "types": "",
                          "decided": "", "note": ""})
    write_csv(TAGS, TAG_COLUMNS, tags)
    write_csv(QUEUE, QUEUE_COLUMNS, queue)
    rows = []
    for q in queue:
        if q["status"] != "accepted":
            continue
        r = items.get(q["qid"])
        if not r:
            continue
        for dt in (q["types"] or q["suggested_type"]).split():
            rows.append({"nid": q["qid"], "drug_type": dt, "date": r["date"], "title": r["title"],
                         "url": r["url"], "publisher": r["publisher"], "tier": r["tier"],
                         "events": r["events"]})
    rows.sort(key=lambda r: (r["date"], r["nid"]), reverse=True)
    write_csv(OUT, OUT_COLUMNS, rows)
    tagged = sum(bool(t["drug_types"]) for t in tags)
    opens = sum(q["status"] == "open" for q in queue)
    print(f"{len(items)} milestones, {tagged} read onto a drug type ({len(idx)} drug names in the index); "
          f"queue: {opens} open, {len(rows)} accepted rows published")


if __name__ == "__main__":
    run()
