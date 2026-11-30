"""Build a lowercase name -> MeSH tree numbers index from NLM MeSH XML.

Inputs (data/raw/mesh/): desc2026.gz (descriptors) and supp2026.gz
(supplementary concept records, mapped to descriptors via HeadingMappedTo).
Output: data/cache/mesh_index.json {name: [full tree numbers]}. Full depth matters: at 4 levels
"Receptors, Chimeric Antigen" and every cell-surface receptor share D12.776.543.750.
Tree numbers are MeSH's structural chemistry classification
(D02 organic, D03 heterocyclic, D12 amino acids/peptides/proteins, D13 nucleic acids ...).
"""
import gzip
import json
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "mesh"
OUT = ROOT / "data" / "cache" / "mesh_index.json"
YEAR = 2026


def own_names(el, name_path):
    """The record's own name and entry terms only (not cross-references)."""
    out = [el.findtext(name_path)]
    out += [t.text for t in el.findall("ConceptList/Concept/TermList/Term/String")]
    return {n.lower() for n in out if n}


def main():
    names = defaultdict(set)
    desc_trees = {}
    with gzip.open(RAW / f"desc{YEAR}.gz") as f:
        for _, el in ET.iterparse(f):
            if el.tag != "DescriptorRecord":
                continue
            ui = el.findtext("DescriptorUI")
            trees = {t.text for t in el.iter("TreeNumber")}
            desc_trees[ui] = trees
            for n in own_names(el, "DescriptorName/String"):
                names[n] |= trees
            el.clear()
    with gzip.open(RAW / f"supp{YEAR}.gz") as f:
        for _, el in ET.iterparse(f):
            if el.tag != "SupplementalRecord":
                continue
            trees = set()
            for h in el.iter("HeadingMappedTo"):
                ui = h.findtext("DescriptorReferredTo/DescriptorUI", "").lstrip("*")
                trees |= desc_trees.get(ui, set())
            for n in own_names(el, "SupplementalRecordName/String"):
                names[n] |= trees
            el.clear()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({k: sorted(v) for k, v in names.items() if v}))
    print(f"{len(names)} names, {len(desc_trees)} descriptors -> {OUT}")


if __name__ == "__main__":
    main()
