"""Molecular targets: FDA names reach ChEMBL's spelling, the page label is the gene symbol, and a drug with no
target-bearing mechanism gets no cell rather than a guess."""
import json

from ingest import chembl_targets as ct
from transform import panel


def test_name_variants():
    assert ct.variants("enfortumab vedotin-ejfv") == ["enfortumab vedotin-ejfv", "enfortumab vedotin"]
    assert ct.variants("ROLAPITANT HYDROCHLORIDE") == ["ROLAPITANT HYDROCHLORIDE", "ROLAPITANT"]
    assert ct.variants("LUTETIUM LU-177 VIPIVOTIDE TETRAXETAN")[-1] == "LUTETIUM LU 177 VIPIVOTIDE TETRAXETAN"
    assert ct.variants("AXITINIB") == ["AXITINIB"]
    assert ct.parts("GLECAPREVIR; PIBRENTASVIR") == ["GLECAPREVIR", "PIBRENTASVIR"]


def test_a_failed_lookup_is_asked_again(monkeypatch):
    def boom(_):
        raise RuntimeError("ChEMBL down")
    monkeypatch.setattr(ct, "_lookup", boom)
    assert ct.lookup("AXITINIB") == ("AXITINIB", None)


def _cache(tmp_path, monkeypatch, ingredients, targets):
    (tmp_path / "chembl_targets.json").write_text(json.dumps({"ingredients": ingredients, "targets": targets}))
    monkeypatch.setattr(panel, "CACHE", tmp_path)
    return panel.target_index()


def rec(status, *parts):
    return {"status": status, "checked": "2026-12-04",
            "parts": [{"name": n, "status": status, "chembl_id": cid, "mechanisms": ms} for n, cid, ms in parts]}


def test_target_labels(tmp_path, monkeypatch):
    targets = {
        "T1": {"name": "Proprotein convertase subtilisin/kexin type 9", "type": "SINGLE PROTEIN", "genes": ["PCSK9"]},
        "T2": {"name": "Integrin alpha-4/beta-7", "type": "PROTEIN COMPLEX", "genes": ["ITGA4", "ITGB7"]},
        "T3": {"name": "GABA-A receptor; anion channel", "type": "PROTEIN COMPLEX GROUP",
               "genes": ["GABRA1", "GABRA2", "GABRB1", "GABRG2"]},
    }
    m = lambda t, moa: {"action": "INHIBITOR", "moa": moa, "target": t}  # noqa: E731
    idx = _cache(tmp_path, monkeypatch, {
        "A": rec("resolved", ("A", "CHEMBL1", [m("T1", "PCSK9 inhibitor")])),
        "B": rec("resolved", ("B", "CHEMBL2", [m("T2", "a4b7 inhibitor")])),
        "C": rec("resolved", ("C", "CHEMBL3", [m("T3", "GABA-A PAM")])),
        "D": rec("resolved", ("D", "CHEMBL4", [{"action": None, "moa": "Unknown", "target": None}])),
        "E": rec("not_found", ("E", None, [])),
        "F; G": rec("resolved", ("F", "CHEMBL6", [m("T1", "x")]), ("G", "CHEMBL7", [m("T2", "y")])),
    }, targets)
    assert idx["A"]["short"] == "PCSK9" and idx["A"]["moa"] == "PCSK9 inhibitor"
    assert idx["A"]["url"].endswith("/CHEMBL1/")
    assert idx["B"]["short"] == "ITGA4/ITGB7"
    assert idx["C"]["short"] == "GABA-A receptor; anion channel"
    assert "D" not in idx and "E" not in idx
    assert idx["F; G"]["short"] == "PCSK9, ITGA4/ITGB7"
