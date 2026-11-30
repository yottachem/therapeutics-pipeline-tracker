# Demand Signal

Date: 2026-11-29 · Terms: `taxonomy/literature_terms.yaml` · Code: `ingest/literature.py`, `precision/sample_literature.py`, `precision/score_literature.py`, `transform/demand.py` · Labels: `precision/literature_labels.csv` · Output: `data/cache/demand.csv` · Tests: `tests/test_literature_terms.py`

## What it counts

One number per drug type and test: **papers whose title or abstract names both the drug type and the test**, from OpenAlex, scholarly work types, 2010 on. Shown as 2021-25 papers next to 2016-20.

- **It is a proxy for research activity on that test in that drug type.** It is not testing volume, spend or sales. The page label says so.
- **Pairs come from the tests layer only.** A pair is counted only where a cited source says the drug type needs the test (327 rows, 263 pairs with terms).
- **Catch-all types get no count.** No phrase picks out "other cell therapies". The same applies to small molecules (every drug paper) and hormones/cytokines (no phrase separates them from proteins).

## How precision was checked

- **The sample.** For each test, papers were drawn at random from its pairs, in proportion to each pair's count. 1,415 papers were labeled. 1,055 are still drawn by the final terms; those are the ones scored.
- **The rule (decided 2026-11-29: sense-level).** "Yes" means the paper uses the drug-type term for that modality and the test term for that measurement. It does not require proof that the paper ran the test. Two examples:
  - Mycoplasma contamination counts; Mycoplasma as an organism does not.
  - Anti-drug neutralizing antibodies count; an antibody drug that is itself a neutralizing antibody does not.
- **Unverifiable papers are left out of the rate.** 37% of sampled papers have no abstract in OpenAlex, or the term is not visible in it. Their share is reported per test.
- **The bar is 0.9, as elsewhere in the project.** Per-test samples are small (6 to 36 verifiable papers; every shown test has at least 8), so the intervals are wide. Borderline tests got 40 draws each.

| Round | Change | Tests at or above 0.9 |
|---|---|---:|
| 1 | Original terms | 19 of 47 |
| 2 | Narrowed terms for 25 tests; one pair excluded | 32 of 47 |
| 3 | Proteome-selectivity terms; borderline tests resampled at 40 | 35 of 47 |
| 4 | Sterility, endotoxin, adventitious virus, integration site, proteome selectivity, shedding terms | **39 of 47** |

Round 4 recovered sterility, adventitious virus, proteome-wide selectivity, and shedding and biodistribution. Endotoxin rose to 0.88 and stays withheld. Integration site fell to 0.83 on the wider sample.

### Why tests failed, and the fix

| Failure | Example | Fix |
|---|---|---|
| Generic method word | "ELISA", "next-generation sequencing", "LC-MS", "bioassay" | Test-specific phrases ("pharmacokinetic assay", "sequence verification", "potency assay") |
| Term describes the drug itself | Oncolytic viruses are replication-competent; antibody drugs are neutralizing antibodies | "Neutralizing anti-drug antibodies"; oncolytic virus x replication-competent virus excluded |
| Non-test sense | Reproductive sterility, endotoxin as a disease model, "shedding light", glycosylation of the target antigen | Phrases tied to testing ("sterility testing", "endotoxin levels", "viral shedding", "glycan profile") |

## Display rules (decided 2026-11-29)

| Rule | Applied as |
|---|---|
| Show a pair | Test precision at or above 0.9, and at least 20 papers in 2021-25 |
| Change figure | Full strength on a 2016-20 base of 20 or more; **lower strength on 15-19**, marked as such; none below 15 |
| Page label | "Papers naming both, 2021-25 (OpenAlex titles and abstracts). Research activity, not testing volume or sales." |
| Withheld tests | Shown as "no reliable paper count" |
| Patents | Not shown |

## Results

| | Pairs |
|---|---:|
| **Shown** (precision at or above 0.9, and at least 20 papers in 2021-25) | **75** |
| Too few papers (under 20 in 2021-25) | 142 |
| Test below precision bar | 46 |
| No terms (catch-all type or excluded pair) | 41 |

- At least one pair is shown for 30 of the 41 drug types that have terms.
- Of the 75 shown, 54 carry a full-strength change figure, 5 a lower-strength one, and 16 none.
- Too few papers rose from 101 to 142 because narrower terms count fewer papers. That is the price of precision.

### Largest shown pairs

