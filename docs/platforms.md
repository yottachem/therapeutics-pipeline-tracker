# Platforms layer: review (2026-11-30)

Started because the tests layer named methods but no products: full/empty analysis listed no platform, although NanoMosaic and Refeyn sell one (Josh, 2026-11-30).

## The rule, applied the same way to every vendor

A product is listed only where a source names it for that test. Nothing else decides inclusion.

| Source tier | What it can support |
|---|---|
| Peer-reviewed, standards (USP, NIST, pharmacopoeia, regulator) | A method row, and a product named in it |
| Preprint | The same, marked "preprint" on the page |
| Vendor's own page or release | Last resort only, where no independent source names the product and leaving it off would misstate the market. Carries a visible **Self-reported** chip on the page. Never a method row, never a comparison or performance claim (enforced by `tests/test_platforms.py`) |

- Every method and product carries a verbatim quote; a test checks each quote against the fetched source text, so nothing reaches a page uncited.
- As of 2026-11-30 no listing rests on a vendor page: all 57 sources are independent, so no Self-reported chip is shown. The chip and its test stay in place for the first listing that needs one.
- Josh's connection to a listed company is not noted anywhere on the site (decision 2026-11-30).
- No ranking, no commentary, and the list is not a complete market survey. The page says so.

## Where it stands

All 47 tests carry at least one cited method: 93 named products over 62 sources, every one of them independent of the vendor. Nothing is left at "not researched yet".

