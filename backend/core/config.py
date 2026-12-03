"""Central runtime configuration.

All environment access lives here so the rest of the codebase does not
scatter ``os.getenv`` calls around. Values are loaded from ``backend/.env``
when present; real deployments should inject them via the platform's secret
manager instead.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _csv(name: str, default: str) -> list[str]:
    raw = os.getenv(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


def _model_dir() -> Path:
    raw = os.getenv("EMOTION_MODEL_DIR")
    path = Path(raw).expanduser() if raw else BASE_DIR / "models" / "emotion"
    if not path.is_absolute():
        path = BASE_DIR / path
    return path


SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip()
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY", "").strip()
# Backwards compatibility: older installs used SUPABASE_KEY for the service key.
SUPABASE_SERVICE_ROLE_KEY = (
    os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY") or ""
).strip()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_CHAT_MODEL = os.getenv("GEMINI_CHAT_MODEL", "gemini-2.5-flash").strip()
GEMINI_SUMMARY_MODEL = os.getenv("GEMINI_SUMMARY_MODEL", "gemini-2.5-flash").strip()

EMOTION_MODEL_ID = os.getenv(
    "EMOTION_MODEL_ID", "j-hartmann/emotion-english-distilroberta-base"
).strip()
EMOTION_MODEL_DIR = _model_dir()

CORS_ORIGINS = _csv(
    "CORS_ORIGINS", "http://localhost:5173,http://localhost:8080"
)
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "20"))
MAX_MESSAGE_CHARS = int(os.getenv("MAX_MESSAGE_CHARS", "2000"))
MAX_JOURNAL_CHARS = int(os.getenv("MAX_JOURNAL_CHARS", "5000"))


def missing_runtime_keys() -> list[str]:
    """Return required keys that are absent, for a clear startup warning."""

    required = {
        "SUPABASE_URL": SUPABASE_URL,
        "SUPABASE_ANON_KEY": SUPABASE_ANON_KEY,
        "SUPABASE_SERVICE_ROLE_KEY": SUPABASE_SERVICE_ROLE_KEY,
        "GEMINI_API_KEY": GEMINI_API_KEY,
    }
    return [name for name, value in required.items() if not value]
