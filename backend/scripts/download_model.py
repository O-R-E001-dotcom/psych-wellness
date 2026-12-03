"""Download the local emotion model into backend/models/emotion.

Usage:
    python scripts/download_model.py

Set EMOTION_MODEL_ID and EMOTION_MODEL_REVISION to pin a specific model
version for reproducible builds.
"""

from __future__ import annotations

import os
from pathlib import Path

from huggingface_hub import snapshot_download

BASE_DIR = Path(__file__).resolve().parents[1]
TARGET = Path(os.getenv("EMOTION_MODEL_DIR", BASE_DIR / "models" / "emotion"))
REPO_ID = os.getenv(
    "EMOTION_MODEL_ID", "j-hartmann/emotion-english-distilroberta-base"
)
REVISION = os.getenv("EMOTION_MODEL_REVISION", "main")


def main() -> None:
    TARGET.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {REPO_ID}@{REVISION} -> {TARGET}")
    snapshot_download(
        repo_id=REPO_ID,
        revision=REVISION,
        local_dir=str(TARGET),
    )
    print("Done.")


if __name__ == "__main__":
    main()
