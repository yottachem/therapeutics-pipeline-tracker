# NIH funding layer: build notes (2026-11-30, scored 2026-12-01)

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

- **Built and scored, 2026-12-01.** Ingest finished over fiscal years 2010-2026: 201 phrases over 41 drug
  types, 3,417 term-years at one request per second, 62,686 project-year records in
  `data/raw/reporter/2026-11-30.jsonl`.
- 489 project-years labeled by hand (12 per drug type, drawn across fiscal years in proportion to what
  the layer counts). All-types precision **0.88** (95% CI 0.84 to 0.90), nothing unverifiable.
  **30 of 41 drug types pass the 0.9 bar**, 26 of them at 1.00; the other 11 are withheld and their pages
  say why. Published on the site: 29 drug types (imaging tracers are a diagnostic type with no page),
  7,776 project-years and $6.1B in 2021-25 obligations.
- Transform, sampler and scorer written. Organization names are title-cased for reading (`transform.funding.pretty`);
  institute acronyms are left as NIH writes them.
- Panel and pages wired: each drug type page carries an **NIH funding** section, Methods has a
  `#funding` section stating the counting rules and a precision table that appears once the layer is
  scored, and `tests/test_funding.py` (9 tests) holds the withholding rule: a type that is not `shown`
  prints no dollars, no project-year count and no chart, only the sentence saying why.
- The shown path was checked by running the build against a stand-in precision file (aav shown, car_t
  below the bar), then deleting that file; nothing fabricated is left in `precision/`.

## What the sample found

The phrases split cleanly into two kinds, and the bar separates them without any hand-tuning.

- **A phrase that names a therapy counts what it should.** CAR-T, NK cell therapy, TCR-T, TIL therapy,
  oncolytic viruses, radioimmunotherapy, phage therapy, FMT, exosome therapy, every vaccine type, PDCs,
  aptamer therapeutics, mRNA therapeutics, IVIG and the rest scored 1.00 on 12 labeled project-years each.
- **A phrase that doubles as a laboratory technique does not**, and these are the 11 withheld types:
  genome editing (0.25) and pluripotent-stem-cell-derived (0.25) are mostly knockout models and disease
  models; AAV vectors (0.50), antisense oligonucleotides (0.58), antibody fragments (0.50) and
  antibody-oligonucleotide conjugates (0.33) are mostly reagents (an AAV to transduce neurons, a morpholino
  in zebrafish, an anti-GFP nanobody column, a CITE-seq staining conjugate); mesenchymal stem cells (0.58)
  are as often a niche cell type as a cell product. Two more fail on a near-miss string rather than a
  sense: botanical drugs (0.83) catches "botanical-drug interactions" in supplement studies, and degraders
  (0.83) catch molecular glues that stabilize rather than degrade.
- The label rule is the paper layer's: the phrase has to name the modality in its therapeutic sense, and
  underlying science counts, but the same words used for a bench reagent do not.
- `precision/sample_funding.py` now matches a phrase the way RePORTER's own search does, across a
  parenthetical abbreviation or a slash, so the window shows the evidence rather than coming back blank:
  "adeno-associated viral (AAV) vectors", "antibody/oligonucleotide conjugates", "CRISPR/Cas9". Before the
  fix, 15 of 489 rows had no window for a record the layer did count.
- One panel bug fixed on the way: the site summary counted every scored drug type, including imaging
  tracers, which are a diagnostic type with no page. It now counts only published types, and
  `tests/test_funding.py` holds that.

## Calls, answered 2026-12-01

| # | Call | Josh's answer | What was built |
|---|---|---|---|
| 1 | What the headline figure is | **Dollars only** (the alternative) | The section header and both figures are obligations: "$1.4B obligated, 2021-25" and the change in obligations 2021-25 vs 2016-20. The project-year count is off the page. |
| 2 | Institutes and organizations | **Leave as proposed** | Unchanged: top 5 administering institutes and top 5 organizations per drug type, ranked by project-years. |
| 3 | Intramural projects | **Yes, as proposed** | Unchanged: counted, and the page says they are included. |
| 4 | Year range | **Yes, as proposed** | Unchanged: fiscal 2010-2026. |

Call 1 in detail, since it changed the page:

- The **change figure is now the change in dollars**, not in project-years, but its strength still reads
  on the project-year base (`MIN_BASE` 20, `MIN_BASE_LOW` 15). A dollar change resting on three projects
  is as thin as a count change resting on three projects, and without the gate one large award would read
  as a trend. Four shown types print no change for that reason: CAR, other cell types, PDCs, aptamers and
  mRNA therapeutics.
- The two figures move apart more than expected, which is the cost of the call: therapeutic antibodies are
  +15% in project-years and +168% in dollars, protein vaccines +7% and +150%, plasma-derived products
  -24% and +23%. Dollars per project-year rose over the period, so a dollars-only headline reads as more
  growth than the number of funded projects shows.
- **Project-years are still the unit underneath.** The dollars are each project-year's obligation summed,
  the institute and organization table is still ranked by project-years, and Methods says all of this in
  a "What each page shows" bullet.

## Next

- Nothing open on this layer: all 4 calls are answered and built, 408 tests pass.
- Optional, not done: tighten two term lists rather than withhold them. Dropping the hyphen tolerance for
  "botanical drug" and separating degrading from stabilizing molecular glues would likely bring both types
  over the bar, but it changes the paper layer too, since both layers share
  `taxonomy/literature_terms.yaml`. The 9 other withheld types are withheld on sense, not on strings, and
  no term change fixes them.
- All six launch-gate layers are now built and scored.
