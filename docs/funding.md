# NIH funding layer: build notes (2026-11-30)

Josh, 2026-11-30: "yes, let's get funding and news layers in as well prior to launch." So the launch gate
is now six layers, not four.

## What the layer is

Per drug type and fiscal year: NIH project-years whose **project title or abstract names a phrase for that
drug type**, and the award dollars NIH obligated to them in that year.

| Piece | File |
|---|---|
| Ingest | `ingest/funding.py` -> `data/raw/reporter/<date>.jsonl` (one record per drug type and project-year) |
| Aggregate | `transform/funding.py` -> `data/cache/funding.csv`, `data/cache/funding_meta.csv` |
| Accuracy | `precision/sample_funding.py` -> `precision/funding_labels.csv`; `precision/score_funding.py` -> `precision/funding_summary.csv` |

Terms are the drug-type phrases already curated and precision-checked for the paper demand signal
(`taxonomy/literature_terms.yaml`), so a term change moves both layers at once. Quoted phrases are exact
in this API: "antibody-drug conjugate" and "antibody-drug conjugates" are separate searches, which is why
each type carries singular and plural variants. Records are deduplicated per drug type by project id and
keep every term that matched.

Counting rules, stated the way the other layers state theirs:

- **Project-years, not grants.** A five-year R01 counts once in each fiscal year it was funded. The site
  says "NIH project-years", never "grants".
- **Dollars are that fiscal year's obligation** (RePORTER `AwardAmount`), not the value of the whole
  award, and not spending.
- **All NIH institutes**, including intramural projects (activity codes starting Z).
- **Fiscal year**, so FY2026 ran October 2025 to September 2026 and is complete at this snapshot.
- **Research, not only development.** NIH funds the underlying science, so a basic-science project that
  names the modality counts. The label rule for the sample follows the same sense the paper layer uses.
- **Catch-all types get nothing.** Small molecules, hormones and cytokines, and the "other" types have no
  phrase that separates them, exactly as in the paper layer: status `no_terms`, no row on the page.
- **Withholding.** A drug type is shown only when its sampled precision is at least the project bar
  (0.9); otherwise `low_precision` and the page says so.

## Where it stands

- Ingest running since 2026-11-30 over fiscal years 2010-2026: 201 phrases over 41 drug types, 3,417
  term-years at one request per second, resumable through `data/cache/reporter_progress.json`. At 450 of
  3,417 term-years it had 8,089 project-year records.
- Transform, sampler and scorer written. Organization names are title-cased for reading (`transform.funding.pretty`);
  institute acronyms are left as NIH writes them.
- Panel and pages wired: each drug type page carries an **NIH funding** section, Methods has a
  `#funding` section stating the counting rules and a precision table that appears once the layer is
  scored, and `tests/test_funding.py` (9 tests) holds the withholding rule: a type that is not `shown`
  prints no dollars, no project-year count and no chart, only the sentence saying why.
- The shown path was checked by running the build against a stand-in precision file (aav shown, car_t
  below the bar), then deleting that file; nothing fabricated is left in `precision/`.
- Remaining: finish the ingest, draw and label the sample, score it, rebuild.

## Calls for Josh

| # | Call | Proposed | Alternative |
|---|---|---|---|
| 1 | What the headline figure is | Project-years and award dollars per drug type, 2021-25, with the change against 2016-20 like every other layer | Dollars only, which reads cleaner but hides how many groups are working on a modality |
| 2 | Institutes and organizations | Top 5 administering institutes and top 5 organizations per drug type, by project-years in 2021-25 | Leave them off: they are the part most likely to be read as a ranking of labs |
| 3 | Intramural projects | Counted, and the page says they are included | Extramural only, which is the usual way funding is quoted but drops real NIH work |
| 4 | Year range | Fiscal 2010-2026, matching the trial and approval charts | 2016 onward, which is all the change figure needs and a third less data |

## Next

- Finish the ingest, draw and label the sample (`precision/funding_labels.csv`, 12 project-years per drug
  type), score it, then rebuild: the pages switch themselves from "Not shown yet" to figures as each drug
  type passes the bar.
- Then the news job, which is the last layer before the launch gate.