| Drug type | Test | 2016-20 | 2021-25 | Change |
|---|---|---:|---:|---:|
| MSC | Cell identity and phenotype | 3,521 | 3,428 | -3% |
| mRNA vaccine | Vaccine immune response | 100 | 3,345 | +3,245% |
| CAR-T | Cell identity and phenotype | 876 | 2,594 | +196% |
| Gene editing | Off-target editing | 1,265 | 2,426 | +92% |
| Protein vaccine | Vaccine immune response | 1,704 | 2,267 | +33% |
| Gene editing | On-target editing efficiency | 576 | 1,679 | +191% |
| Whole-pathogen vaccine | Vaccine immune response | 853 | 1,564 | +83% |
| Radioligand | Target imaging to select patients | 497 | 1,399 | +181% |

### Fastest growing (full strength: 2016-20 base of at least 20 papers)

| Drug type | Test | 2016-20 | 2021-25 |
|---|---|---:|---:|
| Viral vector vaccine | Vaccine immune response | 194 | 1,175 |
| AAV | Full-to-empty particle ratio | 39 | 227 |
| CAR-NK / CAR-M | Cell identity and phenotype | 35 | 200 |
| CAR-NK / CAR-M | Transgene or CAR expression | 38 | 190 |
| Degrader | Proteome-wide selectivity | 91 | 354 |
| TCR-T | Cell identity and phenotype | 41 | 145 |
| CAR-T | Vector copy number | 25 | 85 |
| ADC | Unconjugated payload or free drug | 84 | 275 |

### Lower-strength change (2016-20 base of 15-19)

| Drug type | Test | 2016-20 | 2021-25 | Change |
|---|---|---:|---:|---:|
| AAV | Vector genome titer | 17 | 51 | +200% |
| Bispecific | Primary structure and PTMs | 15 | 45 | +200% |
| Antibody fragment | Anti-drug antibodies | 19 | 39 | +105% |
| Enzyme or toxin | Potency | 19 | 25 | +32% |
| Antibody fragment | Aggregates, fragments and charge variants | 17 | 21 | +24% |

### For lifesci-tools-tracker technologies (shown pairs only)

| Technology | Pairs | 2016-20 | 2021-25 |
|---|---:|---:|---:|
| Flow cytometry | 24 | 10,031 | 19,150 |
| Short-read NGS | 3 | 1,924 | 4,218 |
| qPCR and digital PCR | 10 | 1,010 | 2,723 |
| Long-read sequencing | 1 | 1,265 | 2,426 |
| Mass-spec proteomics | 7 | 630 | 1,191 |

NGS still looks small because most of its tests are withheld: sequence identity, integration sites, genomic stability, strain genome. Their demand is not small; those tests are not reliably measurable by abstract co-mention.

### Tests withheld (below 0.9)

| Test | Precision | Verifiable papers | Main failure |
|---|---:|---:|---|
| Donor and plasma-pool viral markers | 0.38 | 8 | Patient viral markers in IVIG case reports |
| Sequence identity | 0.50 | 6 | Edit confirmation in clones, not construct sequencing |
| Strain or phage genome | 0.53 | 15 | Patient microbiome and host-bacteria sequencing |
| PK by ligand-binding assay | 0.62 | 8 | Antibodies used as assay reagents |
| PK by LC-MS | 0.73 | 11 | Non-LC-MS bioanalysis of oligos |
| Karyotype and genomic stability | 0.75 | 16 | Disease CNVs and genome-maintenance biology |
| Integration site | 0.83 | 23 | Provirus and safe-harbor locus mentions |
| Endotoxin | 0.88 | 24 | Endotoxin as a disease readout |

Endotoxin is one or two papers from the bar; the other seven need full text or Europe PMC abstracts, not more term rounds.

## Patents: evaluated, not used

- **The source.** lifesci-tools-tracker's cached PatentsView pre-grant publications (450K applications, 2010-2025). The cache is scoped to tools and biotech classes (C12Q, C12N, C12M, C07K, C07H, G01N, G16B, B01L).
- **The result is too sparse.** Abstracts gave 377 co-mentions across 263 pairs, and 206 pairs had none. Patent abstracts describe the invention, not the QC testing around it.
- **Next.** `ingest/patents.py` stays on file. Claims full text (PatentsView bulk claims) is in the EA backlog as the likely fix.

## Running it

- **Monthly order.**
  1. `ingest.literature`
  2. `precision.sample_literature <changed tests>`
  3. Label the new rows.
  4. `precision.score_literature`
  5. `transform.demand`
- **Counts are cached by query text for 7 days.** A term change re-queries only the pairs it touches.
- **OpenAlex free budget is $1 a day.** A full count run costs about $0.30, and a full sample draw about $0.10.
- **No contact email is sent to OpenAlex,** only the API key.

## Next

- Biomarker/CDx layer: done, see `docs/biomarker-cdx.md`.
- Optional: claims-text patents; Europe PMC abstracts for unverifiable papers, the likely route for the 8 withheld tests.
