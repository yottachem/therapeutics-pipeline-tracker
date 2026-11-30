# Biomarker and Companion Diagnostic Layer

Date: 2026-11-29 · Terms: `taxonomy/cdx_platforms.yaml`, `taxonomy/biomarkers.yaml` · Code: `ingest/cdx.py`, `transform/cdx.py`, `ingest/ctgov_biomarkers.py`, `transform/biomarker_trials.py`, `precision/sample_biomarkers.py`, `precision/score_biomarkers.py` · Labels: `precision/biomarker_labels.csv` · Output: `data/cache/cdx_layer.csv`, `data/cache/biomarker_trials.csv`, `data/cache/biomarker_selected_share.csv` · Tests: `tests/test_cdx.py`, `tests/test_biomarkers.py`

## What it counts

Two figures, both labeled on the page with what they count:

1. **FDA companion diagnostic listings.** These come from FDA's *List of Cleared or Approved Companion Diagnostic Devices* (content current as of 2026-11-03).
   - **Unit: a listing.** A listing is one row of FDA's list: a device for one drug in one indication. There are 244 listings, covering 79 devices and 127 drug rows. 9 are group claims, which cover a drug class.
   - **Date.** Each listing is dated by the first decision date in its application cell.
   - **Platform.** Each device gets one platform, backed by a quote from FDA's own text: the generic name, the FDA summary, or the database page.
   - **Drug type.** Comes from the approvals layer, by NDA/BLA number.
2. **Biomarker-selected trials.** These are industry-sponsored therapeutic trials on ClinicalTrials.gov whose eligibility criteria require a result for a biomarker on FDA's companion diagnostic list.
   - Each figure is shown as a share of the drug type's trials, 2021-25 next to 2016-20.
   - The page also shows which biomarkers appear, and which assays the criteria name as the way a selection marker is determined.

What these figures are not:

- **They are not testing volume.** The trial figure counts trials that select patients on a biomarker. It does not count tests run.
- **The criteria text decides each count.** CT.gov's own search expands synonyms (ESR1 becomes "estrogen receptor"), so it only supplies candidates.

## Accuracy

### FDA listings

- **Every platform is backed by FDA text.** A test checks that each device's quote appears in the FDA source and matches its platform.
- **One date was corrected.** FDA's list prints P120019/S019 (cobas EGFR v2) as 8/22/0218. FDA's database page gives the decision date as 08/22/2018. The fix is recorded in `cdx_platforms.yaml` with the saved page, and a test checks it.
- **Nine listings had no specimen on FDA's list.** Their specimen was filled from the FDA summary or database page ("formalin-fixed, paraffin-embedded" means tissue; "plasma" means blood). The quote is stored, and a test checks it.

### Trial counts

- **The sample.** Trials were drawn for each biomarker and each assay by a stable random rank, so labels carry over between rounds. 1,371 trials were labeled; 1,273 are drawn by the final rules and scored.
- **The rule.** "Yes" means the criteria require a result for that biomarker to enroll. This covers both inclusion and exclusion, and mandatory testing or tissue for testing. For an assay, "yes" means the criteria name it as how a selection marker is determined.
- **What counts as "no."** Prior therapy alone ("prior anti-HER2 therapy"). A prior-therapy condition for patients who have the marker ("patients with ALK rearrangement must have received a TKI"). Status not required ("regardless of PIK3CA status"). Optional or retrospective testing. Another sense of the term ("WHO-ISH" guidelines, a tumor board called TMB). Infection or CAR-T persistence PCR.
- **The bar is 0.9, as in the rest of the project.**
- **Two fresh holdouts.** The rules were tuned on the first 15 draws per key, so scores on those draws run high. Each fix was therefore scored on 10 new draws per key that the rules had never seen.
- **Recall guard.** A rule was kept only if it dropped at most 1% of trials already labeled "yes". The final rules drop 0 of 858.

| Round | Change | Keys at or above 0.9 | Fresh draws only |
|---|---|---:|---:|
| 1 | Text matching; drug-class phrases skipped | 19 of 38 (15 draws) | |
| 2 | ctDNA, EZH2, Claudin 18.2 terms narrowed; PCR must share a line with a genetic marker | 24 of 38 | |
| 3 | Lines that do not select on the marker skipped | 38 of 38 (on tuning draws) | 310 of 341 (0.91) |
| 4 | Prior therapy for marker-positive patients; optional testing; same rules applied to assays | **33 of 38 (35 draws)** | **316 of 340 (0.93, interval 0.90 to 0.95)** |

**The headline share was scored on its own.** It counts a trial if it selects on any biomarker. 40 trials were drawn from that union, and 39 were labeled "yes" (0.975).

