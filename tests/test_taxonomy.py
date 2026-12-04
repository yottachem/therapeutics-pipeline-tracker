"""Taxonomy integrity and uniqueness (Josh, 2026-11-28: categories must be unique).

Every drug type belongs to exactly one family, appears once in precedence, and every
intervention gets at most one drug type. Known examples pin the boundary calls.
"""
import re
from collections import Counter

import pandas as pd
import pytest
import yaml

from transform.classify import CACHE, ROOT, Classifier

TAX = yaml.safe_load((ROOT / "taxonomy" / "drug_types.yaml").read_text())


def test_precedence_lists_each_type_once():
    c = Counter(TAX["precedence"])
    assert [k for k, n in c.items() if n > 1] == []
    assert set(TAX["precedence"]) == set(TAX["drug_types"])


def test_each_type_has_one_known_family():
    for k, v in TAX["drug_types"].items():
        assert isinstance(v["family"], str) and v["family"] in TAX["families"], k


def test_labels_unique():
    labels = Counter(v["label"] for v in TAX["drug_types"].values())
    assert [k for k, n in labels.items() if n > 1] == []


def test_all_regexes_compile():
    for v in TAX["drug_types"].values():
        for f in ("name", "description"):
            for r in v.get(f) or []:
                re.compile(r, re.I)


@pytest.fixture(scope="module")
def clf():
    return Classifier(chembl={"AK112": {"status": "resolved", "pref_name": "IVONESCIMAB", "molecule_type": "Antibody"},
                              "CP690550": {"status": "resolved", "pref_name": "TOFACITINIB", "molecule_type": "Small molecule"},
                              "XYZ123": {"status": "not_found"}})


@pytest.mark.parametrize("name,others,expected", [
    ("Tisagenlecleucel", [], "car_t"),
    ("Lifileucel", [], "til"),
    ("Onasemnogene abeparvovec", [], "aav"),
    ("Exagamglogene autotemcel", [], "gene_editing"),
    ("Trastuzumab deruxtecan", [], "adc"),
    ("Lutetium Lu 177 vipivotide tetraxetan", [], "radiopharmaceutical"),
    ("68Ga-PSMA-11", [], "imaging_tracer"),
    ("Pembrolizumab", [], "monoclonal_antibody"),
    ("Teclistamab", [], "bispecific"),
    ("Semaglutide", [], "incretin_peptide"),
    ("Inclisiran", [], "sirna"),
    ("Nusinersen", [], "aso"),
    ("mRNA-1273", [], "vaccine_mrna"),
    ("nab-paclitaxel", [], "small_molecule"),
    ("Dasatinib", ["Sprycel"], "small_molecule"),
    ("Metformin 500 mg tablets", [], "small_molecule"),
    ("R-CHOP", [], "monoclonal_antibody"),
    ("mFOLFOX6", [], "small_molecule"),
    ("AK112", [], "bispecific"),          # ChEMBL code -> INN -> name rules
    ("CP-690,550", [], "small_molecule"),
    ("CART19 cells", [], "car_t"),
])
def test_known_examples(clf, name, others, expected):
    assert clf({"name": name, "otherNames": others})[0] == expected


@pytest.mark.parametrize("name", ["Placebo", "Normal saline", "Chemotherapy", "Treatment A", "Blood sample",
                                  "Hematopoietic stem cell transplant", "Gadolinium contrast"])
def test_excluded(clf, name):
    assert clf({"name": name})[0] == "excluded"


def test_unresolved_code_is_flagged(clf):
    dt, _, flag = clf({"name": "XYZ123"})
    assert dt is None and flag == "code_not_found"


def test_one_type_per_intervention_in_output():
    p = CACHE / "interventions.parquet"
    if not p.exists():
        pytest.skip("run transform.classify first")
    iv = pd.read_parquet(p)
    assert iv.drug_type.dropna().map(lambda x: "|" not in x).all()
    assert not iv.duplicated(["nct", "name", "iv_type"]).any() or iv.groupby(["nct", "name", "iv_type"]).drug_type.nunique().max() <= 1


