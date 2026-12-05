"""The monthly refresh: every source and every layer, in the order the data depends on.

Run: uv run python refresh.py                 fetch everything, rebuild, report
     uv run python refresh.py --no-fetch      rebuild from the snapshots already on disk
     uv run python refresh.py --only ctgov classify
     uv run python refresh.py --skip funding  (the RePORTER fetch takes about an hour)
     uv run python refresh.py --release       build the live site, not the preview

Two kinds of step, because they fail differently.

**Fetch** steps reach a public API. One that fails keeps last month's snapshot, is named in
`data/raw/_failed.txt` and does not stop the run: a month of data from five sources and a stale
sixth is worth more than no month at all, and the status page dates every source from its own
snapshot, so a stale one shows as stale.

**Build** steps are local and deterministic, so a failure is a bug or a half-written cache. One that
fails stops the run before the site is built, because a page built from a broken cache is worse than
yesterday's page.

The order is not the README's reading order. `ingest.chembl_codes` resolves the code names
`transform.classify` could not type, so classify runs before it and again after, which is what gets
this month's new trials typed in this month's run.

Not here: `ingest.mesh` (the NLM release is yearly and downloaded by hand; its index is carried in
the snapshot), `ingest.news` (its own weekly job, with a review queue in between),
`ingest.test_sources` / `ingest.platform_sources` (the tests-layer documents, whose text the quote
tests read: refetching them would move a quote under the test that cites it), and `ingest.patents`
(evaluated on abstracts, too sparse to use, on no page).

Writes `data/cache/refresh-report.md`: what moved this month, and anything a person has to look at.
"""
import argparse
import json
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
FAILED = RAW / "_failed.txt"
PANEL = ROOT / "site" / "data" / "panel.json"
PREV = ROOT / "data" / "cache" / "panel-prev.json"
REPORT = ROOT / "data" / "cache" / "refresh-report.md"

FETCH, BUILD = "fetch", "build"
STEPS = [
    ("ctgov",          FETCH, ["-m", "ingest.ctgov"]),
    ("classify",       BUILD, ["-m", "transform.classify"]),
    ("chembl_codes",   FETCH, ["-m", "ingest.chembl_codes"]),
    ("classify_again", BUILD, ["-m", "transform.classify"]),
    ("fda",            FETCH, ["-m", "ingest.fda"]),
    ("chembl_targets", FETCH, ["-m", "ingest.chembl_targets"]),
    ("cdx",            FETCH, ["-m", "ingest.cdx"]),
    ("biomarker_ids",  FETCH, ["-m", "ingest.ctgov_biomarkers"]),
    ("sites",          FETCH, ["-m", "ingest.ctgov_sites"]),
    ("literature",     FETCH, ["-m", "ingest.literature"]),
    ("funding",        FETCH, ["-m", "ingest.funding"]),
    ("companies",      FETCH, ["-m", "ingest.companies"]),
    ("approvals",      BUILD, ["-m", "transform.approvals"]),
    ("cdx_layer",      BUILD, ["-m", "transform.cdx"]),
    ("biomarkers",     BUILD, ["-m", "transform.biomarker_trials"]),
    ("tests_layer",    BUILD, ["-m", "transform.tests_layer"]),
    ("demand",         BUILD, ["-m", "transform.demand"]),
    ("platforms",      BUILD, ["-m", "transform.platforms"]),
    ("funding_layer",  BUILD, ["-m", "transform.funding"]),
    ("news_layer",     BUILD, ["-m", "transform.news"]),
    ("panel",          BUILD, ["-m", "transform.panel"]),
    ("site",           BUILD, ["site/build.py"]),
]
NAMES = [s[0] for s in STEPS]


def run_step(name, kind, argv):
    """True when the step succeeded. A fetch that fails is recorded; a build that fails ends the run."""
    t0 = time.time()
    print(f"-- {name}", flush=True)
    r = subprocess.run([sys.executable, *argv], cwd=ROOT)
    if r.returncode == 0:
        print(f"   {name} ok in {time.time() - t0:.0f}s", flush=True)
        return True
    if kind == BUILD:
        sys.exit(f"{name} failed (exit {r.returncode}); stopping before the site is built")
    print(f"   {name} FAILED (exit {r.returncode}); keeping its last snapshot", flush=True)
    return False


