# therapeutics-pipeline-tracker

Which tests does each kind of drug need, and how much of the clinical pipeline is that kind of drug? This
project maps the therapeutic pipeline by drug type (48 types in 9 families, from small molecules to CAR-T
and AAV gene therapy) onto the measurements each type requires, and carries six public signals per type,
refreshed monthly:

| Layer | Source | Measures |
|-------|--------|----------|
| Trials | ClinicalTrials.gov | Industry trials started per year by phase, and the sponsors behind them |
| Approvals | Drugs@FDA, Purple Book | Novel FDA approvals since 2010 (841 to date), typed by the same classifier |
| NIH funding | NIH RePORTER | Project-years and award obligations whose title or abstract names the drug type |
| Milestone news | FDA press feed, sponsor newsroom and IR feeds | Approvals, readouts, holds, deals, new testing products |
| Tests | FDA, ICH, WHO, EMA and CFR guidance; consensus statements; peer-reviewed reviews | The tests a drug type needs, each with a quote checked against its source |
| Biomarkers and CDx | FDA companion diagnostics list, trial eligibility criteria | Share of trials that require a biomarker result to enroll, and the devices cleared for it |

The tests layer also names products: 93 instruments, kits and assays over 62 sources, each cited, with
methods drawn only from sources independent of the seller.

**Status: internal preview, not launched.** Every built page carries a preview banner and `noindex`, and
the site is not published yet.

## What the site does not do

- **No estimates.** A figure appears only where a source supports it. Where a drug type has no search
  phrase that separates it from drug research in general, its paper and funding figures are left blank
  rather than approximated.
- **A checked sample behind every count.** Each layer's classification is sampled and labeled by hand;
  the share that was correct, and its 95% interval, is on the Methods page. A figure whose sample fell
  below 90% is withheld, and the page says so where the number would have been.
- **Every quote verified.** A test or product listing quotes its source verbatim, and a test asserts the
  quote appears in the fetched text of the page cited.
- **News is read, not counted.** Nothing publishes automatically: a headline reaches a page only after a
  person opened the link and accepted it.

## Run

```sh
uv sync
uv run python -m ingest.ctgov          # ClinicalTrials.gov studies
uv run python -m ingest.mesh           # MeSH descriptor index for the classifier
uv run python -m ingest.chembl_codes   # company drug codes -> molecules
uv run python -m ingest.fda            # Drugs@FDA and Purple Book
uv run python -m ingest.cdx            # FDA companion diagnostics list
uv run python -m ingest.literature     # OpenAlex paper counts per drug type and test
uv run python -m ingest.funding        # NIH RePORTER project-years (resumable)
uv run python -m ingest.news           # milestone feeds
uv run python -m transform.classify    # interventions -> drug types
uv run python -m transform.approvals
uv run python -m transform.funding
uv run python -m transform.news        # tag headlines, queue them for review
uv run python -m transform.panel       # everything -> site/data/panel.json
uv run python site/build.py            # static site -> site/dist (--release drops the preview banner)
uv run pytest
```

Review the news queue (`data/review/queue.csv`) with
`uv run python -m transform.news_review list`; accepting an item is what publishes it.

Every month, one command does all of the above in dependency order:

```sh
uv run python -m ingest.archive restore   # last run's snapshots, from the snapshots release
uv run python refresh.py                  # fetch every source, rebuild every layer, write the report
uv run python -m ingest.archive save      # carry them to the next run
uv run python refresh.py --no-fetch       # or: rebuild from what is on disk, 3 minutes
```

A fetch that fails keeps its last snapshot and the run continues; a build that fails stops it before the
site is built. The run writes `data/cache/refresh-report.md`: what moved, and what a person still has to
do. `.github/workflows/update.yml` runs it on the 4th of each month. See [docs/monthly.md](docs/monthly.md).

## Layout

| Path | Purpose |
|------|---------|
| `taxonomy/` | Drug-type rules, the test catalog, test-to-drug-type needs, products per test, search phrases |
| `reference/` | Source registry for tests and products, sponsor groups with their ownership sources, news feeds, and the pinned word list the drug-name index is filtered against (`wordlist/`, with its license) |
| `ingest/` | One module per source; raw snapshots land in `data/raw/` |
| `transform/` | Classification and the layers; caches in `data/cache/`, panel in `site/data/panel.json` |
| `precision/` | Labeled accuracy samples and the scoring for every layer |
| `site/` | Jinja templates, server-rendered SVG charts, static build |
| `docs/` | Build notes per layer: what counts, where it stands, and the open questions |
| `tests/` | 421 tests, including the rules that keep an unverified figure off every page |

## License

MIT, with one exception: `reference/wordlist/american-english` is third-party (the Debian `wamerican`
package, from SCOWL) and carries its own permissive notices in `reference/wordlist/COPYRIGHT`, which is
why that file travels with it.

Public data; see each layer's notes in `docs/` for what the sources do and do not support.