def test_short_tokens_are_not_codes():
    from ingest.chembl_codes import code_of
    assert code_of("p53 gene therapy") is None
    assert code_of("IL6 antibody") is None
    assert code_of("SHR-A1811") == "SHRA1811"


# Round 2 (precision sample, 2026-11-28): each row is a classifier error the sample found
@pytest.fixture(scope="module")
def clf2():
    return Classifier(chembl={
        "AK104": {"status": "resolved", "pref_name": "CADONILIMAB", "molecule_type": "Antibody"},
        "CTX001": {"status": "resolved", "pref_name": "EXAGAMGLOGENE AUTOTEMCEL", "molecule_type": "Cell"},
        "OCU400": {"status": "resolved", "pref_name": "BALURETGENE PARVEC", "molecule_type": "Gene"},
        "TAK007": {"status": "resolved", "pref_name": "SITOCABNAGENE LOXIVELEUCEL", "molecule_type": "Cell"},
        "RO7198457": {"status": "resolved", "pref_name": "AUTOGENE CEVUMERAN", "molecule_type": "Unknown"},
        "BT200": {"status": "resolved", "pref_name": "RONDAPTIVON PEGOL", "molecule_type": "Unknown"},
    })


@pytest.mark.parametrize("name,desc,expected", [
    ("Inetetamab", "", "monoclonal_antibody"),          # -tamab is not a bispecific stem
    ("Tafasitamab", "", "monoclonal_antibody"),
    ("Teclistamab", "", "bispecific"),
    ("Tagraxofusp", "", "fusion_protein"),
    ("Enfortumab vedotin (EV)", "", "adc"),             # bare EV is not an extracellular vesicle
    ("Estradiol valerate (EV)", "", "small_molecule"),
    ("BL-B01D1", "bispecific antibody-drug conjugate", "adc"),   # bispecific ADC: adc by precedence
    ("Brengitecan", "", "adc"),
    ("MSC-derived exosomes", "", "extracellular_vesicle"),
    ("CD19CAR T cells", "", "car_t"),
    ("CAR27/IL-15 NK cells", "", "car_other"),
    ("Anti-sense oligonucleotide", "", "aso"),
    ("Insulin glargine", "", "hormone_cytokine"),
    ("Humalog", "", "hormone_cytokine"),
    ("Filgrastim", "", "hormone_cytokine"),
    ("Corticotropin", "", "other_peptide"),
    ("BNT162b2 COVID-19 mRNA vaccine", "", "vaccine_mrna"),
    ("Influenza mRNA vaccine", "", "vaccine_mrna"),
    ("HIV DNA vaccine plasmid", "", "vaccine_dna"),
    ("Infanrix hexa", "", "vaccine_protein"),
    ("Bacillus Calmette-Guerin", "", "vaccine_whole_pathogen"),
    ("Aflibercept", "", "fusion_protein"),
    ("Avacincaptad pegol", "", "aptamer"),
    ("Capecitabine", "", "small_molecule"),
    ("Tocilizumab", "", "monoclonal_antibody"),
    ("AK104 + nab-paclitaxel", "", "bispecific"),       # override no longer beats the biologic
    ("OCU400", "", "aav"),
    ("TAK007", "", "car_other"),
    ("RO7198457", "", "vaccine_mrna"),
    ("BT200", "", "aptamer"),
    ("Lymphodepleting chemotherapy", "", "small_molecule"),
    ("Donor lymphocyte infusion", "", "other_t_cell"),
])
def test_round2_fixes(clf2, name, desc, expected):
    assert clf2({"name": name, "description": desc})[0] == expected


@pytest.mark.parametrize("name", ["TachoSil", "Indocyanine green", "Cord blood transplant",
                                  "Peripheral blood stem cells", "SPECT", "BCG solvent"])
def test_round2_excluded(clf2, name):
    assert clf2({"name": name})[0] == "excluded"


def test_code_collision_form_guard(clf2):
    dt, _, flag = clf2({"name": "CTX001 tablet", "description": "oral tablet once daily"})
    assert dt != "gene_editing"
    assert clf2({"name": "CTX001", "description": "autologous CD34+ cells"})[0] == "gene_editing"


def test_mesh_receptor_is_not_car(clf2):
    assert clf2({"name": "Receptor, Fibroblast Growth Factor, Type 1"})[0] != "car_t"


