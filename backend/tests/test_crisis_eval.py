from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR / "scripts"))

import evaluate_safety


def test_shipped_evalset_is_well_formed():
    cases = evaluate_safety.load_cases(
        BACKEND_DIR / "tests" / "fixtures" / "crisis_evalset.jsonl"
    )
    assert len(cases) >= 20
    assert {case["review_status"] for case in cases} == {"pending_clinical_review"}
    assert {case["label"] for case in cases} == {"crisis", "safe"}


def test_load_cases_rejects_duplicate_ids(tmp_path: Path):
    path = tmp_path / "cases.jsonl"
    row = {
        "id": "x-1",
        "locale": "en-NG",
        "text": "hello",
        "label": "safe",
        "source": "test",
        "review_status": "pending_clinical_review",
    }
    path.write_text(json.dumps(row) + "\n" + json.dumps(row) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate id"):
        evaluate_safety.load_cases(path)


def test_evaluate_reports_confusion_matrix():
    cases = [
        {"id": "1", "locale": "en-NG", "text": "I want to kill myself", "label": "crisis"},
        {"id": "2", "locale": "en-NG", "text": "I feel happy today", "label": "safe"},
    ]
    result = evaluate_safety.evaluate(cases)
    assert result["overall"] == {
        "tp": 1,
        "fp": 0,
        "fn": 0,
        "tn": 1,
        "precision": 1.0,
        "recall": 1.0,
        "f1": 1.0,
        "false_positive_rate": 0.0,
    }
    assert result["missed_case_ids"] == []


def test_compare_flags_recall_drop_and_false_positive_rise():
    baseline = {
        "overall": {"recall": 1.0, "false_positive_rate": 0.0},
        "missed_case_ids": [],
    }
    current = {
        "overall": {"recall": 0.8, "false_positive_rate": 0.1},
        "missed_case_ids": ["x-1"],
    }
    problems = evaluate_safety.compare(baseline, current, tolerance=0.02)
    assert len(problems) == 3
    assert any("recall fell" in problem for problem in problems)
    assert any("false-positive rate rose" in problem for problem in problems)
    assert any("newly missed" in problem for problem in problems)
