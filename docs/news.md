# Milestone news layer: build notes (2026-11-30)

Josh, 2026-11-30: "yes, let's get funding and news layers in as well prior to launch." This is the sixth
and last layer before the launch gate.

## What the layer is

Per drug type: recent milestone headlines, each linking to the source that published it. Headline, link,
date and publisher only, never article text.

| Piece | File |
|---|---|
| Feeds | `reference/news_sources.yaml` (FDA press feed, 20 company newsroom or IR feeds) |
| Ingest | `ingest/news.py` -> `data/raw/news/<date>.jsonl`, `data/review/news_items.csv` |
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

## Calls, answered 2026-12-02 (all as proposed)

| # | Call | Answer |
|---|---|---|
| 1 | The deal-size cutoff, open since discovery | **Dropped.** 45 days of these feeds carried no deal headline and no dollar figure, so a cutoff has nothing to cut. Deals publish when the review accepts them, like any other milestone. EDGAR 8-K ingest is not a layer this site will build |
| 2 | Where the review happens | **Answered 2026-11-30: the private review page on Josh's own network**, the one the other two trackers use, with `transform.news_review` as the fallback and the command every decision runs. Wiring notes are in the EA project folder, not here |
| 3 | The 20 milestones that name no drug type, 12 of them FDA press releases | **Tag them by hand from the linked release**, with `news_review tag <id> --types "<type>"`. The tag only puts an item in the queue; the accept is still the source check. An item whose release names no single modality stays untagged and so stays off the site, which is where the 7 non-modality items below ended up |
| 4 | Big-pharma coverage | **Gap accepted.** The FDA press feed still carries their US approvals, and the sponsors with feeds are the ones with the most trials. No newsroom HTML scraping |
| 5 | How much news a page shows | **10 most recent per drug type**, with everything accepted kept in the data |

## Call 3 applied: the 20 untagged milestones, 2026-12-02

13 are now in the queue, and all 13 were accepted by Josh on 2026-12-02, each with the evidence below
in its note. The news layer stands at 45 accepted headlines on 13 drug type pages, up from 32 on 10.
7 name no single modality and stay untagged, which keeps them off the site without a reject.

The `tag` command did not actually do this before today: a milestone with no automatic tag was never in
the queue, so `tag` exited "not in the queue". It now adds one, with `suggested_type` left empty, which is
what tells a hand tag from a headline's own. `list --untagged` leaves out anything already queued, and
`tests/test_news.py` holds both.

How each type was read. The three company IR sites refuse automated fetches (403), so the evidence there
is this repo's own classification of the drug from its trials, which is also what makes the headline land
on a page whose counts include that drug.

| Milestone | Type | Evidence |
|---|---|---|
| Welgemda (ribitol), LGMD 2I/R9 | Small molecules | Repo's drug index. FDA names no modality, only "an oral solution" |
| Wilserdly (giredestrant), early breast cancer | Small molecules | Repo's drug index. FDA: "a class of medicines called oral estrogen receptor antagonists" |
| Infilbray (venglustat), Gaucher type 3 | Small molecules | Repo's drug index. FDA: "works as a glucosylceramide synthase inhibitor" |
| Lembaz (adrabetadex), Niemann-Pick C | Small molecules | Repo's drug index. FDA names no modality |
| Sunharbo (asundexian), stroke prevention | Small molecules | Repo's drug index. FDA: "the first factor XIa (FXIa) inhibitor" |
| Rybrevant Faspro (amivantamab), HNSCC | Bispecific and multispecific antibodies | Repo's drug index. FDA names no modality |
| Voceryq, recurrent respiratory papillomatosis | DNA vaccines | FDA: "a recombinant plasmid DNA-based immunotherapy that delivers two plasmids". Repo types Inovio's INO-3107 (NCT04398433) the same way |
| Hibsago (bepirovirsen), chronic hepatitis B | Antisense oligonucleotides | FDA: "the first FDA-approved antisense oligonucleotide to treat chronic hepatitis B". Repo's drug index agrees |
| Jemperli (dostarlimab), rectal cancer | Monoclonal antibodies | Repo's drug index. FDA calls it only "the immunotherapy" |
| Nexiguran ziclumeran (nex-z), ATTRv-PN | Gene editing | The MAGNITUDE-2 registry record for this drug is titled "A Phase 3 Study of NTLA-2001 in ATTRv-PN" (NCT06672237) and indexed to NTLA-2001, which this repo types as gene editing from the trial's own description |
| Sefaxersen, IgA nephropathy | Antisense oligonucleotides | Repo types "Sefaxersen (RO7434656)" (NCT05797610) as an antisense oligonucleotide |
| Baloncibart, POTS phase 2 | Monoclonal antibodies | The headline's own words: "a First-in-Class NPR1 Blocking Antibody". The drug is in no classified trial in this snapshot |
| Dazodalibep, Sjogren's phase 3 | Hormones, cytokines and other proteins | Repo types this drug's other names, VIB4920 and MEDI4920, that way across 11 trial entries. **Open question:** it is a CD40L-antagonist fusion protein, so "Fusion proteins" may be the better type; that is a taxonomy question, since it moves the drug's trial counts too, not only this headline |

