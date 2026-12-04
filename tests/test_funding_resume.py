"""The RePORTER resume record counts only for the snapshot it was written for.

On 2026-12-04 the monthly refresh restored the 11-30 record, skipped every (term, fiscal year) pair and
wrote an empty snapshot, which transform.funding then failed on.
"""
import json
from datetime import date

import ingest.funding as f


def fake_search(term, fy, session):
    return [{"appl_id": 1, "fiscal_year": fy, "award_amount": 10}], 1


def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(f, "OUT", tmp_path / "raw")
    monkeypatch.setattr(f, "PROGRESS", tmp_path / "progress.json")
    monkeypatch.setattr(f, "terms", lambda: {"aav": ["adeno-associated virus"]})
    monkeypatch.setattr(f, "search", fake_search)
    monkeypatch.setattr(f, "PAUSE", 0)


def test_an_earlier_snapshots_record_does_not_skip_a_new_run(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch)
    f.PROGRESS.write_text(json.dumps({"file": "2026-11-30.jsonl", "done": ["adeno-associated virus|2025"]}))
    path = f.run([2025])
    assert path.read_text().strip(), "the new snapshot was left empty"


def test_the_old_list_format_does_not_skip_either(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch)
    f.PROGRESS.write_text(json.dumps(["adeno-associated virus|2025"]))
    assert f.run([2025]).read_text().strip()


def test_a_run_that_stopped_partway_resumes_the_same_snapshot(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch)
    f.OUT.mkdir()
    path = f.OUT / f"{date.today().isoformat()}.jsonl"
    path.write_text(json.dumps({"drug_type": "aav", "appl_id": 1, "fy": 2025, "amount": 10,
                                "terms": ["adeno-associated virus"]}) + "\n")
    f.PROGRESS.write_text(json.dumps({"file": path.name, "done": ["adeno-associated virus|2025"]}))
    calls = []
    monkeypatch.setattr(f, "search", lambda *a: calls.append(a) or fake_search(*a))
    f.run([2025])
    assert not calls, "a finished pair was fetched again"