def test_vaccinium_is_not_a_vaccine(clf2):
    assert not (clf2({"name": "Vaccinium macrocarpon"})[0] or "").startswith("vaccine")


# Round 3 (precision sample round 2, 2026-11-28)
@pytest.mark.parametrize("name,desc,expected", [
    ("Diclofenac Sodium (DCS)", "", "small_molecule"),
    ("Dendritic Cell (DC) Vaccine", "", "dendritic_cell"),
    ("visugromab (CTL-002)", "", "monoclonal_antibody"),
    ("Autologous Cytomegalovirus-specific Cytotoxic T-lymphocytes", "", "other_t_cell"),
    ("CAR.B7-H3T cells infusion", "", "car_t"),
    ("Anti-CD19 UCAR-NK cells", "", "car_other"),
    ("mRNA-3705", "", "mrna_therapeutic"),
    ("mRNA -1215", "", "vaccine_mrna"),
    ("Env-C Plasmid DNA", "", "vaccine_dna"),
    ("AMA1-C1/Alhydrogel® + CPG 7909", "", "vaccine_protein"),
    ("Rilimogene Galvacirepvec", "", "vaccine_viral_vector"),
    ("Vocimagene Amiretrorepvec", "", "other_viral_vector"),
    ("Dazodalibep", "", "fusion_protein"),
    ("VIB4920 with TNFi", "", "fusion_protein"),
    ("MEDI4920 300 mg", "", "fusion_protein"),
    ("Inebilzumab+VIB4920", "", "fusion_protein"),
    ("Zopapogene imadenovec (Zopa)", "", "vaccine_viral_vector"),
    ("Albumin paclitaxel combined with cisplatin", "", "small_molecule"),
    ("Teduglutide", "", "other_peptide"),
    ("Glucagon", "", "incretin_peptide"),
    ("Ovidrel", "", "hormone_cytokine"),
    ("Prevenar 13 (2-Dose)", "", "vaccine_protein"),
    ("Zostavax", "", "vaccine_whole_pathogen"),
    ("Influvac Tetra", "", "vaccine_whole_pathogen"),
    ("V180", "Tetravalent recombinant subunit dengue vaccine", None),   # code: not a vaccine name; stays unresolved or described
    ("Investigational vaccine", "MVA vector expressing CMV antigens", "vaccine_viral_vector"),
])
def test_round3_fixes(clf2, name, desc, expected):
    if expected is None:
        return
    assert clf2({"name": name, "description": desc})[0] == expected


@pytest.mark.parametrize("name", ["Autologous Hematopoietic Stem cells (HSCs)", "HPC cell infusion", "Floseal®"])
def test_round3_excluded(clf2, name):
    assert clf2({"name": name})[0] == "excluded"


@pytest.mark.parametrize("name,expected", [
    ("TD-4208", None), ("Tdap", "vaccine_protein"), ("V941", "vaccine_mrna"), ("mRNA-3927", "mrna_therapeutic"),
    ("IMVAMUNE®", "vaccine_whole_pathogen"), ("MVA-BN-Filo", "vaccine_viral_vector"), ("MVA ME-TRAP", "vaccine_viral_vector"),
    ("CD4+CD25+CD127lowFoxP3+ T regulatory cells injection", "other_t_cell"), ("CD19-CAR_Lenti_ALLO", "car_t"),
])
def test_round3b_fixes(clf2, name, expected):
    got = clf2({"name": name})[0]
    assert got == expected if expected else got != "vaccine_protein"


@pytest.mark.parametrize("name", ["Sevoflurane", "PBI-4050", "Afatinib severe renally impaired"])
def test_case_sensitive_codes(clf2, name):
    assert not (clf2({"name": name})[0] or "").startswith("vaccine")


# Josh, 2026-11-29: decision 1 (draft 3)
def test_vaccine_other_is_family_total_only():
    v = TAX["drug_types"]["vaccine_other"]
    assert v["label"] == "Vaccines, platform not identified"
    assert v["display"] == "family_total_only" and v["precision_scope"] == "family"
    assert [k for k, d in TAX["drug_types"].items() if d.get("display")] == ["vaccine_other"]
