# Taxonomy Review: Draft 2

Date: 2026-11-28 · For: Josh · Taxonomy: `taxonomy/drug_types.yaml` · Classifier: `transform/classify.py` · Tests: `tests/test_taxonomy.py` (35 pass)

## Changes since draft 1 (your round 1 answers)

| Your answer | What changed |
|---|---|
| Default chart to industry only; keep small molecules tracked | Every count is now kept two ways: industry sponsors (the default view) and all sponsors (still tracked and reachable on the site). Nothing is dropped |
| Tracers are diagnostics, not therapeutics, for now | New **Diagnostic imaging agents** group (Imaging radiotracers). It is tracked in the data, but kept out of the 9 therapeutic families and off the home chart. Contrast agents stay excluded |
| Try to identify code names; flag the rest | New ChEMBL pass: an industry code (e.g. CP-690,550) is matched exactly to a ChEMBL synonym. The resulting drug name (tofacitinib) is then run through the normal rules. Codes with no match, or more than one match, stay flagged in `data/cache/flagged_codes.csv` for later checking |
| Boundary calls fine if categories are unique | Each drug gets exactly one drug type per trial. If a trial lists the same drug twice, the entries are merged first. A drug's own name now decides before its "other names", because registrants sometimes list combination partners there (adagrasib was listed with "Pembrolizumab"). Tests enforce all of this |

## Coverage

| Measure | Industry sponsors | All sponsors |
|---|---:|---:|
| Trials with a candidate intervention | 65,902 | 168,765 |
| Trials classified | 51,722 | 142,887 |
| **Coverage** | **78%** | **85%** |

**ChEMBL code lookup:** 10,324 distinct codes checked. 1,493 resolved, 8,820 not found, 11 ambiguous. A short-code guard (at least 2 letters and 3 digits) stops false matches like "p53" mapping to an imaging agent. Not-found codes are re-checked every 90 days, since ChEMBL adds codes with each release.

**Flagged for later verification:** 7,857 codes across 13,404 trial mentions. The largest are SHR-A1811, QL1706, LY900014, HRS9531, SHR-A2102 and BL-M07D1, mostly Chinese sponsors plus Lilly, Novo and Bayer early-stage codes. A further 4,556 code-named interventions were classified from their description text only; they are classified but carry the flag `code_via_description` for the precision sample.

## Trials per family

A trial counts once in each family it tests, so the rows add up to more than the trial total.

| Family | Industry (default) | All sponsors |
|---|---:|---:|
| Small molecules | 34,245 | 102,214 |
| Peptides | 2,629 | 6,651 |
| Antibodies and proteins | 13,889 | 32,534 |
| Conjugates and radiopharmaceuticals | 897 | 2,122 |
| Nucleic acid drugs | 630 | 934 |
| Gene therapies | 518 | 837 |
| Cell therapies | 1,459 | 4,976 |
| Vaccines | 2,671 | 5,434 |
| Other biologics | 375 | 2,462 |
| Diagnostic imaging agents (not on home chart) | 406 | 1,735 |

## Trials per drug type

