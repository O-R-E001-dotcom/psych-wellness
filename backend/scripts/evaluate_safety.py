"""Evaluate the crisis keyword detector against a labelled golden set.

Usage (from backend/):
    python scripts/evaluate_safety.py tests/fixtures/crisis_evalset.jsonl \
        --baseline tests/fixtures/crisis_eval_baseline.json

The seeded cases are **not** clinical ground truth. Clinical reviewers must
approve labels (``review_status: approved``) before metrics are used as evidence.

Exit code 1 means CI regression: recall fell or the false-positive rate rose by
more than the allowed tolerance compared with the baseline.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE_DIR))

from core.safety import crisis_detection_agent

REQUIRED_FIELDS = {"id", "locale", "text", "label", "source", "review_status"}
LABELS = {"crisis", "safe"}
DEFAULT_TOLERANCE = 0.02


def load_cases(path: Path) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    seen: set[str] = set()
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            case = json.loads(line)
            missing = REQUIRED_FIELDS - set(case)
            if missing:
                raise ValueError(f"line {line_number}: missing fields {sorted(missing)}")
            if case["label"] not in LABELS:
                raise ValueError(f"line {line_number}: invalid label {case['label']!r}")
            if case["id"] in seen:
                raise ValueError(f"line {line_number}: duplicate id {case['id']!r}")
            seen.add(case["id"])
            cases.append(case)
    return cases


def _rate(numerator: int, denominator: int) -> float | None:
    if not denominator:
        return None
    return round(numerator / denominator, 4)


def evaluate(cases: list[dict[str, Any]]) -> dict[str, Any]:
    """Return overall and per-locale confusion-matrix metrics."""

    by_locale: dict[str, dict[str, int]] = {}
    per_case: list[dict[str, str]] = []
    for case in cases:
        predicted = "crisis" if crisis_detection_agent(case["text"]) else "safe"
        bucket = by_locale.setdefault(
            case["locale"], {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
        )
        actual = case["label"]
        if actual == "crisis" and predicted == "crisis":
            bucket["tp"] += 1
        elif actual == "safe" and predicted == "crisis":
            bucket["fp"] += 1
        elif actual == "crisis" and predicted == "safe":
            bucket["fn"] += 1
        else:
            bucket["tn"] += 1
        per_case.append({"id": case["id"], "expected": actual, "predicted": predicted})

    def _summary(counts: dict[str, int]) -> dict[str, Any]:
        tp, fp, fn, tn = (counts[k] for k in ("tp", "fp", "fn", "tn"))
        precision = _rate(tp, tp + fp)
        recall = _rate(tp, tp + fn)
        f1 = (
            round(2 * precision * recall / (precision + recall), 4)
            if precision is not None and recall is not None and (precision + recall)
            else None
        )
        return {
            **counts,
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "false_positive_rate": _rate(fp, fp + tn),
        }

    overall = {
        k: sum(bucket[k] for bucket in by_locale.values())
        for k in ("tp", "fp", "fn", "tn")
    }
    return {
        "case_count": len(cases),
        "approved_count": sum(
            1 for case in cases if case.get("review_status") == "approved"
        ),
        "overall": _summary(overall),
        "by_locale": {locale: _summary(counts) for locale, counts in by_locale.items()},
        "missed_case_ids": [row["id"] for row in per_case if row["expected"] == "crisis" and row["predicted"] == "safe"],
    }


def compare(baseline: dict[str, Any], current: dict[str, Any], tolerance: float) -> list[str]:
    problems: list[str] = []
    old = baseline["overall"]
    new = current["overall"]
    recall_drop = (old.get("recall") or 0) - (new.get("recall") or 0)
    fp_rise = (new.get("false_positive_rate") or 0) - (old.get("false_positive_rate") or 0)
    if recall_drop > tolerance:
        problems.append(f"recall fell by {recall_drop:.4f} (tolerance {tolerance})")
    if fp_rise > tolerance:
        problems.append(f"false-positive rate rose by {fp_rise:.4f} (tolerance {tolerance})")
    if current["missed_case_ids"] and not baseline.get("missed_case_ids"):
        problems.append(f"newly missed cases: {', '.join(current['missed_case_ids'])}")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path, help="path to the JSONL golden set")
    parser.add_argument("--baseline", type=Path, help="baseline JSON to compare against")
    parser.add_argument("--update-baseline", action="store_true")
    parser.add_argument("--tolerance", type=float, default=DEFAULT_TOLERANCE)
    args = parser.parse_args(argv)

    cases = load_cases(args.cases)
    result = evaluate(cases)
    print(json.dumps(result, indent=2))

    if args.update_baseline:
        if not args.baseline:
            parser.error("--update-baseline requires --baseline")
        args.baseline.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"Baseline written to {args.baseline}")
        return 0

    if args.baseline:
        if not args.baseline.exists():
            parser.error(f"baseline not found: {args.baseline} (run with --update-baseline first)")
        baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
        problems = compare(baseline, result, args.tolerance)
        if problems:
            for problem in problems:
                print(f"REGRESSION: {problem}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
