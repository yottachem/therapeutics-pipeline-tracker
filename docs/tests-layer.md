# Tests Layer

Date: 2026-11-29 · Files: `taxonomy/tests.yaml` (catalog), `taxonomy/test_needs.yaml` (needs), `reference/test_sources.yaml` (sources) · Code: `ingest/test_sources.py`, `transform/tests_layer.py` · Tests: `tests/test_test_needs.py` · Output: `data/cache/test_matrix.csv`

## What it counts

One row per drug type, test and source: **a test that a published source names for that drug type.** Each row carries:

- the stage (release, characterization, nonclinical, clinical, patient selection, follow-up)
- the source and its PDF page
- a short verbatim quote

| | Count |
|---|---:|
| Drug types covered | 48 of 49 (vaccine_other excluded on purpose: platform unknown, family total only) |
| Tests in catalog | 47, in 11 method groups |
| Need entries | 88 (327 type-test-source rows once groups expand) |
| Sources | 41: 34 regulator guidance, 3 consensus statements, 4 peer-reviewed reviews |

## How it is verified

- **Every quote is checked automatically.** `tests/test_test_needs.py` confirms each quote appears verbatim on the stated page of the downloaded source; all 88 pass.
- **Nothing is unused or unresolved.** Every source is cited, every catalog test is used, and every type, test and source ID resolves.
- **Coverage is explicit.** A type with no entry shows "no type-specific source found", never a guess.
- **Source order.** FDA, ICH, WHO, EMA or CFR text comes first. A review is used only where no guidance exists: degraders, peptide-drug conjugates, conjugate DAR methods, neoantigen selection.
- **Drafts are marked.** Four sources are draft guidance and will be labeled draft on the page: FDA NGS for genome editing (2026), FDA radiopharmaceutical dosage (2025), FDA peptide clinical pharmacology (2023), EMA phage quality (2023).
- **Papers link their DOI.** The ISCT MSC criteria are paywalled; the quote was checked against an accessible copy and the citation links the DOI.

## Coverage by family

| Family | Types | Distinct tests | Sources | Depth |
|---|---:|---:|---:|---|
| Gene therapies | 6 | 18 | 8 | Deep: FDA CMC, RCR, LTFU, shedding, editing, potency |
| Conjugates and radiopharmaceuticals | 4 | 17 | 12 | ADC/AOC inherit protein tests; radioligands add dosimetry and PSMA PET selection |
| Cell therapies | 10 | 14 | 8 | CAR/TCR deep; TIL, NK, DC, other T cell use the general somatic cell guidance only |
| Antibodies and proteins | 7 | 12 | 6 | ICH Q6B, Q5A, FDA ADA, ICH M10 |
| Vaccines | 6 | 12 | 9 | mRNA, DNA, viral vector deep; protein and whole-pathogen use CFR 610 and WHO clinical only |
| Other biologics | 5 | 9 | 6 | 2-3 tests each |
| Nucleic acid drugs | 5 | 6 | 2 | Thin: no FDA/ICH CMC guidance for oligos (ICH Q6A excludes them); clinical pharmacology only |
| Small molecules | 2 | 4 | 5 | ICH Q3A, Q6A, Q3D, M10; degraders add proteome-wide selectivity |
| Peptides | 2 | 2 | 2 | Thin: draft FDA clinical pharmacology only (ICH Q6B excludes synthetic peptides) |
| Diagnostic imaging agents | 1 | 2 | 1 | PET CGMP |

## Demand for lifesci-tools-tracker technologies

A test links to a tracker technology only where that technology is the usual method. Ligand-binding assays (ADA, PK) run on ELISA or MSD, not affinity-proteomics platforms, so they are not linked.

| Technology | Drug types needing it | Through |
|---|---:|---|
| qPCR and digital PCR | 27 | Vector titer, VCN, RCV, residual DNA, mycoplasma NAT, shedding, persistence, donor viral NAT |
| Short-read NGS | 26 | Sequence identity, off-target and on-target editing, integration sites, adventitious virus, strain genomes, neoantigen selection |
| Flow cytometry | 18 | Cell identity, CAR expression, viability, persistence, vaccine T-cell response |
| Long-read sequencing | 15 | Full vector and strain sequencing, integration sites, off-target editing |
| Mass-spec proteomics | 10 | Peptide mapping, host-cell protein, DAR, degrader selectivity |

Affinity proteomics, protein sequencing, single-cell and spatial: no test-layer link from regulatory sources.

## Decided 2026-11-29

Josh accepted all seven calls as applied.


| # | Call | Applied as | Why it matters |
|---|---|---|---|
| 1 | What the page shows | A test list per type, **no test counts or rankings** | Counts reflect how much guidance exists, not testing burden. Oligos show 2 tests because no CMC guidance exists, not because they need few. |
| 2 | One guidance applied to a whole group | 2008 FDA somatic cell CMC to all 10 cell types; ICH Q6B to all 7 protein types plus ADC and AOC; 21 CFR 610 (sterility, potency) to vaccines, plasma products and allergens | Each source's scope covers the group. Per-type rows would repeat the same quote. |
| 3 | Thin types | Show what the sources support (oligos, peptides, botanicals, phage, EVs, microbiome at 2-3 tests) | Filling them needs USP/Ph. Eur. monographs (paywalled) or more reviews. |
| 4 | Pluripotent-derived cells | ISSCR research standards (undifferentiated cells, genomic stability) | ISSCR is a society standard for research; there is no FDA iPSC-specific guidance. |
| 5 | Radioligand patient selection | Pluvicto label (PSMA PET) | One product's label stands for the type; Lutathera (SSTR imaging) could be added. |
| 6 | Oligo immunogenicity | Mapped to the ADA test | The FDA guidance asks for an immunogenicity risk assessment, not ADA assays in every program. |
| 7 | Sources considered and dropped | SITC TIL consensus (clinical management), NK manufacturing review, Pirnay phage review | None states a test requirement the kept sources do not. |

## Next

- Paper and patent demand signal per test (OpenAlex, PatentsView).
- Then the biomarker/CDx layer.
