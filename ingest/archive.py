"""Carry the monthly snapshot between CI runs in one rolling GitHub Release (tag `snapshots`).

`data/raw` and `data/cache` are gitignored, and the Actions cache evicts anything unused for seven
days, which is shorter than the gap between monthly runs. The release holds one bundle:

  raw-latest.tar.gz     the newest file per source plus the state files below; replaced every run
  raw-YYYY-MM.tar.gz    the same bundle kept as that month's history, the newest KEEP_MONTHS of them

The bundle is about 166 MB compressed, most of it the ClinicalTrials.gov studies, so the month
history is pruned rather than kept forever.

Two kinds of file go in. **Snapshots** are what a fetch would download again: the ClinicalTrials.gov
studies, the FDA files, the CDx page and its application records, OpenAlex counts, the RePORTER
records, the news items, and the tests-layer source documents, which are kept because the quote
tests read their text and refetching them would move a quote under a test that cites it.

**State** is what no fetch rebuilds: `chembl_codes.json`, resolved code by code over months with a
90-day retry on misses; `mesh_index.json`, built from the yearly NLM release that is downloaded by
hand; `reporter_progress.json` and `openalex_counts.json`, which make a part-finished ingest resumable;
and the last run's `panel.json`, which `refresh.py` reads to say what changed this month.

Some fetches write their parsed output into `data/cache` rather than `data/raw`, and a layer reads it
there: the CDx listings and application records, and the eligibility text the biomarker layer scans.
Those are a fetch's only copy, so a `--no-fetch` rebuild without them fails outright, which is what the
first CI deploy did. `tests/test_refresh.py` now holds that every cache a fetch writes is either carried
here or rebuilt by a build step that runs before anything reads it.

Public-source data only: no keys, no contact address, nothing from the review queue's notes.

Run: uv run python -m ingest.archive restore    (before a refresh)
     uv run python -m ingest.archive save       (after one)
     uv run python -m ingest.archive list       (what the release holds)
"""
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
TAG = "snapshots"
REPO = os.environ.get("GITHUB_REPOSITORY", "yottachem/therapeutics-pipeline-tracker")

# Not carried: mesh (61 MB of yearly NLM archives, carried as the index they build) and patents
# (evaluated and not used on any page).
SKIP_DIRS = {"mesh", "patents"}
# Folders where each run writes a dated file and only the newest is needed.
DATED_DIRS = {"companies", "ctgov", "fda", "news", "openalex", "reporter"}
# The stored headlines are not here: they moved to data/review/news_items.csv, tracked in git beside
# the queue that points at them, so any clone can rebuild the news layer from the repo alone.
STATE = ["data/cache/chembl_codes.json", "data/cache/chembl_targets.json", "data/cache/mesh_index.json",
         "data/cache/reporter_progress.json", "data/cache/openalex_counts.json",
         # A fetch's only copy: ingest.cdx and ingest.ctgov_biomarkers parse into data/cache, and
         # transform.cdx and transform.biomarker_trials read it from there.
         "data/cache/cdx.parquet", "data/cache/cdx_apps.parquet", "data/cache/eligibility_text.json",
         "site/data/panel.json"]
DATE_RE = re.compile(r"\d{4}-\d{2}(-\d{2})?")
MONTH_ASSET = re.compile(r"^raw-(\d{4}-\d{2})\.tar\.gz$")
KEEP_MONTHS = 3


def gh(*args, check=True):
    return subprocess.run(["gh", *args, "-R", REPO], capture_output=True, text=True, check=check)


def newest_per_source(folder):
    """One file per name pattern: studies-2026-11-28.jsonl and eligibility-2026-11-29.json are two
    sources in one folder, so the date is stripped to group them and the newest name wins."""
    groups = {}
    for f in folder.iterdir():
        if f.is_file():
            groups.setdefault(DATE_RE.sub("", f.name), []).append(f)
    return [max(fs, key=lambda f: f.name) for fs in groups.values()]


def files():
    """Everything the bundle carries, as paths under the repo root."""
    out = []
    for d in sorted(RAW.iterdir()) if RAW.exists() else []:
        if not d.is_dir() or d.name in SKIP_DIRS:
            continue
        out += newest_per_source(d) if d.name in DATED_DIRS else [f for f in sorted(d.rglob("*")) if f.is_file()]
    out += [p for s in STATE if (p := ROOT / s).exists()]
    return out


def ensure_release():
    if gh("release", "view", TAG, check=False).returncode:
        gh("release", "create", TAG, "-t", "Source snapshots", "--latest=false", "-n",
           "Snapshots and state carried between monthly refresh runs. Public-source data only.")


def save():
    fs = files()
    if not fs:
        sys.exit("save: nothing to pack (no data/raw; run a fetch first)")
    ensure_release()
    with tempfile.TemporaryDirectory() as tmp:
        bundle = Path(tmp) / "raw-latest.tar.gz"
        with tarfile.open(bundle, "w:gz") as tar:
            for f in fs:
                tar.add(f, arcname=str(f.relative_to(ROOT)))
        month = Path(tmp) / f"raw-{date.today():%Y-%m}.tar.gz"
        month.write_bytes(bundle.read_bytes())
        gh("release", "upload", TAG, str(bundle), str(month), "--clobber")
    mb = sum(f.stat().st_size for f in fs) / 1e6
    print(f"saved {len(fs)} files ({mb:.0f} MB before compression) to release {TAG}")
    prune()


def months():
    """The month bundles the release holds, newest first."""
    r = gh("release", "view", TAG, "--json", "assets", "-q", ".assets[].name", check=False)
    return sorted((m.group(1) for a in r.stdout.split() if (m := MONTH_ASSET.match(a))), reverse=True)


def prune():
    """Keep the newest KEEP_MONTHS month bundles. One bundle is 166 MB, so the history is capped."""
    for m in months()[KEEP_MONTHS:]:
        gh("release", "delete-asset", TAG, f"raw-{m}.tar.gz", "-y", check=False)
        print(f"pruned raw-{m}.tar.gz")


def restore():
    with tempfile.TemporaryDirectory() as tmp:
        r = gh("release", "download", TAG, "-p", "raw-latest.tar.gz", "-D", tmp, check=False)
        if r.returncode:
            print(f"restore: no {TAG} bundle yet ({r.stderr.strip()[:200]}); a fetch will build one")
            return
        with tarfile.open(Path(tmp) / "raw-latest.tar.gz") as tar:
            # filter="data" refuses absolute paths, .. and device files: the bundle is ours, but a
            # release asset is still something this process downloaded.
            tar.extractall(ROOT, filter="data")
            print(f"restored {len(tar.getnames())} files from release {TAG}")


def main(cmd):
    if cmd == "save":
        save()
    elif cmd == "restore":
        restore()
    elif cmd == "list":
        for f in files():
            print(f"{f.stat().st_size / 1e6:9.1f} MB  {f.relative_to(ROOT)}")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
