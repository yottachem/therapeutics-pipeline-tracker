# Taxonomy Review: Draft 3 (accuracy check)

Date: 2026-11-28 · For: Josh · Draft 2: `docs/archive/taxonomy-review-draft2.md` · Tests: `tests/test_taxonomy.py` (113 pass)

## Result

| | Round 1 (before fixes) | After 3 fix rounds |
|---|---:|---:|
| Drug types at or above 0.9 precision | 35 of 49 | **46 of 49** |
| Lowest type | mRNA therapeutics 0.20 | Other vaccines 0.42 (see decision 1) |
| Trial coverage, all sponsors / industry | 85% / 78% | 85% / 79% |

Precision means the share of a type's trial entries that really are that type. It comes from about 50 sampled entries per type, with each classifier pass weighted back to its true share. Every figure has a 95% interval in `precision/summary.csv`.

## Still below 0.9

| Drug type | Precision | 95% interval | What the remaining errors are |
|---|---:|---|---|
| Other vaccines (platform not stated) | 0.42 | 0.30-0.56 | 45 of 50 are vaccines whose platform is public but not in the record (PedvaxHIB, Twinrix, CoronaVac). Only 5 are not vaccines |
| Other cell therapies | 0.85 | 0.72-0.92 | Code-named NK and T-cell products whose description says only "cell therapy"; drugs given around a transplant (mesna, plerixafor) |
| Other therapeutic peptides | 0.86 | 0.74-0.93 | MeSH files some small molecules under peptides (birinapant, neladenoson, NMN) |

## Biggest gains

| Drug type | Before | After | Main fix |
|---|---:|---:|---|
| mRNA therapeutics | 0.20 | 0.92 | mRNA vaccines (COVID, flu, HIV, Moderna 1xxx/4xxx/5xxx numbers) now go to mRNA vaccines |
| Other oligonucleotides | 0.39 | 0.91 | MeSH tree numbers were cut to 4 levels, so "DNA analysis" and similar landed here; CpG adjuvants in vaccines no longer count |
| Peptide-drug conjugates | 0.46 | 1.00 | Bare "PDC"/"BTC" removed: they meant platinum doublet, plasmacytoid DCs and biliary tract cancer |
| Other viral-vector gene therapies | 0.49 | 0.94 | Vectors used to make cell products, and vector vaccines (zopapogene, PROSTVAC), moved out |
| Non-viral gene therapies | 0.50 | 0.94 | Plasmid DNA vaccines now go to DNA vaccines |
| Bispecifics | 0.75 | 0.92 | "-tamab" dropped as a stem: it is the tumour-target infix (inetetamab, tafasitamab are monospecific). Bispecific -tamab drugs are listed by name |
| Antisense | 0.79 | 1.00 | Exact MeSH prefixes; the "anti-sense" spelling; morpholinos |

The other fixes:
- **MeSH:** MeSH is now matched at full depth. At 4 levels, every cell-surface receptor (Eylea, FGF receptor) counted as a CAR-T.
- **ChEMBL:** a code's ChEMBL drug name is checked before MeSH. A dosage-form guard catches code collisions, for example an oral "CTX001" tablet versus exa-cel.
- **Exclusions:** HSCT grafts, hemostatic devices, ICG and ultrasound contrast are now excluded.

## Boundary calls made while labeling (please confirm)

