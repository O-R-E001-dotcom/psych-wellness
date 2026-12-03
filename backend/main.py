"""SoulSync AI FastAPI application.

Security model:
* Every user endpoint requires a Supabase JWT.
* User data access goes through a user-scoped Supabase client so RLS applies.
* The service-role client is only used to validate tokens and delete accounts.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Literal

import uvicorn
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from core.agents import generate_weekly_summary, process_hybrid_ai
from core.config import (
    CORS_ORIGINS,
    EMOTION_MODEL_DIR,
    HOST,
    MAX_JOURNAL_CHARS,
    MAX_MESSAGE_CHARS,
    PORT,
    RATE_LIMIT_PER_MINUTE,
    missing_runtime_keys,
)
from core.database import (
    get_admin_client,
    get_user_client,
    record_safety_event,
    save_chat_to_db,
    save_feedback,
)
from core.rate_limit import InMemoryRateLimiter
from core.safety import crisis_detection_agent, get_emergency_resources

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("soulsync")

@asynccontextmanager
async def lifespan(_app: FastAPI):
    missing = missing_runtime_keys()
    if missing:
        logger.warning("Missing runtime configuration: %s", ", ".join(missing))
    if not EMOTION_MODEL_DIR.exists():
        logger.warning("Emotion model directory missing: %s", EMOTION_MODEL_DIR)
    yield


app = FastAPI(title="SoulSync AI", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

bearer_scheme = HTTPBearer(auto_error=False)
rate_limiter = InMemoryRateLimiter(RATE_LIMIT_PER_MINUTE)


class ChatPayload(BaseModel):
    message: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)


class JournalEntry(BaseModel):
    entry: str = Field(min_length=1, max_length=MAX_JOURNAL_CHARS)
    mood_score: int = Field(ge=1, le=10)


class ConsentPayload(BaseModel):
    version: str = Field(min_length=1, max_length=50)
    method: str = Field(default="web", max_length=50)


class FeedbackPayload(BaseModel):
    chat_id: str | None = None
    rating: Literal[-1, 1]
    reason: str | None = Field(default=None, max_length=1000)


class AuthUser(BaseModel):
    id: str
    token: str


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AuthUser:
    """Validate the Supabase JWT and return the caller identity."""

    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=401, detail="Missing Authorization header")

    token = credentials.credentials
    try:
        user_response = get_admin_client().auth.get_user(token)
        user = getattr(user_response, "user", None)
        if not user or not getattr(user, "id", None):
            raise HTTPException(status_code=401, detail="Invalid token")
        return AuthUser(id=user.id, token=token)
    except HTTPException:
        raise
    except Exception:  # noqa: BLE001 - Supabase/HTTP errors must all map to 401
        logger.warning("JWT validation failed")
        raise HTTPException(status_code=401, detail="Invalid or expired token")


def _recent_history(user: AuthUser, limit: int = 10) -> list[dict]:
    try:
        response = (
            get_user_client(user.token)
            .table("chat_history")
            .select("user_message, ai_response, created_at")
            .eq("user_id", user.id)
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        return list(reversed(response.data or []))
    except Exception:
        logger.exception("Could not load recent chat history for user_id=%s", user.id)
        return []


@app.get("/")
async def root() -> dict:
    return {"service": "SoulSync AI", "version": app.version}


@app.get("/health")
async def health_check() -> dict:
    return {"status": "ok", "timestamp": datetime.now(UTC).isoformat()}


@app.get("/ready")
async def readiness_check() -> dict:
    if not EMOTION_MODEL_DIR.exists():
        raise HTTPException(
            status_code=503, detail="Emotion model is not available on this instance"
        )
    try:
        get_admin_client()
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Database client unavailable") from exc
    return {"status": "ready"}


@app.post("/chat")
@app.post("/api/v1/chat")
async def handle_chat(
    payload: ChatPayload,
    background_tasks: BackgroundTasks,
    user: AuthUser = Depends(get_current_user),
) -> dict:
    """Safety check -> hybrid AI -> background persistence."""

    if not payload.message.strip():
        raise HTTPException(status_code=422, detail="Message cannot be empty")
    rate_limiter.check(user.id)

    if crisis_detection_agent(payload.message):
        resources = get_emergency_resources()
        background_tasks.add_task(
            record_safety_event,
            user.id,
            "high",
            "keyword",
            "emergency_resources_returned",
            payload.message,
            user.token,
        )
        return {
            "reply": resources["message"],
            "emotion": "crisis",
            "is_emergency": True,
            "resources": resources["contacts"],
        }

    ai_result = await process_hybrid_ai(
        payload.message, history=_recent_history(user)
    )

    background_tasks.add_task(
        save_chat_to_db,
        user.id,
        payload.message,
        ai_result["reply"],
        ai_result["emotion_label"],
        ai_result.get("confidence"),
        ai_result.get("model"),
        user.token,
    )

    return {
        "reply": ai_result["reply"],
        "emotion": ai_result["emotion_label"],
        "confidence": ai_result.get("confidence"),
        "is_emergency": False,
    }


@app.get("/chat/history")
@app.get("/api/v1/chat/history")
async def get_chat_history(
    limit: int = Query(default=50, ge=1, le=200),
    user: AuthUser = Depends(get_current_user),
) -> dict:
    try:
        response = (
            get_user_client(user.token)
            .table("chat_history")
            .select("id, user_message, ai_response, emotion, created_at")
            .eq("user_id", user.id)
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        return {"history": list(reversed(response.data or []))}
    except Exception:
        logger.exception("Failed to fetch chat history for user_id=%s", user.id)
        raise HTTPException(status_code=500, detail="Could not load chat history")


@app.post("/api/v1/journal")
@app.post("/journal")
async def add_journal_entry(
    entry: JournalEntry, user: AuthUser = Depends(get_current_user)
) -> dict:
    if not entry.entry.strip():
        raise HTTPException(status_code=422, detail="Journal entry cannot be empty")

    try:
        entry_date = datetime.now(UTC).date().isoformat()
        data = {
            "user_id": user.id,
            "entry": entry.entry,
            "mood_score": entry.mood_score,
            "entry_date": entry_date,
        }
        result = (
            get_user_client(user.token)
            .table("gratitude_journal")
            .upsert(data, on_conflict="user_id,entry_date")
            .execute()
        )
        return {"status": "success", "data": result.data}
    except Exception:
        logger.exception("Failed to save journal entry for user_id=%s", user.id)
        raise HTTPException(status_code=500, detail="Could not save journal entry")


@app.get("/journal/summary")
@app.get("/api/v1/journal/summary")
async def get_weekly_insights(user: AuthUser = Depends(get_current_user)) -> dict:
    try:
        seven_days_ago = (
            datetime.now(UTC).date() - timedelta(days=7)
        ).isoformat()
        response = (
            get_user_client(user.token)
            .table("gratitude_journal")
            .select("entry, mood_score, entry_date")
            .eq("user_id", user.id)
            .gte("entry_date", seven_days_ago)
            .execute()
        )
        if not response.data:
            return {"summary": "You haven't written anything this week yet. Start small!"}
        summary = await generate_weekly_summary(response.data)
        return {"summary": summary}
    except Exception:
        logger.exception("Failed to generate weekly summary for user_id=%s", user.id)
        raise HTTPException(status_code=500, detail="Could not generate weekly summary")


@app.post("/api/v1/consent")
async def record_consent(
    payload: ConsentPayload, user: AuthUser = Depends(get_current_user)
) -> dict:
    try:
        (
            get_user_client(user.token)
            .table("consents")
            .insert(
                {
                    "user_id": user.id,
                    "version": payload.version,
                    "method": payload.method,
                }
            )
            .execute()
        )
        return {"status": "recorded"}
    except Exception:
        logger.exception("Failed to record consent for user_id=%s", user.id)
        raise HTTPException(status_code=500, detail="Could not record consent")


@app.post("/api/v1/feedback")
async def submit_feedback(
    payload: FeedbackPayload,
    background_tasks: BackgroundTasks,
    user: AuthUser = Depends(get_current_user),
) -> dict:
    background_tasks.add_task(
        save_feedback,
        user.id,
        payload.rating,
        payload.chat_id,
        payload.reason,
        user.token,
    )
    return {"status": "accepted"}


@app.get("/api/v1/account/export")
async def export_account(user: AuthUser = Depends(get_current_user)) -> dict:
    try:
        client = get_user_client(user.token)
        chats = (
            client.table("chat_history")
            .select("*")
            .eq("user_id", user.id)
            .execute()
            .data
            or []
        )
        journal = (
            client.table("gratitude_journal")
            .select("*")
            .eq("user_id", user.id)
            .execute()
            .data
            or []
        )
        return {
            "user_id": user.id,
            "exported_at": datetime.now(UTC).isoformat(),
            "chat_history": chats,
            "gratitude_journal": journal,
        }
    except Exception:
        logger.exception("Failed to export account data for user_id=%s", user.id)
        raise HTTPException(status_code=500, detail="Could not export account data")


@app.delete("/api/v1/account")
async def delete_account(user: AuthUser = Depends(get_current_user)) -> dict:
    """Delete the auth user; database rows cascade via foreign keys."""

    try:
        get_admin_client().auth.admin.delete_user(user.id)
        return {"status": "deleted"}
    except Exception:
        logger.exception("Failed to delete account for user_id=%s", user.id)
        raise HTTPException(status_code=500, detail="Could not delete account")


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s", request.url.path)
    return JSONResponse(status_code=500, content={"error": "Internal server error"})


if __name__ == "__main__":
    uvicorn.run("main:app", host=HOST, port=PORT)
