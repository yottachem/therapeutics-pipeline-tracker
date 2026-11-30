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

## Calls for Josh

| # | Call | Applied | Alternative |
|---|---|---|---|
| 1 | Home chart | Change in trial starts by family; counts beside each bar | Absolute counts (small molecules, about 9,200, dwarfs gene therapy, about 260) |
| 2 | Sponsors | **Answered 2026-11-30: keep the registered names, add an alias list that captures the true sponsorship.** Rows are the sponsor behind the trials, ranked by group total; a row prints its registered names and their counts wherever the label is not just one of them with the legal-entity words trimmed. `reference/sponsor_groups.yaml` holds 19 groups over 73 registered names, each with its basis (own name, stated in the record, or an outside ownership fact with a source and quote). Grouping and bases explained on Methods, section Sponsor names | Company pages per sponsor, which stays a post-launch item |
| 3 | Phase groups | Phase 1 includes early phase 1 and 1/2; phase 2 includes 2/3; phase 4 and none stated grouped | Count combined phases under the higher phase |
| 4 | Trial year | Registered start date; anticipated starts after the snapshot left out; withdrawn trials kept (as in every other layer) | Drop withdrawn trials everywhere |
| 5 | Search | Families, drug types, tests, biomarkers | Add companies once call 2 is settled |
| 6 | Launch gate scope | **Answered 2026-11-30: the NIH funding layer and the news job both ship before launch.** Gate = 6 layers for all drug types | Launch with the four built layers; add NIH and news after |

## Next

- Build order to launch (Josh, 2026-11-30): NIH funding layer (RePORTER, as in lifesci-tools-tracker), then the news job, then a remote monthly workflow and the joshuaritchey.com card.
  - Funding: built and wired (`docs/funding.md`), waiting on the RePORTER ingest, then the precision sample. Every drug type page carries the section and says "Not shown yet" until its sample is scored.
  - News: built and wired (`docs/news.md`), 32 headlines open for review and nothing published. 5 calls for Josh, the deal-size cutoff among them.
  - Remaining before the launch gate: those calls, the funding sample, and the review pass; then the monthly workflow and the site card.
- Sponsor grouping to extend: EMD Serono (Merck KGaA) and Shire (Takeda) are not merged because neither company page could be read on 2026-11-30 (403 and a truncated page). Janssen groups as Janssen, not Johnson & Johnson, for the same reason.
- Call 5 (search) now unblocked: companies can go in the search index if Josh wants them.