| Call | Applied as |
|---|---|
| Edited CAR-T / TCR-T | Gene editing (precedence) |
| In vivo CAR (mRNA-LNP) | CAR-T; myeloid in vivo CAR goes to CAR-NK and other CAR cells |
| STAR-T (antibody binder on TCR chains) | CAR-T, not TCR-T |
| Immunotoxins (moxetumomab, LMB-100) | ADCs |
| Bispecific ADCs (BL-B01D1, IBI3005) | ADCs |
| Bifunctional mAb-trap fusions (bintrafusp, SHR-1701, ASKG712) | Bispecifics |
| Efgartigimod | Antibody fragments |
| Recombinant clotting factors (rFVIIa) and andexanet | Hormones, cytokines and other proteins (per the definition); FVIII-Fc goes to Fusion proteins |
| Cyclic peptide drugs (cyclosporine, voclosporin, romidepsin, plitidepsin, rezafungin, teicoplanin) | Other therapeutic peptides |
| Teduglutide (GLP-2) | Other therapeutic peptides, not incretins |
| ACTH / corticotropin | Other therapeutic peptides |
| Split and subunit inactivated flu (Fluzone, Influvac, Grippol) | Inactivated and live-attenuated vaccines |
| MVA-BN smallpox vaccine; live Ad4/Ad7 adenovirus vaccine | Inactivated and live-attenuated (the virus is the vaccine, not a vector) |
| Whole tumour-cell vaccines (GVAX, viagenpumatucel-L, gp96-Ig) | Other vaccines |
| DC-CIK, MASCT (DCs plus T cells), DLI, NK-enriched DLI | Other T-cell therapies |
| MSC exosomes and secretome | Exosomes and EVs (EV outranks cells) |
| Expanded cord-blood / HSPC products (omidubicel-type, dilanubicel) | Other cell therapies; plain HSCT stays excluded |
| Y-90 radioembolization microspheres | Radiopharmaceutical therapies (US devices) |
| Homeopathic preparations (Tenoten, Radium bromatum) | Botanical and herbal products |

## Decided 2026-11-29

All four accepted as recommended; spot check done (no disagreements, 416 rows marked reviewed).
- Other vaccines renamed "Vaccines, platform not identified": counted in the vaccines family total only, scored at family level (0.905). 47 of 49 types now pass.
- Bar stays 0.9. Other cell (0.85) and Other peptides (0.86) publish with a "lower accuracy" note (from `low` in `precision/summary.csv`); fix in the first monthly run.
- Draft 2 items 1-5 confirmed.

## Decisions for you (answered above)

| # | Decision | Recommendation |
|---|---|---|
| 1 | Other vaccines (0.42). 90% are vaccines, but their platform is unknown to the classifier | Rename it **"Vaccines, platform not identified"** and show it only inside the vaccines family total. On that definition its precision is 0.90. Brand lists will keep shrinking it monthly |
| 2 | Precision bar: 0.9 (current) or 0.8 (lifesci-tools-tracker) | Keep 0.9. 46 of 49 already pass; types under the bar get a "lower accuracy" note on the site |
| 3 | Other cell therapies (0.85) and Other peptides (0.86) | Publish with the note; fix in the first monthly run |
| 4 | Draft 2 open items 1-5 | Treated as accepted unless you say otherwise. Item 6 is fixed: code-named cell products now read their description first (CYNK-001 now counts as NK) |

## Your spot check

`precision/spot_check.csv`: 416 rows, made up of 181 flagged (a "no", "unclear" or judgment label) and 235 random (10% of the sample).
- Fill `josh_label` only where you disagree (yes / no / unclear).
- Fastest order: the 100 judgment rows first. Their reasons start with "judgment".
- Then run `uv run python -m precision.score`, and `--reviewed 2026-MM-DD` to mark the batch done.

## Process change: stable samples

Each (trial, drug) pair now has a fixed random number, and a stratum's sample is its lowest numbers. A rule change or monthly refresh keeps most sampled rows, so labels carry over.
- Round 3 needed 162 new labels, not about 1,300.
- Rows that leave the sample keep their labels in `precision/labels_archive.csv`.
- A label also follows the drug: a row marked "no: correct type X" counts as a known answer wherever it lands later.

## Next steps

1. Your spot check and decisions 1-3.
2. Approval mapping (Drugs@FDA, Purple Book, CBER lists).
3. Tests layer research: required tests per drug type, each cited.
