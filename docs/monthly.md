# The monthly refresh

Every source refetched, every layer rebuilt, in one command, on the 4th of each month. What a person
still has to do afterwards is listed at the end: the run never publishes a figure or a headline on its own.

## The two commands

```sh
uv run python refresh.py              # fetch everything, rebuild every layer, write the report
uv run python refresh.py --no-fetch   # rebuild from the snapshots already on disk (3 minutes)
uv run python refresh.py --skip funding
uv run python refresh.py --only ctgov classify
```

`refresh.py` holds the pipeline order, which is not the README's reading order: `ingest.chembl_codes`
resolves the company code names `transform.classify` could not type, so classify runs before it and
again after. That second pass is what gets this month's new trials typed in this month's run, and it is
skipped automatically when the code lookup did not run.

A step is one of two kinds, because the two fail differently.

| Kind | What it is | A failure |
|------|-----------|-----------|
| Fetch | Reaches a public API | Keeps last month's snapshot, is named in `data/raw/_failed.txt`, does not stop the run |
| Build | Local and deterministic | Stops the run before the site is built |

A fetch that fails is a bad day at one source, and five fresh sources with a stale sixth is worth more
than no month at all: every page dates each source from its own snapshot, so a stale one reads as stale.
A build that fails is a bug or a half-written cache, and a page built from one of those is worse than
last month's page.

Not in the run: `ingest.mesh` (the NLM release is yearly and fetched by hand), `ingest.news` (its own
weekly job, with the review queue in between), `ingest.test_sources` and `ingest.platform_sources`
(refetching a cited document would move a quote under the test that asserts it), `ingest.patents`
(evaluated, too sparse, on no page). `tests/test_refresh.py` fails if a new module is neither a step nor
excluded with its reason written in `refresh.py`'s docstring.

## Carrying the data between runs

`data/raw` and `data/cache` are gitignored, and the Actions cache evicts anything unused for seven days,
which is shorter than the gap between monthly runs. So the snapshot travels in one rolling GitHub Release,
tag `snapshots`:

```sh
uv run python -m ingest.archive restore   # before a refresh
uv run python -m ingest.archive save      # after one
uv run python -m ingest.archive list      # what the bundle holds
```

`raw-latest.tar.gz` is replaced every run and `raw-YYYY-MM.tar.gz` keeps that month, the newest three.
About 550 MB of files, most of it the ClinicalTrials.gov studies and the eligibility text. It carries the
newest file per source, the tests-layer source documents, and the state no fetch rebuilds:
`chembl_codes.json` (resolved code by code over months), `chembl_targets.json` (approved drugs' ChEMBL mechanisms, looked up once and re-read yearly, `docs/targets.md`), `mesh_index.json` (from the hand-fetched NLM
release), `reporter_progress.json` and `openalex_counts.json` (which make a part-finished ingest
resumable), and last run's `panel.json`, which the report compares against. Public-source data only: no
keys, no contact address, nothing from the review queue's notes.

It also carries three caches that are a fetch's only copy, because the fetch parses into `data/cache`
rather than `data/raw` and a layer reads it there: `cdx.parquet` and `cdx_apps.parquet` for
`transform.cdx`, and `eligibility_text.json` for `transform.biomarker_trials`. Leaving them out is what
broke the first CI deploy, which restored the snapshot, skipped the fetches, and died on a missing
`cdx.parquet`. A test now holds that every cache a fetch writes is either carried or rebuilt by a build
step that runs before its reader.

The accepted headlines are not in the bundle. They live in `data/review/news_items.csv`, tracked in git
beside the queue that points at them, so a fresh clone with no release can still rebuild the news layer.

## The workflow

The runner needs poppler (`pdftotext`): `ingest.cdx` reads the FDA application PDFs with it and the
quote tests re-extract the page each cited test points at. Nothing in the repo said so until 80 quote
tests failed on the second deploy attempt, so a test now holds that every binary the code shells out to
is installed by the workflow. That is the only host dependency left: the word list the drug-name index
is filtered against was installed here too until 2026-12-03, and is now pinned in the repo
(`reference/wordlist/`), because an index built from whatever list a host happens to carry is a
different index on every host. A test holds that the build reads no host file at all.

`.github/workflows/update.yml`, cron `0 13 4 * *` (4th of the month, 08:00 ET, a day after the sibling
tracker): restore the snapshot, refresh, save the snapshot, run the tests, upload the built site as a
Pages artifact, then open an issue holding the report. A push to main runs `--no-fetch` instead, which is
how a code change is checked against real data without an hour of API calls. A push that touches only
markdown skips the run: `paths-ignore` covers `**.md` and `LICENSE`, because no step reads them, and a
rebuild and deploy cost about four minutes. `tests/test_refresh.py` holds that premise, so a document the
build started reading could not quietly stop triggering a build. A scheduled run that fails opens its own
issue.

Two repo variables, both set true at the launch on 2026-12-02:

| Variable | Effect |
|----------|--------|
| `SCHEDULE_ON=true` | The workflow runs at all, on a schedule or a push. Until it is set, a push rebuilds nothing, because there is no snapshot release yet and a `--no-fetch` build would have no data. A manual dispatch always runs, and the full fetch it does is what creates the first snapshot |
| `PAGES_LIVE=true` | The built site deploys to Pages. Stays false until the `--release` build drops the preview banner and the `noindex` |

One secret, `OPENALEX_API_KEY`. Every other source is open. The first `save` creates the public
`snapshots` release on the public repo.

## The report, and what it leaves for a person

Each run writes `data/cache/refresh-report.md` and posts it as the month's issue: every headline figure
this month against last month, any drug type whose NIH funding status moved, any source that kept its
last snapshot, any drug type under the accuracy bar, and the reminder below.

Three things the run deliberately does not do.

- **Precision is not rescored.** A fresh month draws sample rows that carry no label yet, so the
  precision figures on the pages are last month's until the samplers and scorers are run by hand:
  `precision.sample`, `sample_literature`, `sample_funding`, `sample_biomarkers`, then the matching
  `score` modules. Read no precision figure as current before that.
- **No headline publishes.** `ingest.news` is a separate weekly job, and an item reaches a page only after
  a person opened the link and accepted it in the queue.
- **Nothing deploys.** The Pages artifact is built every run and deployed only while `PAGES_LIVE` is true.
