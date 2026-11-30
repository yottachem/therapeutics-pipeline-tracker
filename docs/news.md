# Milestone news layer: build notes (2026-11-30)

Josh, 2026-11-30: "yes, let's get funding and news layers in as well prior to launch." This is the sixth
and last layer before the launch gate.

## What the layer is

Per drug type: recent milestone headlines, each linking to the source that published it. Headline, link,
date and publisher only, never article text.

| Piece | File |
|---|---|
| Feeds | `reference/news_sources.yaml` (FDA press feed, 20 company newsroom or IR feeds) |
| Ingest | `ingest/news.py` -> `data/raw/news/<date>.jsonl`, `data/cache/news_items.csv` |
| Read onto drug types | `transform/news.py` -> `data/cache/news_tags.csv`, `news_queue.csv`, `news.csv` |
| Review | `transform/news_review.py` (list, accept, reject, tag) |
| Page | drug type page, **Milestone news**; the rule is on Methods under `#news` |

Counting and scope rules:

- **Milestones only**, as the discovery notes set out: approvals and regulatory actions, trial readouts,
  clinical holds, deals and acquisitions, new testing-product launches. Quarterly results, investor
  conferences, personnel moves, offerings and awards are dropped at ingest by a noise rule that runs
  before the milestone patterns.
- **Two ways onto a drug type**, both from evidence already in this repo: the headline names the drug
  type (the phrases the paper and funding layers use), or it names a drug this repo has already
  classified from its trials and approvals, and that drug's type carries over. A headline that does
  neither is stored and never published.
- **The drug-name index is filtered hard.** Registry intervention names are messy, so a name is used
  only when it is at least 7 characters, contains no dictionary word ("treatment for", "factor x",
  "drug a" all go), is not built only of modality words ("immunoglobulin" is left to the phrase rule),
  and its records agree on one drug type at least 80% of the time. 29,435 names qualify.
- **Nothing publishes automatically.** Every tagged headline enters a review queue as open; accepting it
  is the source check and the only way it reaches a page. That hand review is this layer's accuracy
  check, in place of the sampled precision the counted layers carry, and the Methods page says so.
- **No aggregators.** Google News and the like are not used at all, so every link goes to the publisher.
- **10 most recent** per drug type on the page; everything accepted stays in the data.

## Where it stands

First run, 2026-11-30, 45 days of feeds:

| Figure | Value |
|---|---|
| Feeds that parse | 21 of 51 probed (FDA press, 20 company or IR feeds) |
| Items fetched | 165 |
| Milestones kept | 52 |
| Read onto a drug type | 32 (37 drug-name matches, 3 phrase matches) |
| Published | 0: the queue is open for Josh's review |

Milestone types in the 52: approval 26, readout 22, regulatory 3, product 2, **deal 0**, hold 0.

Pages, Methods and `tests/test_news.py` (9 tests) are wired, and the whole suite is 407 tests. The
published path was checked by accepting two headlines, rebuilding, confirming they rendered on the right
two pages, then restoring the queue, so nothing is accepted that Josh has not reviewed.

Feeds that do not work are recorded at the bottom of `reference/news_sources.yaml` with the reason, so
the next pass does not retry them blindly. Roche, Novartis, BMS, J&J, Sanofi, Gilead, GSK, Takeda,
Astellas and Novo publish no feed an automated fetch can read; Merck KGaA and Bayer refuse the fetch.
FDA's drugs and biologics feeds parse but carry web-page updates, not news, so they are not used.

## Calls for Josh

| # | Call | Proposed | Alternative |
|---|---|---|---|
| 1 | The deal-size cutoff, open since discovery | **Drop it.** 45 days of these feeds carried no deal headline at all and no dollar figure, so a cutoff has nothing to cut. Deals publish when the review accepts them | Add EDGAR 8-K item 1.01 ingest to get deal terms, which is a layer of its own and more work than the rest of this one |
| 2 | Where the review happens | The repo CLI in a Mac session (`transform.news_review`), since this repo is local only and never committed | status.local `/queue/therapeutics`, like the other two trackers. That needs the node queue wired and `queue-apply.py` taught to skip the commit and push steps for an uncommitted repo |
| 3 | The 20 milestones that name no drug type, 12 of them FDA press releases (an FDA headline names a disease, not a modality) | Let the review tag them by hand from the linked release: `news_review tag <id> --types "<type>"` already does it, and the accept is still the source check | Leave them out entirely, which loses most FDA approval news |
| 4 | Big-pharma coverage | Accept the gap: the FDA press feed still carries their US approvals, and the sponsors with feeds are the ones with the most trials | Scrape their newsroom HTML pages, which breaks whenever a page changes and is the kind of fragile source this site has avoided |
| 5 | How much news a page shows | 10 most recent per drug type, with everything accepted kept in the data | Show all of them behind a collapsed list, like the approvals table |

## Next

- Josh's five calls, then run the review over the 32 open items.
- A weekly job (`ingest.news` then `transform.news`), once call 2 settles where it runs.
