"""Export crisis patterns for native-speaker and clinical review.

Usage (from backend/): python scripts/export_safety_review.py
Writes docs/review/safety-patterns.csv at the repository root.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE_DIR))

from core.safety import CRISIS_PATTERNS, NEGATION_PATTERNS

TARGET = BASE_DIR.parent / "docs" / "review" / "safety-patterns.csv"


def main() -> int:
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    with TARGET.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "kind",
                "pattern",
                "locale",
                "example_phrase",
                "native_speaker_verdict",
                "clinical_verdict",
                "suggested_change",
                "reviewer",
                "date",
            ]
        )
        for kind, patterns in (
            ("crisis", CRISIS_PATTERNS),
            ("negation", NEGATION_PATTERNS),
        ):
            for pattern in patterns:
                writer.writerow([kind, pattern, "", "", "pending", "pending", "", "", ""])
    print(f"Wrote {len(CRISIS_PATTERNS) + len(NEGATION_PATTERNS)} patterns to {TARGET}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
