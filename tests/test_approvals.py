"""FDA approvals layer (2026-11-29): product names type correctly, and novel counts track FDA's own."""
import pandas as pd
import pytest

from transform.approvals import CACHE, SUFFIX, ingredient_key
from transform.classify import Classifier


@pytest.fixture(scope="module")
def clf():
    return Classifier(chembl={})


@pytest.mark.parametrize("name,brand,expected", [
    ("tisagenlecleucel", "Kymriah", "car_t"),
    ("onasemnogene abeparvovec-xioi", "Zolgensma", "aav"),
    ("pivekimab sunirine-pvzy", "Decnupaz", "adc"),
    ("COVID-19 Vaccine, mRNA", "Comirnaty", "vaccine_mrna"),
    ("Influenza Vaccine", "Flublok", "vaccine_protein"),
    ("Chikungunya Vaccine, Live", "IXCHIQ", "vaccine_whole_pathogen"),
    ("Adenovirus Type 4 and Type 7 Vaccine, Live, Oral", "", "vaccine_whole_pathogen"),
    ("Ebola Zaire Vaccine, Live", "Ervebo", "vaccine_viral_vector"),
    ("Antihemophilic Factor (Recombinant)", "Novoeight", "hormone_cytokine"),
    ("Fibrinogen (Human)", "Fibryga", "polyclonal_plasma"),
    ("Rabies Immune Globulin (Human)", "Kedrab", "polyclonal_plasma"),
    ("C1 Esterase Inhibitor (Recombinant)", "Ruconest", "hormone_cytokine"),
    ("DEFIBROTIDE SODIUM", "DEFITELIO", "other_oligo"),
    ("ICOTROKINRA HYDROCHLORIDE", "ICOTYDE", "other_peptide"),
    ("denileukin diftitox-cxdl", "Lymphir", "fusion_protein"),
    ("STRONTIUM CHLORIDE SR-89", "METASTRON", "radiopharmaceutical"),
    ("Prademagene zamikeracel", "zevaskyn", "other_cell"),
])
def test_product_types(clf, name, brand, expected):
    assert clf({"name": SUFFIX.sub("", name), "otherNames": [brand] if brand else []})[0] == expected


@pytest.mark.parametrize("name", ["GADOQUATRANE", "IOMEPROL", "HPC, Cord Blood", "Hematopoietic Progenitor Cells, Cord (HPC-C)",
                                  "Coccidioides immitis Spherule-Derived Skin Test Antigen", "acellular tissue engineered vessel"])
def test_product_excluded(clf, name):
    assert clf({"name": name})[0] == "excluded"


def test_ingredient_key_merges_formulations():
    assert ingredient_key("nivolumab and hyaluronidase-nvhy") == ingredient_key("nivolumab")
    assert ingredient_key("ranibizumab-nuna") == ingredient_key("ranibizumab")


def test_cder_novel_counts_track_fda():
    p = CACHE / "approvals.parquet"
    if not p.exists():
        pytest.skip("run transform.approvals first")
    a = pd.read_parquet(p)
    c = a[(a.center == "CDER") & (a.kind == "novel")]
    published = {2018: 59, 2019: 48, 2020: 53, 2021: 50, 2022: 37, 2023: 55, 2024: 50}   # FDA Novel Drug Approvals pages
    for y, n in published.items():
        assert abs(int((c.year == y).sum()) - n) <= 3, y


def test_every_recent_approval_is_typed():
    p = CACHE / "approvals.parquet"
    if not p.exists():
        pytest.skip("run transform.approvals first")
    a = pd.read_parquet(p)
    assert a[(a.year >= 2010) & a.drug_type.isna()].empty


def test_distinct_cber_products_are_each_novel():
    p = CACHE / "approvals.parquet"
    if not p.exists():
        pytest.skip("run transform.approvals first")
    a = pd.read_parquet(p)
    for brand in ("Comirnaty", "Spikevax", "Prevnar 20", "Novoeight"):
        assert (a[a.brand.str.contains(brand, regex=False)].kind == "novel").any(), brand