The 7 left untagged, with the reason:

| Milestone | Why no type |
|---|---|
| FDA Launches the Global Reliance Disclosure Program | Agency policy, not a product milestone |
| FDA Launches New Program to Advance Neuroscience Medical Product Development | Agency policy |
| Lilly and Hims & Hers expand access to FDA-approved Lilly medicines | Distribution across several medicines, no one modality |
| Incyte at ASH 2026 | Portfolio roundup across many drugs |
| Biogen at CTAD 2026 | Portfolio roundup |
| Amgen at ACR Convergence 2026 | Portfolio roundup |
| FDA Approves Once-Weekly Generic Hormone Therapy Patch | A generic, and hormones are a catch-all type with no separating phrase |

## The word list is pinned in the repo (2026-12-02, settled 2026-12-03)

The index drops any registry name containing a dictionary word, so "factor x" and "treatment for" never
become drug names. The list used to be the host's `/usr/share/dict/words`, and the loader returned an
empty set when there was none, which switched the filter off without saying so. The first CI build did
exactly that on a bare Ubuntu runner and admitted "factor x" and "in vivo car-t therapy" as drug names,
which two tests caught.

Installing `wamerican` on the runner ended the silence but not the divergence, and on 2026-12-03 the
divergence was measured rather than inferred, by building the index twice on this Mac:

| | Words over 2 characters | Names in the index |
|---|---|---|
| macOS `/usr/share/dict/words` (Webster's Second, 1934) | 234,291 | 29,435 |
| `wamerican` 2020.12.07-2 (SCOWL) | 102,173 | 30,460 |

27,034 names are shared, 2,401 come only from web2 and 3,426 only from `wamerican`, so about 11% of
each index was host-specific. Neither list admits the two junk names the tests pin, and none of the
3,426 appears in any stored headline, which is why the published layer never moved: what reaches a page
is the accepted rows of the tracked `data/review/queue.csv`, not the index.

The measurement also settled which list is better, which the size comparison had hidden. web2 carries
1934 chemistry vocabulary (acetyl, cysteine, maleate, methyl, hydrochloride, salicylate, alfa) and so
discards real drug names such as "acetyl cysteine" and "peginterferon alfa-2b"; it carries almost no
plurals and so keeps formulation noise such as "capecitabine tablets" and "zanaflex capsules" that
`wamerican` removes. `wamerican` keeps junk of its own ("no heparin", "pd1 inhibitor"), but in the less
damaging direction: an extra name can only propose a tag a person still has to accept, while a dropped
name loses a real drug silently.

Josh's call, 2026-12-03: pin it. `reference/wordlist/american-english` is that file, with its license in
`COPYRIGHT` beside it (SCOWL, Moby Words II in the public domain, WordNet/Princeton, all notice
retention) and its provenance in the folder's README. The rebuild changed nothing: `queue.csv`,
`news.csv` and `news_tags.csv` are byte for byte identical, with the index at 30,460 names. The workflow
no longer installs a word list, and `tests/test_refresh.py` holds the stronger rule that replaced the
old one: not that a host file must be installed by CI, but that the build reads no host file at all.

## How the review runs (call 2, settled)

- Every decision is a `transform.news_review` command: nothing else writes `data/review/queue.csv`.
- The queue is reviewed on a private page that lists each open headline with a suggested decision beside it, and
  the accepted ones are applied by that command, tested, and committed. A weekly job refreshes the feeds, queues
  the new headlines and commits them as open.
- An accept is still the source check: nothing publishes without a person opening the link. A suggestion the
  reviewer did not simply agree with, and an accept carrying a note, wait for a session rather than applying.
- The suggestions come from a local model with a rubric built from this layer's rules. First run 2026-11-30: 32
  open rows, 32 accept, 0 reject, 6 flagged for a second look, every flag a drug type that differed from the ingest
  match. No agreement figure yet, because no row has been decided.

## Next

- Josh's remaining calls (1, 3, 4, 5), then the review over the 32 open items.