### Withheld (below 0.9 at 35 draws)

These keys still count toward the headline share. They are not shown as their own rows.

| Key | Precision | Main miss |
|---|---:|---|
| Liquid biopsy (assay) | 0.86 | ctDNA drawn for on-treatment monitoring or optional research, not selection |
| KRAS / NRAS | 0.86 | Prior anti-EGFR therapy for RAS wild-type patients |
| BRAF | 0.89 | Prior BRAF/MEK therapy for BRAF-mutant patients |
| FLT3 | 0.89 | Prior FLT3 inhibitor; FLT3 as a drug target ("multikinase inhibitors targeting ... FLT3") |
| Folate receptor alpha | 0.89 | Prior mirvetuximab for FRα-high patients |

## FDA listings: results

2026 runs through the latest listing, 2026-10-20.

### By platform

| Platform | to 2015 | 2016-20 | 2021-25 | 2026 | All |
|---|---:|---:|---:|---:|---:|
| Next-generation sequencing | 0 | 36 | 59 | 22 | 117 |
| PCR (real-time, RT-qPCR, fragment analysis) | 12 | 23 | 12 | 1 | 48 |
| Immunohistochemistry | 11 | 10 | 19 | 6 | 46 |
| In situ hybridization (FISH, CISH) | 10 | 3 | 3 | 2 | 18 |
| Sanger sequencing | 1 | 5 | 2 | 0 | 8 |
| Immunoassay (ELISA, electrochemiluminescence) | 0 | 0 | 3 | 1 | 4 |
| Cell-based, chromogenic activity, MRI | 1 | 0 | 2 | 0 | 3 |
| **All** | **35** | **77** | **100** | **32** | **244** |

### By specimen

| Specimen | to 2015 | 2016-20 | 2021-25 | 2026 | All |
|---|---:|---:|---:|---:|---:|
| Tissue | 32 | 48 | 70 | 17 | 167 |
| Blood | 3 | 22 | 28 | 15 | 68 |
| Tissue and blood | 0 | 7 | 2 | 0 | 9 |

### By drug family

| Family | to 2015 | 2016-20 | 2021-25 | 2026 | All |
|---|---:|---:|---:|---:|---:|
| Small molecules | 13 | 62 | 55 | 19 | 149 |
| Antibodies and proteins | 20 | 13 | 30 | 9 | 72 |
| Conjugates (ADCs) | 2 | 2 | 8 | 3 | 15 |
| Gene therapy | 0 | 0 | 3 | 0 | 3 |
| Cell therapy | 0 | 0 | 2 | 0 | 2 |
| Nucleic acids | 0 | 0 | 1 | 1 | 2 |
| Peptides | 0 | 0 | 1 | 0 | 1 |

### Most-listed biomarkers

| Biomarker | to 2015 | 2016-20 | 2021-25 | 2026 | All |
|---|---:|---:|---:|---:|---:|
| EGFR mutation | 6 | 22 | 8 | 2 | 38 |
| HER2 (ERBB2) | 15 | 5 | 9 | 7 | 36 |
| BRAF | 3 | 6 | 11 | 3 | 23 |
| KRAS / NRAS | 4 | 2 | 13 | 2 | 21 |
| PD-L1 expression | 1 | 7 | 4 | 3 | 15 |
| BRCA1 / BRCA2 | 1 | 9 | 4 | 0 | 14 |
| MSI / mismatch repair | 0 | 0 | 12 | 1 | 13 |
| ALK fusion | 2 | 7 | 3 | 0 | 12 |

## Biomarker-selected trials: results

Counts are industry-sponsored therapeutic trials by start year. There were 14,912 trials in 2016-20 and 15,496 in 2021-25.

**Overall: 7.5% of trials in 2016-20 (1,118) and 9.6% in 2021-25 (1,484).**

### By drug type (types with 100 or more trials in 2016-20)

| Drug type | Trials 2016-20 | Selected | Share | Trials 2021-25 | Selected | Share |
|---|---:|---:|---:|---:|---:|---:|
| ADCs | 191 | 72 | 38% | 440 | 185 | 42% |
| Bispecifics | 200 | 34 | 17% | 554 | 116 | 21% |
| Monoclonal antibodies | 3,171 | 528 | 17% | 3,390 | 671 | 20% |
| Small molecules | 9,935 | 806 | 8% | 9,153 | 949 | 10% |
| CAR-T | 211 | 19 | 9% | 342 | 25 | 7% |
| Hormones and cytokines | 778 | 29 | 4% | 490 | 25 | 5% |
| Other peptides | 370 | 15 | 4% | 380 | 14 | 4% |
| Fusion proteins | 171 | 3 | 2% | 193 | 4 | 2% |
| Vaccines, platform not identified | 279 | 11 | 4% | 337 | 7 | 2% |
| Enzymes and toxins | 213 | 5 | 2% | 171 | 1 | 1% |
| Protein vaccines | 238 | 1 | 0% | 397 | 1 | 0% |
| Incretin peptides | 218 | 1 | 0% | 310 | 0 | 0% |
| Whole-pathogen vaccines | 199 | 0 | 0% | 250 | 0 | 0% |

