# Site build: review (2026-11-30)

Preview only: every page carries an "Internal preview, not published" banner and noindex. No remote, no deploy.

## What was built

| Piece | File | Notes |
|---|---|---|
| Panel | `transform/panel.py` -> `site/data/panel.json` | Joins every layer per drug type; counting rules in the docstring |
| Site | `site/build.py`, `site/charts.py`, `site/templates/` | Same stack as lifesci-tools-tracker (Jinja, server-rendered SVG, no framework); charts copied from it plus one change-bar chart |
| Tests | `tests/test_site.py` (11) | Withheld biomarkers and unshown paper counts never reach a page; phase groups add up; base rule on every change; every internal link, anchor and search target resolves; no em dashes; noindex on every page |

Run: `uv run python -m transform.panel && uv run python site/build.py` (add `--release` to drop the banner, only after the launch gate). Full suite: 371 pass.

## Pages (54 files)

| Page | One main view | Then |
|---|---|---|
| Home | Change in industry trial starts by family, 2016-20 to 2021-25 (bars, counts beside each) | Search; families that open to their drug types (trials, change, sparkline, approvals, tests, biomarker-selected share) |
| Drug type (47) | Summary strip (5 figures) | Six collapsible layers: trials by phase + top lead sponsors; novel approvals chart + list; NIH funding by fiscal year, institutes and organizations; milestone news; tests by stage with source, quote and papers; biomarker share, named biomarkers, CDx listings |
| Tests | Tests grouped by method | Drug types each is cited for; links to lifesci-tools-tracker technology pages |
| Companion diagnostics | Listings per year by platform | Platform x period table; biomarker-selected share by drug type; listings per biomarker; all 244 listings |
| Methods | What each figure counts | Accuracy tables for drug types, biomarkers and assays (withheld marked), test search terms |
| Status | Sources and snapshot dates | What is not on the site yet |

"Vaccines, platform not identified" has no page and counts only in the vaccines total. Other cell and Other peptides carry the lower-accuracy note.

## Calls, all answered as proposed (1, 3, 4, 5 on 2026-12-02; 2 and 6 on 2026-11-30)

| # | Call | Applied | Alternative considered |
|---|---|---|---|
| 1 | Home chart | Change in trial starts by family; counts beside each bar | Absolute counts (small molecules, about 9,200, dwarfs gene therapy, about 260) |
| 2 | Sponsors | **Answered 2026-11-30: keep the registered names, add an alias list that captures the true sponsorship.** Rows are the sponsor behind the trials, ranked by group total; a row prints its registered names and their counts wherever the label is not just one of them with the legal-entity words trimmed. `reference/sponsor_groups.yaml` holds 19 groups over 73 registered names, each with its basis (own name, stated in the record, or an outside ownership fact with a source and quote). Grouping and bases explained on Methods, section Sponsor names | Company pages per sponsor, which stays a post-launch item |
| 3 | Phase groups | Phase 1 includes early phase 1 and 1/2; phase 2 includes 2/3; phase 4 and none stated grouped | Count combined phases under the higher phase |
| 4 | Trial year | Registered start date; anticipated starts after the snapshot left out; withdrawn trials kept (as in every other layer) | Drop withdrawn trials everywhere |
| 5 | Search | Families, drug types, tests, biomarkers | Add companies once call 2 is settled |
| 6 | Launch gate scope | **Answered 2026-11-30: the NIH funding layer and the news job both ship before launch.** Gate = 6 layers for all drug types, read as Josh confirmed on 2026-12-02: each layer built, scored, and every page honest about what it withholds. Not read as every drug type carrying a figure in all six layers, which is not reachable: funding withholds on precision by design (29 of 47 types publish) and news is hand-reviewed (10 of 47 types carry a headline). On the confirmed reading the gate is met | Launch with the four built layers; add NIH and news after |

## Next

- Build order to launch (Josh, 2026-11-30): NIH funding layer, then the news job, then a remote monthly workflow and the joshuaritchey.com card. Where it stands, 2026-12-02:
  - Funding: built, ingested and scored (`docs/funding.md`), 29 of 47 drug types publish, 11 withheld with the reason on the page. All 4 calls answered.
  - News: built, wired and reviewed (`docs/news.md`), 32 headlines accepted on 10 drug type pages. All 5 calls answered.
  - Monthly workflow: built 2026-12-02 (`docs/monthly.md`): `refresh.py` runs every source and layer in dependency order, `ingest/archive.py` carries the snapshot in a rolling `snapshots` release, `.github/workflows/update.yml` runs it on the 4th of each month. 417 tests pass. Waiting on Josh: set `SCHEDULE_ON=true` and the `OPENALEX_API_KEY` secret, and the first `save`, which creates the public `snapshots` release.
  - joshuaritchey.com card: written 2026-12-02, first in Market trackers on tools.html, not featured. Held back from the push until this site is actually served: the repo has no Pages site yet, so the card's Site link would 404 the moment a push deploys joshuaritchey.com.
  - All six gate layers are built and scored, and the gate's reading is settled (call 6). Launch started 2026-12-02 on Josh's go: the `--release` build runs clean (54 files, no banner, no `noindex`, all links relative so the Pages subpath works), `refresh.py --release` carries the flag, Pages is enabled on the repo with the Actions build type (https://yottachem.github.io/therapeutics-pipeline-tracker/), and `PAGES_LIVE=true` is set, which arms both the release build and the deploy job.
  - **Live 2026-12-02** at https://yottachem.github.io/therapeutics-pipeline-tracker/, deployed by run 47019644093 from the snapshot. Verified on the live page: no `noindex`, no preview banner, no em dashes, every page 200. No `robots.txt`, which matches the sibling tracker.
  - Four attempts, and the three failures were all cold-start gaps that only a real CI run could show. Each is now held by a test, not just patched: the caches a fetch writes and a layer reads were missing from the snapshot (`cdx.parquet`, `cdx_apps.parquet`, `eligibility_text.json`); the runner had no `pdftotext`, which `ingest.cdx` and 80 quote tests need; and `/usr/share/dict/words` was absent, which made the drug-name index filter return an empty set and silently admit "factor x" and "in vivo car-t therapy" as drug names.
  - `SCHEDULE_ON=true` and `PAGES_LIVE=true`, so the monthly run is armed for the 4th and each run deploys.
  - A push that touches only markdown no longer rebuilds and deploys (2026-12-03): `paths-ignore` covers `**.md` and `LICENSE`, and a test holds the premise it rests on, that no step reads a document. 421 tests pass.
- Sponsor grouping to extend: EMD Serono (Merck KGaA) and Shire (Takeda) are not merged because neither company page could be read on 2026-11-30 (403 and a truncated page). Janssen groups as Janssen, not Johnson & Johnson, for the same reason.
- Call 5 (search) now unblocked: companies can go in the search index if Josh wants them.