| Test | Methods | Products |
|---|---|---|
| Sequence identity (full vector, plasmid or construct) | Long-read sequencing | Pacific Biosciences Revio; Pacific Biosciences Sequel II |
| Off-target editing analysis | Short-read sequencing | Illumina NovaSeq 6000; MGI DNBSEQ-T7 |
| On-target editing efficiency | Amplicon sequencing of the target site | Illumina MiSeq i100 Plus |
| Integration site analysis | Long-read sequencing, Short-read sequencing | Oxford Nanopore Technologies PromethION; Illumina NextSeq 2000 |
| Tumor and normal sequencing for neoantigen selection | Whole-exome sequencing | Illumina NovaSeq 6000 |
| Whole-genome sequencing of strain or phage | Short-read sequencing | Illumina MiSeq |
| Karyotype and genomic stability | G-banded karyotyping, Optical genome mapping, SNP microarray, Whole-exome sequencing | Bionano Genomics Saphyr; Thermo Fisher Scientific KaryoStat HD Assay; Illumina NovaSeq X Plus |
| Adventitious virus detection (including NGS) | In vitro cell culture assays, Short-read sequencing, Long-read sequencing | Illumina NextSeq 2000; Oxford Nanopore Technologies PromethION |
| Vector genome titer | Digital PCR, Nanoneedle single-molecule assay | Bio-Rad QX200 Droplet Digital PCR; NanoMosaic Tessie |
| Vector copy number per cell | Digital PCR, Real-time PCR | Bio-Rad QX ONE Droplet Digital PCR; Bio-Rad QX200 Droplet Digital PCR |
| Replication-competent virus (RCA, RCR, RCL) | In vitro cell culture assays, Real-time PCR | Thermo Fisher Scientific (Applied Biosystems) QuantStudio 7 Flex |
| Shedding and biodistribution | Digital PCR, Real-time PCR | Bio-Rad QX200 Droplet Digital PCR; Thermo Fisher Scientific QuantStudio 3D Digital PCR |
| Cell persistence and expansion in patients | Flow cytometry, Digital PCR | BD Biosciences FACSLyric; Miltenyi Biotec MACSQuant Analyzer 10; Bio-Rad QX200 Droplet Digital PCR |
| Residual host-cell or plasmid DNA | Real-time PCR, Digital PCR | Thermo Fisher Scientific QuantStudio 6 Flex; Bio-Rad QX200 Droplet Digital PCR |
| Mycoplasma | Culture and indicator cell methods (compendial), Nucleic acid amplification (PCR) | Greiner CytoCheck Mycoplasma detection kit; Roche MycoTOOL PCR Mycoplasma detection kit; Thermo Fisher Scientific (Life Technologies) MycoSEQ Mycoplasma detection kit |
| Donor and plasma-pool viral markers (HIV, HBV, HCV) | Nucleic acid amplification (PCR), Serological immunoassay (HBsAg | Roche Diagnostics cobas TaqScreen MPX; Abbott Alinity s; Abbott Architect i2000; Roche Diagnostics Elecsys HIV Duo |
| Cell identity and phenotype (surface markers) | Flow cytometry | BD Biosciences FACSCanto II; Beckman Coulter CytoFLEX |
| Transgene or CAR expression | Flow cytometry | BD Biosciences FACSCanto II |
| Viable cell count and viability | Flow cytometry, Automated image-based cell counting | BD Biosciences FACSCanto II; Beckman Coulter Vi-CELL BLU; Logos Biosystems LUNA-II |
| Residual undifferentiated or unwanted cells | Real-time PCR, Digital PCR, Single-molecule FISH read by flow cytometry | Bio-Rad QX200 Droplet Digital PCR |
| Primary structure and post-translational modifications | LC-MS peptide mapping | Thermo Fisher Scientific Q Exactive HF |
| Glycosylation profile | HILIC separation with fluorescence and MS detection of released glycans | Waters BioAccord system |
| Host-cell protein impurities | ELISA, LC-MS/MS proteomics | Thermo Fisher Scientific Orbitrap Astral |
| Drug-to-antibody ratio and conjugation sites | Hydrophobic interaction chromatography with UV/Vis detection, Native mass spectrometry, Reversed-phase LC with a triple quadrupole mass analyzer, Reversed-phase LC with a time-of-flight mass analyzer | Waters Xevo TQ-S Micro; Agilent 6550 iFunnel Q-TOF |
| Proteome-wide degradation selectivity | Data-independent acquisition proteomics | Thermo Fisher Scientific Orbitrap Astral |
| Drug concentrations in patients by LC-MS | LC-MS/MS quantification in plasma or serum | Shimadzu LCMS-8050 triple quadrupole; Waters Xevo TQ-S |
| Purity and related impurities | Capillary electrophoresis (CE-SDS) | AB Sciex PA800 Plus |
| Aggregates, fragments and charge variants | Size-exclusion chromatography (SEC-HPLC), Cation-exchange chromatography, Imaged capillary isoelectric focusing (icIEF) | Agilent 1260 Infinity HPLC; ProteinSimple iCE3 icIEF |
| Unconjugated payload or free drug | LC-MS/MS quantification in plasma or serum | SCIEX Triple Quad 5500 |
| RNA integrity, capping and poly(A) tail | Ion-pair reversed-phase HPLC, Capillary and microchip gel electrophoresis, LC-MS of RNase digestion products | AB Sciex PA800 Plus; Agilent Fragment Analyzer |
| Plasmid supercoiled form | Capillary and microchip gel electrophoresis, Anion-exchange chromatography | Qiagen QIAxcel Advanced |
| Chemical fingerprint of a complex mixture | HPLC or UHPLC fingerprinting, High-performance thin-layer chromatography (HPTLC) | Agilent 1290 UHPLC; Waters Acquity H-Class UPLC; CAMAG TLC Scanner 4; CAMAG TLC Visualizer |
| Radiochemical identity and purity | Radio-HPLC, Radio-TLC | Berthold HERM LB 500 NaI detector; Waters Acquity H-Class UPLC |
| Anti-drug antibodies (immunogenicity) | Bridging ELISA, Electrochemiluminescence immunoassay, Automated microfluidic immunoassay | BioTek Synergy HT microplate reader; Meso Scale Discovery Sector Imager 6000; Gyros Gyrolab Workstation |
| Neutralizing antibodies | Live-virus microneutralization (cytopathic effect), Live-virus focus reduction (immunospot), Pseudovirus luciferase neutralization | Cellular Technology Limited ImmunoSpot S6 Ultra-V; BMG Labtech FLUOstar Omega |
| Drug concentrations in patients by ligand-binding assay | Automated microfluidic immunoassay, ELISA, Electrochemiluminescence immunoassay, Automated clinical immunoanalyzer (ECL) | Gyros Protein Technologies Gyrolab; BioTek Synergy H1 microplate reader; Meso Scale Discovery Sector S 600; Roche Diagnostics cobas e411 |
| Vaccine immune response (antibody and T-cell) | Interferon gamma release assay (ELISA or ELISpot), Flow cytometry | AID Automated ELISpot reader |
| Allergen content and IgE-binding potency | IgE-binding potency against pooled human sera | Thermo Fisher Scientific Phadia |
| Potency (biological activity) | Interferon gamma release assay (ELISA or ELISpot), Target cell killing assay, Flow cytometry | Sartorius Incucyte; Tecan Spark microplate reader |
| Infectious titer | Digital PCR, Flow cytometry | Bio-Rad QX ONE Droplet Digital PCR |
| Sterility | Membrane filtration culture (compendial), Automated microbial detection in liquid culture | bioMérieux BacT/ALERT 3D |
| Endotoxin | Gel clot LAL assay, Chromogenic LAL assay, Recombinant Factor C assay | Lonza PYROGENT Plus LAL assay; Charles River Endosafe Endochrome-K; Charles River Endosafe Portable Test System (PTS); Lonza QCL-1000 endpoint chromogenic LAL assay; bioMérieux (Hyglos) ENDOLISA; bioMérieux (Hyglos) ENDOZYME |
| Target imaging to select patients | PET/CT imaging | Siemens Healthineers Biograph mCT |
| Radiation dosimetry | Quantitative SPECT/CT imaging | Siemens Healthineers Symbia Intevo Bold; Siemens Healthineers Symbia T16 |
| Full-to-empty particle ratio | Analytical ultracentrifugation, Mass photometry, Charge detection mass spectrometry, Nanoneedle single-molecule assay, Anion-exchange chromatography, Size-exclusion chromatography with multi-angle light scattering, UV spectroscopy (A260/A280), Transmission electron microscopy | Beckman Coulter Optima AUC; Refeyn SamuxMP; Megadalton Solutions Charge detection mass spectrometry service; NanoMosaic Tessie |
| Particle size, number and morphology | Dynamic light scattering | Malvern Panalytical Zetasizer Nano ZS |
| Elemental impurities | Inductively coupled plasma mass spectrometry | Agilent 7900 ICP-MS; Thermo Fisher Scientific iCAP RQ ICP-MS |

Sources (62): ACS Omega 2022; ACS Omega 2026; Analytical and Bioanalytical Chemistry 2019; BMC Proceedings 2011; Bioanalysis 2026; Biochemistry and Biophysics Reports 2026; Biologicals 2025; Biomedical Chromatography 2026; Biomedicines 2026; Biotechnology Reports 2026; Blood Advances 2026; Bone Marrow Transplantation 2025; Brazilian Journal of Microbiology 2015; Cancer Research Communications 2026; Drug Design, Development and Therapy 2026; EJNMMI Radiopharmacy and Chemistry 2026; European Journal of Nuclear Medicine and Molecular Imaging 2021; Frontiers in Bioengineering and Biotechnology 2026; Frontiers in Chemistry 2021; Frontiers in Immunology 2021; Frontiers in Immunology 2023; Frontiers in Immunology 2026; Frontiers in Pharmacology 2026; Gene Therapy 2024; International Journal of Analytical Chemistry 2022; International Journal of Molecular Sciences 2023; International Journal of Molecular Sciences 2026; Journal of Chromatography A 2025; Journal of Immunology Research 2016; Journal of Natural Products 2026; Journal of Translational Medicine 2021; Journal of Virology 2026; Journal of the American Society for Mass Spectrometry 2026; Microbiology Resource Announcements 2026; Microorganisms 2020; Molecular Therapy Methods and Clinical Development 2020; Molecular Therapy Methods and Clinical Development 2023; Molecular Therapy Methods and Clinical Development 2025; Molecular Therapy Nucleic Acids 2025; Nature Communications 2026; Particle and Fibre Toxicology 2012; Pharmaceuticals 2025; Reviews in Medical Virology 2026; SLAS Technology 2020; STAR Protocols 2026; Scandinavian Journal of Immunology 2025; Scientific Reports 2020; Scientific Reports 2025; Small 2025; Stem Cell Research and Therapy 2026; Tissue Engineering and Regenerative Medicine 2026; Vaccines 2025; Viruses 2026; Vox Sanguinis 2026; bioRxiv 2026; mAbs 2019.

Known gaps:
- 25 of the 96 method rows carry no product, because the paper names the column, the kit or the technique and not the instrument. Examples: G-banded karyotyping for Karyotype and genomic stability; In vitro cell culture assays for Adventitious virus detection (including NGS); Real-time PCR for Vector copy number per cell; In vitro cell culture assays for Replication-competent virus (RCA, RCR, RCL); Real-time PCR for Shedding and biodistribution. The full list is in `data/cache/platforms.csv` (rows with an empty product).
- Europe PMC has no open full text for a sizeable minority of the best candidate papers (16 so far, including Gee 2008 on Endosafe PTS, the CHANGE-seq and UNCOVERseq off-target papers, and two integration-site papers), and PMC blocks the article page. Those were dropped and replaced with other open-access sources rather than quoted from an abstract.
- Coverage is one or a few cited sources per test, not a market survey: a vendor absent from a row is not evidence that it does not sell for that test. 27 tests still rest on a single source.

## How it runs

```
uv run python -m ingest.platform_sources        # download sources, extract text
uv run python -m transform.platforms            # -> data/cache/platforms.csv
uv run python -m transform.panel && uv run python site/build.py
```

Tests: `tests/test_platforms.py` (8) and two more in `tests/test_site.py`. Full suite 382 pass.

## Calls for Josh

All five answered 2026-11-30 and applied.

| # | Call | Josh's answer | What was done |
|---|---|---|---|
| 1 | Vendor pages as product evidence | Cross-validated only, unless leaving the product off would significantly decrease listing accuracy; then it must be clearly marked self-reported | Both vendor-page listings were replaced with peer-reviewed sources (Refeyn SamuxMP via Mol Ther Nucleic Acids 2025, Beckman Coulter CytoFLEX via Tissue Eng Regen Med 2026), and the two vendor entries were dropped from the sources file. A vendor-tier product now renders a **Self-reported** chip, asserted by `test_a_vendor_sourced_product_is_marked_self_reported` |
| 2 | Completeness | OK | Each test lists what sources name, which is not the whole market, and the page says so |
| 3 | Order | Alphabetical is fine | Methods in source order, products alphabetical by vendor then name |
| 4 | Depth per test | Go deeper | Two depth tranches run. Viability gained automated image-based cell counting (LUNA-II, Vi-CELL BLU), which closed the one vendor-only gap; the four tests that showed no product at all (chemical fingerprint, allergen potency, potency, target imaging) now each name one, so every test on the page has at least one product. Remaining: 25 of 96 method rows name no product, and 27 tests rest on a single source |
| 5 | Instruments only | Products are instruments, kits and assays | Columns, resins and consumables named in the same sentence (ProPac WCX-10, TSKgel G3000W, Protein-PAK Hi Res HIC) stay off |

## Next

- First pass is complete: 47 of 47 tests, and every test names at least one product. The open work is the rest of call 4: of 96 method rows 25 name no product, and 27 tests rest on a single source.
- The method rows for 10 tests can reuse quotes already verified in the tests layer (`taxonomy/test_needs.yaml` names flow cytometry, qPCR, sequencing, karyotyping and chromatography), which would cut the research per test.