| Family | Drug type | Industry | All sponsors | Started 2020+ (industry) | By name | By MeSH | By ChEMBL | By description |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Small molecules | Small molecules | 34,213 | 102,161 | 12,918 | 42% | 52% | 1% | 4% |
| Small molecules | Targeted protein degraders | 72 | 125 | 63 | 80% | 0% | 9% | 11% |
| Peptides | Other therapeutic peptides | 1,886 | 5,081 | 656 | 44% | 55% | 1% | 0% |
| Peptides | Incretin peptides (GLP-1, GIP, glucagon, amylin) | 775 | 1,620 | 454 | 98% | 0% | 2% | 0% |
| Antibodies and proteins | Monoclonal antibodies | 9,678 | 22,165 | 4,829 | 87% | 9% | 3% | 2% |
| Antibodies and proteins | Hormones, cytokines and other proteins | 2,045 | 5,055 | 555 | 90% | 7% | 2% | 0% |
| Antibodies and proteins | Bispecific and multispecific antibodies | 1,013 | 1,979 | 842 | 84% | 0% | 10% | 7% |
| Antibodies and proteins | Enzymes and toxins | 723 | 1,937 | 238 | 69% | 28% | 3% | 0% |
| Antibodies and proteins | Fusion proteins | 548 | 1,208 | 275 | 98% | 0% | 2% | 0% |
| Antibodies and proteins | Plasma-derived and polyclonal products | 314 | 1,258 | 126 | 81% | 18% | 0% | 0% |
| Antibodies and proteins | Antibody fragments and nanobodies | 254 | 495 | 99 | 100% | 0% | 0% | 0% |
| Conjugates and radiopharmaceuticals | Antibody-drug conjugates | 682 | 1,587 | 481 | 90% | 0% | 3% | 7% |
| Conjugates and radiopharmaceuticals | Radiopharmaceutical therapies | 189 | 506 | 144 | 97% | 0% | 1% | 2% |
| Conjugates and radiopharmaceuticals | Peptide- and small-molecule-drug conjugates | 17 | 20 | 12 | 81% | 0% | 0% | 19% |
| Conjugates and radiopharmaceuticals | Antibody-oligonucleotide conjugates | 9 | 9 | 9 | 100% | 0% | 0% | 0% |
| Nucleic acid drugs | Antisense oligonucleotides | 338 | 498 | 162 | 42% | 39% | 7% | 11% |
| Nucleic acid drugs | siRNA | 211 | 240 | 154 | 76% | 0% | 7% | 17% |
| Nucleic acid drugs | Other oligonucleotides | 52 | 131 | 22 | 18% | 56% | 16% | 10% |
| Nucleic acid drugs | mRNA therapeutics | 19 | 50 | 17 | 83% | 0% | 0% | 17% |
| Nucleic acid drugs | Aptamers | 13 | 18 | 5 | 100% | 0% | 0% | 0% |
| Gene therapies | AAV gene therapies | 275 | 371 | 192 | 51% | 0% | 2% | 47% |
| Gene therapies | Oncolytic viruses | 118 | 229 | 76 | 69% | 0% | 5% | 26% |
| Gene therapies | Gene editing | 47 | 79 | 44 | 26% | 0% | 5% | 69% |
| Gene therapies | Non-viral gene therapies | 40 | 77 | 13 | 93% | 0% | 7% | 0% |
| Gene therapies | Other viral-vector gene therapies | 34 | 67 | 19 | 83% | 0% | 17% | 0% |
| Gene therapies | Ex vivo gene-modified stem cells | 5 | 16 | 4 | 6% | 0% | 0% | 94% |
| Cell therapies | CAR-T cell therapies | 683 | 1,972 | 480 | 77% | 5% | 1% | 17% |
| Cell therapies | Mesenchymal stromal cells | 264 | 1,056 | 142 | 100% | 0% | 0% | 0% |
| Cell therapies | Other cell therapies | 261 | 819 | 139 | 96% | 0% | 4% | 0% |
| Cell therapies | CAR-NK and other CAR cells | 51 | 126 | 41 | 83% | 0% | 0% | 17% |
| Cell therapies | Tumor-infiltrating lymphocytes | 50 | 163 | 44 | 99% | 0% | 1% | 0% |
| Cell therapies | Dendritic cell therapies | 38 | 244 | 13 | 100% | 0% | 0% | 0% |
| Cell therapies | TCR-T cell therapies | 36 | 92 | 23 | 71% | 0% | 1% | 28% |
| Cell therapies | Other T-cell therapies | 28 | 257 | 10 | 100% | 0% | 0% | 0% |
| Cell therapies | NK cell therapies | 26 | 217 | 20 | 100% | 0% | 0% | 0% |
| Cell therapies | iPSC and ESC-derived cells | 25 | 56 | 23 | 56% | 0% | 0% | 44% |
| Vaccines | Other vaccines (platform not stated) | 1,728 | 3,374 | 775 | 58% | 16% | 0% | 26% |
| Vaccines | Protein, subunit and conjugate vaccines | 666 | 1,089 | 356 | 100% | 0% | 0% | 0% |
| Vaccines | Inactivated and live-attenuated vaccines | 361 | 894 | 162 | 100% | 0% | 0% | 0% |
| Vaccines | mRNA vaccines | 261 | 412 | 246 | 93% | 0% | 0% | 7% |
| Vaccines | Viral-vector vaccines | 92 | 251 | 48 | 98% | 0% | 0% | 2% |
| Vaccines | Peptide and neoantigen vaccines | 33 | 152 | 12 | 98% | 0% | 2% | 0% |
| Vaccines | DNA vaccines | 9 | 46 | 5 | 100% | 0% | 0% | 0% |
| Other biologics | Botanical and herbal products | 203 | 1,434 | 72 | 65% | 35% | 0% | 0% |
| Other biologics | Microbiome and live biotherapeutics | 80 | 764 | 41 | 95% | 0% | 0% | 5% |
| Other biologics | Allergen immunotherapy | 48 | 136 | 10 | 100% | 0% | 0% | 0% |
| Other biologics | Exosomes and extracellular vesicles | 28 | 87 | 23 | 64% | 0% | 0% | 36% |
| Other biologics | Bacteriophage therapies | 16 | 46 | 13 | 100% | 0% | 0% | 0% |
| Diagnostic imaging agents | Imaging radiotracers | 406 | 1,735 | 229 | 97% | 0% | 0% | 3% |

## Still open

| # | Item | Draft choice |
|---|---|---|
| 1 | Family list (9 therapeutic + diagnostics) | As shown above |
| 2 | Ex vivo gene-modified stem cells | Gene therapies (FDA's label). Only 5 industry trials found; most use code names |
| 3 | Thalidomide-class IMiDs | Conventional small molecules. Newer CELMoDs (iberdomide, mezigdomide) count as degraders |
| 4 | Cyclosporine and other cyclic natural-product peptides | Other therapeutic peptides (per MeSH) |
| 5 | Probiotics registered as drugs | Microbiome and live biotherapeutics |
| 6 | ChEMBL type mapping is coarse | ChEMBL "Cell" maps to Other cell therapies and "Protein" to Other proteins, unless the resolved drug name matches a finer rule (e.g. CYNK-001, taniraleucel, lands in Other cell therapies, not NK cells) |

Unless you say otherwise, I'm treating items 1 to 5 as accepted.

## Next steps

1. Precision samples: about 50 interventions per drug type (49 types), weighted to the MeSH, ChEMBL and description passes. Claude drafts labels; Josh reviews flagged rows plus a random 10%.
2. Approval mapping (Drugs@FDA, Purple Book, CBER lists).
3. Tests layer research: required tests per drug type, each cited.
