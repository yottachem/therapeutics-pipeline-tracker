# FDA Approvals Layer

Date: 2026-11-29 · Code: `ingest/fda.py`, `transform/approvals.py` · Tests: `tests/test_approvals.py` · Output: `data/cache/approvals.parquet`

## What it counts

One row per FDA application, typed with the same classifier as the trials.

| Source | Covers | Counted as novel |
|---|---|---|
| Purple Book (monthly CSV) | Every licensed biologic, CDER and CBER: antibodies, proteins, vaccines, cell and gene therapies, plasma products, allergenics | 351(a) originator licenses |
| Drugs@FDA (weekly zip) | NDAs | Original approvals of chemical type 1 (new molecular entity) |

- **Biosimilars** (351(k)) are counted separately, never as novel.
- **Same ingredient:** a later CDER license for an ingredient already approved does not count as novel. Examples: Eylea HD, Opdivo Qvantig, Basaglar, and oral/IV NDA pairs. CBER products are each counted, because their FDA names are generic ("COVID-19 Vaccine, mRNA" covers Comirnaty and Spikevax).
- **Excluded:** contrast agents, fibrin sealants, cord-blood HPC, skin and patch tests, acellular grafts, pooled plasma.

## Accuracy

- **Check against FDA:** CDER novel approvals per year match FDA's published Novel Drug Approvals in 5 of 7 years (2018-2024). The other two are 2020 (+2) and 2021 (-1). FDA's list also counts a few NDAs that are not type 1 (Azedra, type 5), which this method leaves out.
- **Every approval since 2010 has a type** (860 novel), and all were checked by hand, not sampled. The check found 25 mistyped products, all fixed with tests:
  - **Vaccine platforms:** FDA's "Vaccine, Live" and "Vaccine, Recombinant" naming
  - **Plasma-derived clotting factors:** moved to plasma products
  - **Peptides filed as proteins:** icatibant, icotrokinra
  - **Defibrotide:** now oligonucleotide
  - **Pivekimab sunirine:** now ADC
  - **Sr-89, Sm-153:** now radiotherapeutics
- **Knock-on fixes to trials:** 315 trial interventions changed and were all checked. The main ones:
  - Gadolinium contrast is now excluded.
  - "Immune globulin" written as two words now resolves.
  - Flublok and H5N1 vaccines now get a platform.

  Trial precision is unchanged: 47 of 49 types still pass.

## Novel approvals since 2010, by family

| Family | Since 2010 | Since 2021 | Biosimilars |
|---|---:|---:|---:|
| Small molecules | 447 | 168 | 0 |
| Antibodies and proteins | 219 | 85 | 96 |
| Vaccines | 41 | 20 | 0 |
| Peptides | 40 | 17 | 0 |
| Nucleic acid drugs | 25 | 15 | 0 |
| Gene therapies | 22 | 19 | 0 |
| Cell therapies | 21 | 14 | 0 |
| Conjugates and radiopharmaceuticals | 19 | 7 | 0 |
| Diagnostic imaging agents | 19 | 5 | 0 |
| Other biologics | 7 | 2 | 0 |

Gene therapies stand out: 19 of their 22 approvals came in 2021 or later. Per-type counts are in `approvals.parquet`.

## Boundary calls (accepted 2026-11-29)

| Call | Applied as |
|---|---|
| Recombinant clotting factors, ADAMTS13, recombinant C1 inhibitor (Ruconest) | Hormones, cytokines and other proteins |
| Plasma-derived factors, fibrinogen, plasminogen, prothrombin complex | Plasma-derived and polyclonal products |
| Gene-corrected keratinocytes (Zevaskyn), encapsulated cell implant (Encelto), thymus tissue (Rethymic) | Other cell therapies |
| Lucinactant (peptide surfactant) | Other therapeutic peptides |
| Parathyroid hormone 1-84 (Natpara) | Left in Other therapeutic peptides (MeSH) |
| Insulin + GLP-1 fixed combinations (Xultophy, Soliqua) | Hormones, cytokines and other proteins |
| New 2026 INNs not yet in MeSH, filed as NDA new molecular entities | Small molecules (pass `nda_default`, listed for review) |