A trial testing more than one drug type counts once under each type.

### Biomarkers named as selection criteria (shown keys)

The change figure follows the demand-signal display rule. It is full strength on a 2016-20 base of 20 or more, lower strength (marked *) on 15-19, and not shown below 15.

| Biomarker | 2016-20 | 2021-25 | Change |
|---|---:|---:|---:|
| HER2 (ERBB2) | 245 | 344 | +40% |
| PD-L1 expression | 168 | 240 | +43% |
| MSI / mismatch repair | 134 | 206 | +54% |
| EGFR mutation | 163 | 191 | +17% |
| ROS1 fusion | 104 | 155 | +49% |
| ALK fusion | 103 | 109 | +6% |
| NTRK fusion | 24 | 71 | +196% |
| MET alteration | 21 | 54 | +157% |
| PIK3CA / AKT1 / PTEN | 19 | 53 | +179%* |
| BCR-ABL (Philadelphia chromosome) | 53 | 53 | 0% |
| BRCA1 / BRCA2 | 59 | 51 | -14% |
| TP53 / 17p deletion | 33 | 40 | +21% |
| IDH1 / IDH2 | 32 | 38 | +19% |
| Claudin 18.2 | 6 | 33 | |
| RET fusion or mutation | 11 | 30 | |
| FGFR2 / FGFR3 | 26 | 20 | -23% |
| HRD / HRR genes | 18 | 19 | +6%* |

Smaller shown keys (under 20 trials in 2021-25):

- Tumor mutational burden: 15
- ESR1: 11
- KMT2A: 11
- PDGFRA/B: 9
- ctDNA / molecular residual disease: 9
- HLA-A*02: 9
- KIT: 8
- Anti-AAV antibodies: 7
- MAGE-A4: 5
- POMC/PCSK1/LEPR: 5
- EZH2: 2

### Assays named for a selection marker

| Assay | 2016-20 | 2021-25 | Change | lifesci-tools-tracker |
|---|---:|---:|---:|---|
| Immunohistochemistry | 395 | 485 | +23% | none |
| In situ hybridization | 191 | 189 | -1% | none |
| Flow cytometry | 87 | 116 | +33% | flow_cytometry |
| Next-generation sequencing | 62 | 105 | +69% | short_read_ngs |
| PCR | 40 | 42 | +5% | qpcr_dpcr |

On the FDA list, the NGS platform links to short_read_ngs and PCR to qpcr_dpcr. IHC, ISH and Sanger have no tracker technology.

## Calls for Josh

| # | Call | Applied as | Alternative |
|---|---|---|---|
| 1 | Unit for FDA listings | A listing (device x drug x indication): 244 | Devices (79), or first approvals only |
| 2 | 11 applications (14 listings) have a withdrawal date in FDA's database but are still on FDA's list | Kept, as FDA lists them; marked withdrawn | Drop them |
| 3 | A prior-therapy condition for marker-positive patients counts as not selecting | "No" | Count it as "yes": RAS, BRAF, FLT3 and FRα would likely pass, but the figure would then include trials that enroll regardless of status |
| 4 | Five keys below 0.9 (table above) | Withheld as rows; still in the headline share | Another rule round, which needs a third fresh holdout (~350 labels) |
| 5 | Eligibility criteria only | Testing for stratification or after enrollment is not counted | Add outcome measures (sparse: Olink proteomics was in 6 trials' outcome measures, so proteomics is not shown) |
| 6 | ctDNA split | ctDNA / MRD status shown as a biomarker (0.94); liquid biopsy as an assay withheld (0.86) | Merge them into one row |

## Running it

- **Monthly order.**
  1. `ingest.cdx`, then `transform.cdx`
  2. `ingest.ctgov_biomarkers`
  3. `precision.sample_biomarkers` (redraws; clears labels whose counted line changed)
  4. Label the new rows.
  5. `precision.score_biomarkers`
  6. `transform.biomarker_trials` (reads the scores to set `shown`)
- **CT.gov and FDA requests send only a generic User-Agent.**
- **Eligibility text is cached** in `data/cache/eligibility_text.json` (19,882 trials). Delete it to refresh.

## Next

- Josh's calls above.
- Launch gate: layers 1 and 2 now both have precision checks. Next is the page build.
