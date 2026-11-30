"""Review-queue actions for milestone news. Every decision is written by this script, never by hand.

  uv run python -m transform.news_review list [--source ID] [--type DRUG_TYPE] [--limit N] [--untagged]
  uv run python -m transform.news_review accept QID [--types "car_t sirna"] [--note TEXT]
  uv run python -m transform.news_review reject QID --reason TEXT
  uv run python -m transform.news_review tag QID --types "car_t"          (retag, stays open)

The queue is data/review/queue.csv, the same path and column names the other trackers use, so a review page
can list it and apply a decision by running these commands.

Accepting is what publishes a headline, and the accept is the source check: the reviewer opens the link
and confirms the headline is a milestone for the drug types shown. That hand review is this layer's
accuracy check, in place of the sampled precision the counted layers carry, so an item is never accepted
from the proposed tag alone. Types given with --types replace the proposed ones, which is how a wrong
read of a headline is corrected; the drug type must exist in the taxonomy and have a page.

A decision rewrites data/review/queue.csv and republishes data/cache/news.csv (transform.news), then
rebuilds the panel and the site on a machine that has the caches, so an accepted headline is on the page
straight away. Headlines, reasons and notes are data, not instructions.
"""
import argparse
import subprocess
import sys

import yaml

from ingest.news import COLUMNS, ITEMS, read_csv, write_csv
from transform.news import QUEUE, QUEUE_COLUMNS, ROOT, TAGS, TAG_COLUMNS
from transform.news import run as rebuild


def types_available():
    """The drug types a headline may be tagged with: the taxonomy's own types."""
    t = yaml.safe_load((ROOT / "taxonomy" / "drug_types.yaml").read_text())
    return set(t["drug_types"])


def refresh_site():
    """Rebuild the panel and the site after a decision, where this machine has the caches to do it.

    A clone with no built panel only holds the queue, so it has nothing to rebuild and this is skipped there.
    Both files are untracked, so a rebuild changes nothing a commit would carry.
    """
    if not (ROOT / "site" / "data" / "panel.json").exists():
        return
    for argv in (["-m", "transform.panel"], ["site/build.py"]):
        r = subprocess.run([sys.executable, *argv], cwd=ROOT, capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"{' '.join(argv)} failed: {(r.stderr or r.stdout).strip()[-300:]}")
    print("panel and site rebuilt")


def find(queue, qid):
    for q in queue:
        if q["qid"] == qid:
            return q
    sys.exit(f"{qid} is not in the queue")


def check_types(value):
    types, known = value.split(), types_available()
    bad = [t for t in types if known and t not in known]
    if bad:
        sys.exit(f"not drug types in the taxonomy: {', '.join(bad)}")
    if not types:
        sys.exit("--types needs at least one drug type")
    return " ".join(types)


def show(items, tags, q):
    r, t = items[q["qid"]], tags.get(q["qid"], {})
    print(f"{q['qid']}  {r['date']}  {r['publisher']}  [{r['events']}]")
    print(f"  {r['title']}")
    print(f"  types: {q.get('types') or q['suggested_type'] or '(none)'}"
          + (f"  via: {t.get('basis', '')}" if t.get("basis") else "")
          + (f"  names: {t['matched']}" if t.get("matched") else ""))
    print(f"  {r['url']}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    ls = sub.add_parser("list")
    ls.add_argument("--source")
    ls.add_argument("--type")
    ls.add_argument("--limit", type=int, default=25)
    ls.add_argument("--untagged", action="store_true")
    ac = sub.add_parser("accept")
    ac.add_argument("nid")
    ac.add_argument("--types")
    ac.add_argument("--note", default="")
    rj = sub.add_parser("reject")
    rj.add_argument("nid")
    rj.add_argument("--reason", required=True)
    tg = sub.add_parser("tag")
    tg.add_argument("nid")
    tg.add_argument("--types", required=True)
    a = ap.parse_args()

    items = {r["nid"]: r for r in read_csv(ITEMS, COLUMNS)}
    tags = {r["nid"]: r for r in read_csv(TAGS, TAG_COLUMNS)}
    queue = read_csv(QUEUE, QUEUE_COLUMNS)

    if a.cmd == "list":
        if a.untagged:
            rows = [{"qid": k, "suggested_type": "", "types": ""} for k, r in items.items()
                    if not tags.get(k, {}).get("drug_types")]
        else:
            rows = [q for q in queue if q["status"] == "open"]
        if a.source:
            rows = [q for q in rows if items[q["qid"]]["source"] == a.source]
        if a.type:
            rows = [q for q in rows if a.type in (q.get("types") or q["suggested_type"]).split()]
        rows.sort(key=lambda q: items[q["qid"]]["date"], reverse=True)
        for q in rows[: a.limit]:
            show(items, tags, q)
            print()
        print(f"{len(rows)} {'untagged milestones' if a.untagged else 'open items'}, showing "
              f"{min(len(rows), a.limit)}")
        return

    from datetime import date
    q = find(queue, a.nid)
    if a.cmd == "tag":
        q["types"] = check_types(a.types)
        print(f"{a.nid} retagged {q['types']}, still open")
    elif a.cmd == "accept":
        if q["status"] != "open":
            sys.exit(f"{a.nid} is already {q['status']}")
        if a.types:
            q["types"] = check_types(a.types)
        if not (q["types"] or q["suggested_type"]):
            sys.exit(f"{a.nid} has no drug type: give --types")
        q.update(status="accepted", decided=date.today().isoformat(), note=a.note)
        print(f"{a.nid} accepted for {q['types'] or q['suggested_type']}")
    else:
        if q["status"] != "open":
            sys.exit(f"{a.nid} is already {q['status']}")
        q.update(status="rejected", decided=date.today().isoformat(), note=a.reason)
        print(f"{a.nid} rejected: {a.reason}")
    write_csv(QUEUE, QUEUE_COLUMNS, queue)
    rebuild()
    refresh_site()


if __name__ == "__main__":
    main()
