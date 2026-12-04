# Molecular targets: build notes (2026-12-04)

A Target column on every approvals table: the gene symbol of the drug's molecular target, ChEMBL's mechanism
text on hover, a link to the drug's ChEMBL record. Asked for 2026-12-04 ("the specific molecular target for each").

## How it works

| Piece | File |
|---|---|
| Fetch | `ingest/chembl_targets.py` -> `data/cache/chembl_targets.json` (carried in the snapshot) |
| Layer | `transform/panel.py` `target_index()`; approvals rows get `target`, each type `targets_found` |
| Page | Target column in both approvals tables (`site/templates/type.html.j2`), Methods "Molecular targets" |
| Tests | `tests/test_targets.py` |

1. FDA ingredient name to one ChEMBL parent molecule, exact only (preferred name, then synonym), trying the
   name as listed, then without the biologic suffix, a salt, or an isotope hyphen. Two parents = ambiguous, no target.
2. Mechanisms asked by **parent** id. ChEMBL files a mechanism under the form it was curated from, often a salt
   (cariprazine's sits on the hydrochloride), so asking by the molecule's own id missed about a quarter of drugs.
3. Target to gene symbols: one to three genes joined with "/" (a heterodimer reads ITGA4/ITGB7); more, or none,
   prints ChEMBL's target name. Labels past three per drug collapse to "+N".

## Results

- 870 ingredients: 756 resolved, 114 not found. 476 distinct targets.
- 631 of 841 approval rows carry a target (75%). By family: conjugates 95%, small molecules 83%, nucleic acids
  80%, peptides 80%, antibodies and proteins 75%, gene therapy 73%, cell therapy 43%, vaccines 1 of 41, other 0 of 7.
- Precision: 40 rows with a target drawn at random, each read against the drug's label mechanism: 39 match the label, 1 is ChEMBL's call where the label has none (0.975 even counting that one as a miss, above the 0.9 bar).
  One combination partly covered (dienogest has no target in ChEMBL, so only ESR1 shows for dienogest/estradiol).
  Cannabidiol shows CNR1 (ChEMBL's "CB1 negative allosteric modulator"); the label states the mechanism is unknown,
  counted right because the page cites ChEMBL's curation, not the label.
- Non-gene labels are kept as ChEMBL names them: organisms ("Candida"), substrates ("L-arginine"), bacterial genes ("bla").

## Monthly

A fetch step after `fda`. Only new ingredients are looked up; misses retried after 90 days, found ones re-read
yearly. ChEMBL answers some requests with 500s (names with commas always, others on a bad day): an ingredient
that fails five tries is left out and asked again next run; the step fails only when most lookups fail.
A full first run takes about 40 minutes at six workers.

## Not built

Company market cap / private funding hover: probed 2026-12-04 (exact SEC match for 22% of sponsor groups before
alias mapping), awaiting Josh's go.