def counts(panel):
    """The figures a month-to-month comparison is worth making on."""
    s = panel["summary"]
    return {"Industry trials 2021-25": s["industry_trials"]["recent"],
            "Novel approvals since 2010": s["approvals_since_2010"],
            "CDx listings": s["cdx_listings"],
            "CDx devices": s["cdx_devices"],
            "Tests with a cited source": s["tests"],
            "Named products": s["platform_products"],
            "Drug types with NIH funding shown": s["funding_types"],
            "NIH project-years 2021-25": s["funding_projects"],
            "NIH obligations 2021-25": s["funding_amount"],
            "Milestone headlines published": s["news_items"]}


def statuses(panel):
    return {k: t["funding"]["status"] for k, t in panel["types"].items()}


def report(prev):
    """What moved, and what a person has to look at. Markdown, for the run's issue."""
    panel = json.loads(PANEL.read_text())
    lines = [f"# Monthly refresh {date.today():%Y-%m-%d}", ""]
    now, before = counts(panel), counts(prev) if prev else {}
    lines += ["| Figure | Last run | This run | Change |", "|---|---|---|---|"]
    for k, v in now.items():
        was = before.get(k)
        d = "" if was is None or v is None else f"{v - was:+,}" if v != was else "no change"
        lines.append(f"| {k} | {'' if was is None else f'{was:,}'} | {'' if v is None else f'{v:,}'} | {d} |")
    moved = [(k, before_s, after_s) for k, after_s in statuses(panel).items()
             if prev and (before_s := statuses(prev).get(k)) and before_s != after_s]
    if moved:
        lines += ["", "## NIH funding status changed", ""]
        lines += [f"- **{k}**: {a} -> {b}" for k, a, b in moved]
    if FAILED.exists() and FAILED.read_text().strip():
        lines += ["", "## Sources that kept their last snapshot", "", "```", FAILED.read_text().strip(), "```"]
    low = [(k, t["precision"]["value"]) for k, t in panel["types"].items()
           if t.get("precision") and t["precision"].get("low")]
    if low:
        lines += ["", "## Drug types under the accuracy bar", ""]
        lines += [f"- {k}: {v:.0%}" for k, v in sorted(low, key=lambda r: r[1])]
    lines += ["", "A fresh month draws sample rows that carry no label yet. Run the samplers and score "
              "before reading any precision figure as current: `precision.sample`, `sample_literature`, "
              "`sample_funding`, `sample_biomarkers`, then the matching `score` modules.", ""]
    REPORT.write_text("\n".join(lines))
    print(f"\n{REPORT.relative_to(ROOT)} written")
    return "\n".join(lines)


def main(only, skip, fetch, release=False):
    steps = [s for s in STEPS if (not only or s[0] in only) and s[0] not in skip
             and (fetch or s[1] != FETCH)]
    # Every page is a preview, banner and noindex, until the site is built for release. The flag rides on
    # the same switch that deploys it, so a run that publishes and a run that does not cannot disagree.
    if release:
        steps = [(n, k, argv + ["--release"] if n == "site" else argv) for n, k, argv in steps]
    if not steps:
        sys.exit("nothing to run")
    prev = json.loads(PANEL.read_text()) if PANEL.exists() else None
    if prev:
        PREV.write_text(json.dumps(prev))
    FAILED.parent.mkdir(parents=True, exist_ok=True)
    FAILED.write_text("")
    failed, done = [], set()
    for name, kind, argv in steps:
        # Classifying twice only earns anything when new code names were just resolved.
        if name == "classify_again" and "chembl_codes" not in done:
            print("-- classify_again skipped: no new code names this run", flush=True)
            continue
        if run_step(name, kind, argv):
            done.add(name)
        else:
            failed.append(name)
    if failed:
        FAILED.write_text("\n".join(failed) + "\n")
    if PANEL.exists():
        print(report(prev))
    if failed:
        print(f"\n{len(failed)} source(s) kept their last snapshot: {', '.join(failed)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="*", default=[], choices=NAMES, metavar="STEP")
    ap.add_argument("--skip", nargs="*", default=[], choices=NAMES, metavar="STEP")
    ap.add_argument("--no-fetch", action="store_true", help="rebuild from the snapshots on disk")
    ap.add_argument("--release", action="store_true", help="build the live site, not the preview")
    a = ap.parse_args()
    main(set(a.only), set(a.skip), not a.no_fetch, a.release)
