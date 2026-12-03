"""The monthly refresh: the pipeline runs in dependency order, and nothing it needs is left behind.

These are static checks on refresh.py and ingest/archive.py. They run no step and fetch nothing: what
they hold is that the order is right, that every source and layer is either in the pipeline or
excluded on purpose with the reason written down, and that CI can rebuild from what it is given.
"""
import re
from pathlib import Path

import refresh
from ingest import archive

ROOT = Path(__file__).resolve().parents[1]
# Excluded from the monthly run on purpose; refresh.py's docstring says why for each.
EXCLUDED_INGEST = {"mesh", "news", "test_sources", "platform_sources", "patents", "archive"}
# No step of their own: helpers the layers import, not stages.
EXCLUDED_TRANSFORM = {"sponsors", "news_review", "source_pages"}


def test_every_step_points_at_something_that_exists():
    for name, kind, argv in refresh.STEPS:
        assert kind in (refresh.FETCH, refresh.BUILD), (name, kind)
        if argv[0] == "-m":
            mod = ROOT / (argv[1].replace(".", "/") + ".py")
            assert mod.exists(), (name, argv)
        else:
            assert (ROOT / argv[0]).exists(), (name, argv)


def test_classify_runs_before_and_after_the_code_lookup():
    """ingest.chembl_codes reads the names transform.classify could not type, so the order is
    classify, resolve, classify again: that is what gets this month's new trials typed this month."""
    order = [s[0] for s in refresh.STEPS]
    assert order.index("classify") < order.index("chembl_codes") < order.index("classify_again")


def test_the_site_is_built_last_and_the_panel_just_before_it():
    order = [s[0] for s in refresh.STEPS]
    assert order[-2:] == ["panel", "site"], order[-3:]


def test_a_fetch_step_never_follows_the_layer_that_reads_it():
    """Every fetch happens before the first build that is not part of the classify loop."""
    kinds = [(name, kind) for name, kind, _ in refresh.STEPS]
    first_layer = next(i for i, (name, kind) in enumerate(kinds)
                       if kind == refresh.BUILD and name not in ("classify", "classify_again"))
    assert all(k == refresh.BUILD for _, k in kinds[first_layer:]), kinds[first_layer:]


def test_every_source_and_layer_is_in_the_pipeline_or_excluded_on_purpose():
    steps = {argv[1] for _, _, argv in refresh.STEPS if argv[0] == "-m"}
    for folder, excluded in (("ingest", EXCLUDED_INGEST), ("transform", EXCLUDED_TRANSFORM)):
        for f in (ROOT / folder).glob("*.py"):
            if f.stem.startswith("_"):
                continue
            assert f"{folder}.{f.stem}" in steps or f.stem in excluded, f"{folder}.{f.stem}"


def test_the_reason_for_every_exclusion_is_written_down():
    doc = refresh.__doc__
    for name in EXCLUDED_INGEST - {"archive"}:
        assert name in doc, name


def test_the_snapshot_carries_the_test_sources_and_leaves_out_the_yearly_archives():
    """The quote tests read the fetched text of every cited source, so CI needs those documents;
    the MeSH archives are 61 MB of yearly release and travel as the index they build."""
    names = {str(p.relative_to(ROOT)) for p in archive.files()}
    assert any(n.startswith("data/raw/sources/") for n in names)
    assert any(n.startswith("data/raw/platform_sources/") for n in names)
    assert not any(n.startswith("data/raw/mesh/") for n in names)
    assert "data/cache/mesh_index.json" in names


def test_the_snapshot_carries_exactly_the_state_no_fetch_rebuilds():
    """Anything in STATE has to be gitignored, or it would be in the repo and need no carrying."""
    ignored = (ROOT / ".gitignore").read_text()
    for s in archive.STATE:
        assert any(re.match(pat.replace("*", ".*"), s) or s.startswith(pat)
                   for pat in ignored.split() if not pat.startswith("#")), s


def test_the_stored_headlines_are_tracked_in_git_not_carried():
    """A clone with no snapshot still has to be able to rebuild the news layer: the queue is tracked,
    so the headlines it points at are tracked beside it."""
    from ingest.news import ITEMS
    assert ITEMS == ROOT / "data" / "review" / "news_items.csv", ITEMS
    assert ITEMS.exists()
    assert not any(s.endswith("news_items.csv") for s in archive.STATE)


# Written into data/cache by a fetch, but rebuilt by transform.classify, which runs before anything
# reads them: carrying them would only ship a stale copy.
REBUILT_BY_A_BUILD_STEP = {"interventions.parquet": "transform.classify",
                           "trials.parquet": "transform.classify"}


def test_every_cache_a_fetch_writes_is_carried_or_rebuilt():
    """A --no-fetch rebuild has only what the bundle gave it, so a fetch's only copy has to be in it.

    Some fetches parse into data/cache instead of data/raw and a layer reads it there: ingest.cdx writes
    cdx.parquet and cdx_apps.parquet for transform.cdx, ingest.ctgov_biomarkers writes
    eligibility_text.json for transform.biomarker_trials. None of those were in STATE, so the first CI
    deploy restored the snapshot, skipped the fetches and died on a missing cdx.parquet. Anything else in
    that position has to be either carried or rebuilt by a build step that runs before its reader.
    """
    carried = {s.rsplit("/", 1)[-1] for s in archive.STATE}
    mods = {argv[1].split(".", 1)[1] for _, kind, argv in refresh.STEPS
            if kind == refresh.FETCH and argv[0] == "-m" and argv[1].startswith("ingest.")}
    assert mods, "the pipeline has fetch steps"
    for stem in sorted(mods):
        txt = (ROOT / "ingest" / f"{stem}.py").read_text()
        named = {n.rstrip(".") for n in re.findall(r"data/cache/([\w.\-]+)", txt)}
        named |= set(re.findall(r'"data"\s*/\s*"cache"\s*/\s*"([\w.\-]+)"', txt))
        for n in sorted(named):
            assert n in carried or n in REBUILT_BY_A_BUILD_STEP, (f"ingest.{stem}", n)


WORKFLOW = ROOT / ".github" / "workflows" / "update.yml"
# On the runner without being installed: gh is preinstalled, and security is macOS-only and its caller
# catches FileNotFoundError and falls through to the environment variable.
PROVIDED = {"gh", "security"}


def test_every_binary_the_code_shells_out_to_is_installed_by_the_workflow():
    """A system dependency is invisible until CI does not have it.

    The second deploy attempt built every layer and then lost 80 quote tests to a missing pdftotext,
    because nothing in the repo said the runner needs poppler. Any binary the code calls has to be
    installed by the workflow or listed above as already there.
    """
    wf = WORKFLOW.read_text()
    called = set()
    for folder in ("ingest", "transform", "tests", "precision"):
        d = ROOT / folder
        if not d.exists():
            continue
        for f in d.glob("*.py"):
            called |= set(re.findall(r'subprocess\.\w+\(\s*\[\s*"([a-z0-9_-]+)"', f.read_text()))
    assert "pdftotext" in called, "the quote tests and ingest.cdx read PDFs"
    for b in sorted(called - PROVIDED):
        assert b in wf, f"{b} is called but the workflow never installs it"
