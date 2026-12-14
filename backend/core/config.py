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


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _model_dir() -> Path:
    raw = os.getenv("EMOTION_MODEL_DIR")
    path = Path(raw).expanduser() if raw else BASE_DIR / "models" / "emotion"
    if not path.is_absolute():
        path = BASE_DIR / path
    return path


# --- Environment -----------------------------------------------------------
ENVIRONMENT = os.getenv("ENVIRONMENT", "development").strip().lower()
APP_ORIGIN = os.getenv("APP_ORIGIN", "http://localhost:5173").strip()

# --- Supabase --------------------------------------------------------------
SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip()
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY", "").strip()
# Backwards compatibility: older installs used SUPABASE_KEY for the service key.
SUPABASE_SERVICE_ROLE_KEY = (
    os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY") or ""
).strip()

# --- Gemini (primary provider) --------------------------------------------
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_CHAT_MODEL = os.getenv("GEMINI_CHAT_MODEL", "gemini-2.5-flash").strip()
GEMINI_SUMMARY_MODEL = os.getenv("GEMINI_SUMMARY_MODEL", "gemini-2.5-flash").strip()

# --- OpenAI (fallback provider) -------------------------------------------
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "").strip()

# --- Provider routing ------------------------------------------------------
LLM_PRIMARY_PROVIDER = os.getenv("LLM_PRIMARY_PROVIDER", "gemini").strip().lower()
LLM_FALLBACK_PROVIDER = os.getenv("LLM_FALLBACK_PROVIDER", "openai").strip().lower()
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "25"))

# --- Conversation memory ---------------------------------------------------
MEMORY_TOKEN_BUDGET = int(os.getenv("MEMORY_TOKEN_BUDGET", "1600"))
MEMORY_RECENT_TURNS = int(os.getenv("MEMORY_RECENT_TURNS", "8"))
MEMORY_SUMMARY_TRIGGER_TURNS = int(os.getenv("MEMORY_SUMMARY_TRIGGER_TURNS", "12"))

# --- Localisation ----------------------------------------------------------
DEFAULT_LOCALE = os.getenv("DEFAULT_LOCALE", "en-NG").strip()

# --- Admin -----------------------------------------------------------------
ADMIN_EMAILS = _csv("ADMIN_EMAILS", "")
CLINICIAN_EMAILS = _csv("CLINICIAN_EMAILS", "")

# --- Emotion model ---------------------------------------------------------
EMOTION_MODEL_ID = os.getenv(
    "EMOTION_MODEL_ID", "j-hartmann/emotion-english-distilroberta-base"
).strip()
EMOTION_MODEL_DIR = _model_dir()

# --- Server ----------------------------------------------------------------
CORS_ORIGINS = _csv(
    "CORS_ORIGINS", "http://localhost:5173,http://localhost:8080"
)
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "20"))
MAX_MESSAGE_CHARS = int(os.getenv("MAX_MESSAGE_CHARS", "2000"))
MAX_JOURNAL_CHARS = int(os.getenv("MAX_JOURNAL_CHARS", "5000"))

# --- Streaming and cost reporting -----------------------------------------
STREAMING_ENABLED = _bool("STREAMING_ENABLED", True)
INPUT_PRICE_PER_1K_USD = float(os.getenv("INPUT_PRICE_PER_1K_USD", "0.0001"))
OUTPUT_PRICE_PER_1K_USD = float(os.getenv("OUTPUT_PRICE_PER_1K_USD", "0.0004"))

# --- Observability and cost controls ---------------------------------------
# 0 disables the daily cap. Estimates use the prices above; they are reporting
# figures, not provider invoices.
GEMINI_DAILY_SPEND_USD = float(os.getenv("GEMINI_DAILY_SPEND_USD", "0"))
SPEND_ALERT_RATIO = float(os.getenv("SPEND_ALERT_RATIO", "0.8"))

# "memory" (default) is per-process; "redis" shares limits across instances.
RATE_LIMIT_BACKEND = os.getenv("RATE_LIMIT_BACKEND", "memory").strip().lower()
REDIS_URL = os.getenv("REDIS_URL", "").strip()


def missing_runtime_keys() -> list[str]:
    """Return required keys that are absent, for a clear startup warning."""

    required = {
        "SUPABASE_URL": SUPABASE_URL,
        "SUPABASE_ANON_KEY": SUPABASE_ANON_KEY,
        "SUPABASE_SERVICE_ROLE_KEY": SUPABASE_SERVICE_ROLE_KEY,
        "GEMINI_API_KEY": GEMINI_API_KEY,
    }
    return [name for name, value in required.items() if not value]


def production_guardrails() -> list[str]:
    """Return configuration that is unsafe for a production deployment."""

    if ENVIRONMENT not in {"production", "staging"}:
        return []
    problems: list[str] = []
    if not ADMIN_EMAILS:
        problems.append("ADMIN_EMAILS is empty: no one can review safety events")
    if any(origin.startswith("http://") and "localhost" not in origin for origin in CORS_ORIGINS):
        problems.append("CORS_ORIGINS contains a non-HTTPS origin in production")
    if LLM_PRIMARY_PROVIDER == LLM_FALLBACK_PROVIDER:
        problems.append("LLM fallback provider is the same as the primary")
    return problems
