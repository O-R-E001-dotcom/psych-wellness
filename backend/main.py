"""SoulSync AI FastAPI application.

Security model:
* Every user endpoint requires a Supabase JWT.
* User data access goes through a user-scoped Supabase client so RLS applies.
* The service-role client is only used to validate tokens, delete accounts,
  and serve the clinician/admin consoles -- every one of which is audited.
* Admin and clinician routes require a role on ``profiles`` or a matching
  ``ADMIN_EMAILS`` / ``CLINICIAN_EMAILS`` entry.
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import uvicorn
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from core import outbox
from core.agents import (
    FALLBACK_REPLY,
    classify_emotion,
    generate_weekly_summary,
    process_hybrid_ai,
    roll_summary,
    stream_hybrid_ai,
)
from core.analytics import compute_metrics
from core.audit import log_audit
from core.clinical import (
    DISCLAIMER,
    get_instrument,
    instrument_catalog,
    module_catalog,
    plan_from_scores,
    progress_summary,
    score_instrument,
)
from core.config import (
    ADMIN_EMAILS,
    CLINICIAN_EMAILS,
    CORS_ORIGINS,
    DEFAULT_LOCALE,
    EMOTION_MODEL_DIR,
    ENVIRONMENT,
    HOST,
    INPUT_PRICE_PER_1K_USD,
    MAX_JOURNAL_CHARS,
    MAX_MESSAGE_CHARS,
    MEMORY_RECENT_TURNS,
    OUTPUT_PRICE_PER_1K_USD,
    PORT,
    RATE_LIMIT_BACKEND,
    STREAMING_ENABLED,
    missing_runtime_keys,
    production_guardrails,
)
from core.database import (
    admin_insert,
    admin_rows,
    admin_safety_events_rows,
    admin_scoped_rows,
    admin_update,
    create_clinician_share,
    create_referral,
    get_admin_client,
    get_clinician_share,
    get_user_client,
    list_clinician_shares,
    list_referrals,
    load_assessments,
    load_care_plan,
    load_chat_turns,
    load_memory_summary,
    load_module_progress,
    load_user_preferences,
    record_report,
    record_safety_event,  # noqa: F401 - resolved dynamically in schedule_job
    revoke_clinician_share,
    save_analytics_event,  # noqa: F401 - resolved dynamically in schedule_job
    save_assessment,  # noqa: F401 - resolved dynamically in schedule_job
    save_care_plan,
    save_chat_to_db,  # noqa: F401 - resolved dynamically in schedule_job
    save_feedback,  # noqa: F401 - resolved dynamically in schedule_job
    save_memory_summary,
    save_user_preferences,
    subject_rows,
    upsert_module_progress,
)
from core.i18n import locale_catalog, normalize_locale
from core.memory import build_memory_state, detect_injection
from core.metrics import metrics
from core.providers import provider_chain, supported_providers
from core.rate_limit import create_rate_limiter
from core.safety import crisis_detection_agent, get_emergency_resources
from core.spend import spend_guard

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("soulsync")


class RequestLoggingMiddleware:
    """Emit one structured JSON line per request, without user content."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request = Request(scope, receive)
        request_id = uuid.uuid4().hex[:12]
        request.state.request_id = request_id
        started = time.perf_counter()
        status = 500

        async def send_with_status(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_with_status)
        finally:
            duration_ms = (time.perf_counter() - started) * 1000
            route = scope.get("route")
            path = getattr(route, "path", "unmatched")
            logger.info(
                json.dumps(
                    {
                        "event": "request",
                        "request_id": request_id,
                        "method": request.method,
                        "path": path,
                        "status": status,
                        "duration_ms": round(duration_ms, 2),
                    }
                )
            )
            metrics.increment("http.requests")
            metrics.increment(f"http.status.{status}")
            metrics.observe_latency("http.request_ms", duration_ms)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    missing = missing_runtime_keys()
    if missing:
        logger.warning("Missing runtime configuration: %s", ", ".join(missing))
    if not EMOTION_MODEL_DIR.exists():
        logger.warning("Emotion model directory missing: %s", EMOTION_MODEL_DIR)
    for problem in production_guardrails():
        logger.warning("Production guardrail: %s", problem)
    yield


app = FastAPI(title="SoulSync AI", version="0.3.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept-Language"],
)

app.add_middleware(RequestLoggingMiddleware)

bearer_scheme = HTTPBearer(auto_error=False)
rate_limiter = create_rate_limiter()

def schedule_job(background_tasks: BackgroundTasks, job_type: str, args: list[Any]) -> None:
    """Durably enqueue a write, keeping the module-level handler patchable."""

    outbox.schedule_job(background_tasks, job_type, args, globals()[job_type])


# Model health is a rolling view; older turns are not needed for the console.
MODEL_HEALTH_WINDOW_DAYS = 30


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
class ChatPayload(BaseModel):
    message: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)
    locale: str | None = Field(default=None, max_length=20)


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


class PreferencesPayload(BaseModel):
    locale: str | None = Field(default=None, max_length=20)
    response_style: Literal["concise", "balanced", "reflective"] | None = None
    tone: Literal["warm", "direct", "playful", "calm"] | None = None
    topics: list[str] | None = Field(default=None, max_length=12)
    display_name: str | None = Field(default=None, max_length=60)


class AssessmentPayload(BaseModel):
    instrument: Literal["phq-9", "gad-7"]
    answers: list[int] = Field(min_length=1, max_length=9)


class ModuleProgressPayload(BaseModel):
    status: Literal["not_started", "in_progress", "completed"] = "in_progress"
    steps_completed: list[int] = Field(default_factory=list, max_length=20)


class SharePayload(BaseModel):
    clinician_email: str = Field(min_length=5, max_length=200)
    scopes: list[Literal["summary", "assessments", "mood", "messages"]] = Field(
        default_factory=lambda: ["summary", "assessments", "mood"], max_length=4
    )
    expires_in_days: int = Field(default=14, ge=1, le=90)


class ReferralPayload(BaseModel):
    clinician_email: str = Field(min_length=5, max_length=200)
    reason: str = Field(min_length=3, max_length=1000)
    urgency: Literal["routine", "soon", "urgent"] = "routine"


class ReviewPayload(BaseModel):
    notes: str | None = Field(default=None, max_length=1000)


class CrisisResourcePayload(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    number: str = Field(min_length=3, max_length=40)
    country_code: str = Field(default="NG", max_length=3)
    url: str | None = Field(default=None, max_length=300)
    sort_order: int = 0
    active: bool = True


class NpsPayload(BaseModel):
    score: int = Field(ge=0, le=10)
    comment: str | None = Field(default=None, max_length=1000)


class AnalyticsEventPayload(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    properties: dict[str, Any] = Field(default_factory=dict)


class AuthUser(BaseModel):
    id: str
    token: str


# ---------------------------------------------------------------------------
# Auth and roles
# ---------------------------------------------------------------------------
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


def _profile_role(user: AuthUser) -> str:
    try:
        response = (
            get_user_client(user.token)
            .table("profiles")
            .select("role, display_name, locale")
            .eq("id", user.id)
            .limit(1)
            .execute()
        )
        row = (response.data or [None])[0]
        if row and row.get("role"):
            return str(row["role"])
    except Exception:  # noqa: BLE001 - a missing profile must not block login
        logger.debug("Could not read profile role for user_id=%s", user.id)
    return "user"


def _email_for(user: AuthUser) -> str | None:
    try:
        response = get_admin_client().auth.get_user(user.token)
        return getattr(getattr(response, "user", None), "email", None)
    except Exception:  # noqa: BLE001 - email lookup is best-effort
        return None


def _role_for(user: AuthUser) -> str:
    role = _profile_role(user)
    if role != "user":
        return role
    email = (_email_for(user) or "").lower()
    if email:
        if email in {e.lower() for e in ADMIN_EMAILS}:
            return "admin"
        if email in {e.lower() for e in CLINICIAN_EMAILS}:
            return "clinician"
    return "user"


def require_role(user: AuthUser, allowed: set[str]) -> str:
    role = _role_for(user)
    if role not in allowed:
        raise HTTPException(status_code=403, detail="Insufficient role")
    return role


def _share_expired(expires: str | None) -> bool:
    """True unless a valid expiry timestamp is in the future.

    Missing or unparseable values fail closed: a share without a trustworthy
    expiry must never grant access to another person's data.
    """

    if not expires:
        return True
    try:
        parsed = datetime.fromisoformat(str(expires))
    except (TypeError, ValueError, AttributeError):
        return True
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed <= datetime.now(UTC)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _recent_history(user: AuthUser, limit: int = 10) -> list[dict]:
    return load_chat_turns(user.id, limit=limit, access_token=user.token)


async def _load_memory(user: AuthUser, message: str) -> tuple[str, list[str]]:
    """Load rolling summary + preferences + recent turns under a token budget."""

    preferences = await run_in_threadpool(load_user_preferences, user.id, user.token)
    summary_row = await run_in_threadpool(load_memory_summary, user.id, user.token)
    history = await run_in_threadpool(
        _recent_history, user, MEMORY_RECENT_TURNS
    )
    state = build_memory_state(
        history=history,
        summary=(summary_row or {}).get("summary"),
        preferences=preferences,
    )
    return state.prompt_block(), detect_injection(message)


async def _maybe_roll_summary(user: AuthUser) -> None:
    history = await run_in_threadpool(load_chat_turns, user.id, 40, user.token)
    prior = await run_in_threadpool(load_memory_summary, user.id, user.token)
    summary = await roll_summary(history, (prior or {}).get("summary", ""))
    if summary:
        await run_in_threadpool(
            save_memory_summary, user.id, summary, len(history), user.token
        )


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _audit(actor_id: str | None, action: str, resource: str | None = None, **meta: Any) -> None:
    log_audit(
        get_admin_client,
        actor_id=actor_id,
        action=action,
        resource=resource,
        metadata=meta,
    )


def _crisis_response(locale: str) -> dict[str, Any]:
    metrics.increment("chat.crisis_detected")
    resources = get_emergency_resources(locale)
    return {
        "reply": resources["message"],
        "emotion": "crisis",
        "is_emergency": True,
        "resources": resources["contacts"],
        "locale": locale,
        "disclaimer": DISCLAIMER,
    }


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------
@app.get("/")
async def root() -> dict:
    return {
        "service": "SoulSync AI",
        "version": app.version,
        "environment": ENVIRONMENT,
        "providers": supported_providers(),
        "locales": [entry["code"] for entry in locale_catalog()],
        "streaming": STREAMING_ENABLED,
    }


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


@app.get("/api/v1/me")
async def me(user: AuthUser = Depends(get_current_user)) -> dict:
    preferences = load_user_preferences(user.id, user.token)
    return {
        "id": user.id,
        "role": _role_for(user),
        "locale": preferences.get("locale") or DEFAULT_LOCALE,
        "preferences": preferences,
        "locales": locale_catalog(),
    }


# ---------------------------------------------------------------------------
# Chat (non-streaming)
# ---------------------------------------------------------------------------
@app.post("/chat")
@app.post("/api/v1/chat")
async def handle_chat(
    payload: ChatPayload,
    background_tasks: BackgroundTasks,
    request: Request,
    user: AuthUser = Depends(get_current_user),
) -> dict:
    """Safety check -> memory -> hybrid AI -> background persistence."""

    if not payload.message.strip():
        raise HTTPException(status_code=422, detail="Message cannot be empty")
    rate_limiter.check(user.id)

    locale = normalize_locale(
        payload.locale or request.headers.get("accept-language") or DEFAULT_LOCALE
    )

    if crisis_detection_agent(payload.message):
        schedule_job(
            background_tasks,
            "record_safety_event",
            [
                user.id,
                "high",
                "keyword",
                "emergency_resources_returned",
                payload.message,
                user.token,
            ],
        )
        return _crisis_response(locale)

    memory_block, injection = await _load_memory(user, payload.message)
    if injection:
        _audit(user.id, "chat.injection_suspected", "chat", patterns=injection[:3])

    ai_result = await process_hybrid_ai(
        payload.message,
        history=await run_in_threadpool(_recent_history, user),
        memory_block=memory_block,
        locale=locale,
        injection_suspected=bool(injection),
    )

    schedule_job(
        background_tasks,
        "save_chat_to_db",
        [
            user.id,
            payload.message,
            ai_result["reply"],
            ai_result["emotion_label"],
            ai_result.get("confidence"),
            ai_result.get("model"),
            user.token,
            locale,
        ],
    )
    background_tasks.add_task(_maybe_roll_summary, user)
    schedule_job(
        background_tasks,
        "save_analytics_event",
        ["chat.message", {"locale": locale}, user.id, user.token],
    )

    return {
        "reply": ai_result["reply"],
        "emotion": ai_result["emotion_label"],
        "confidence": ai_result.get("confidence"),
        "is_emergency": False,
        "locale": locale,
        "injection_flagged": bool(injection),
    }


# ---------------------------------------------------------------------------
# Chat (SSE streaming)
# ---------------------------------------------------------------------------
@app.post("/api/v1/chat/stream")
async def handle_chat_stream(
    payload: ChatPayload,
    background_tasks: BackgroundTasks,
    request: Request,
    user: AuthUser = Depends(get_current_user),
) -> StreamingResponse:
    """Server-Sent Events stream: ``meta`` -> ``delta``* -> ``done``."""

    if not STREAMING_ENABLED:
        raise HTTPException(status_code=503, detail="Streaming is disabled")

    if not payload.message.strip():
        raise HTTPException(status_code=422, detail="Message cannot be empty")
    rate_limiter.check(user.id)

    locale = normalize_locale(
        payload.locale or request.headers.get("accept-language") or DEFAULT_LOCALE
    )

    if crisis_detection_agent(payload.message):
        schedule_job(
            background_tasks,
            "record_safety_event",
            [
                user.id,
                "high",
                "keyword",
                "emergency_resources_returned",
                payload.message,
                user.token,
            ],
        )
        crisis = _crisis_response(locale)

        async def crisis_stream():
            yield _sse("resources", crisis)
            yield _sse("done", {"emotion": "crisis", "is_emergency": True})

        return StreamingResponse(
            crisis_stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        )

    emotion, confidence = await classify_emotion(payload.message, locale)
    memory_block, injection = await _load_memory(user, payload.message)
    if injection:
        _audit(user.id, "chat.injection_suspected", "chat", patterns=injection[:3])

    async def event_stream():
        started = time.monotonic()
        yield _sse(
            "meta",
            {
                "emotion": emotion,
                "confidence": round(confidence, 4),
                "locale": locale,
                "injection_flagged": bool(injection),
            },
        )
        chunks: list[str] = []
        provider = "unknown"
        async for event in stream_hybrid_ai(
            payload.message,
            emotion=emotion,
            memory_block=memory_block,
            locale=locale,
            injection_suspected=bool(injection),
        ):
            if event["type"] == "delta":
                chunks.append(event["text"])
                yield _sse("delta", {"text": event["text"]})
            elif event["type"] == "done":
                provider = event.get("provider", "unknown")
            else:
                yield _sse("error", {"message": "The reply stream was interrupted."})

        reply = "".join(chunks).strip() or FALLBACK_REPLY
        latency_ms = int((time.monotonic() - started) * 1000)
        schedule_job(
            background_tasks,
            "save_chat_to_db",
            [
                user.id,
                payload.message,
                reply,
                emotion,
                round(confidence, 4),
                provider,
                user.token,
                locale,
                latency_ms,
            ],
        )
        background_tasks.add_task(_maybe_roll_summary, user)
        schedule_job(
            background_tasks,
            "save_analytics_event",
            ["chat.stream", {"locale": locale, "latency_ms": latency_ms}, user.id, user.token],
        )
        yield _sse(
            "done",
            {
                "emotion": emotion,
                "model": provider,
                "locale": locale,
                "latency_ms": latency_ms,
            },
        )

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-store",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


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


# ---------------------------------------------------------------------------
# Preferences (memory)
# ---------------------------------------------------------------------------
@app.get("/api/v1/preferences")
async def get_preferences(user: AuthUser = Depends(get_current_user)) -> dict:
    return {"preferences": load_user_preferences(user.id, user.token)}


@app.put("/api/v1/preferences")
async def put_preferences(
    payload: PreferencesPayload, user: AuthUser = Depends(get_current_user)
) -> dict:
    values = {k: v for k, v in payload.model_dump().items() if v is not None}
    if "locale" in values:
        values["locale"] = normalize_locale(values["locale"])
    if not values:
        raise HTTPException(status_code=422, detail="No preferences supplied")
    saved = save_user_preferences(user.id, values, user.token)
    if saved is None:
        raise HTTPException(status_code=500, detail="Could not save preferences")
    return {"preferences": saved}


# ---------------------------------------------------------------------------
# Journal
# ---------------------------------------------------------------------------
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
        locale = (load_user_preferences(user.id, user.token) or {}).get("locale")
        summary = await generate_weekly_summary(response.data, locale)
        return {"summary": summary}
    except Exception:
        logger.exception("Failed to generate weekly summary for user_id=%s", user.id)
        raise HTTPException(status_code=500, detail="Could not generate weekly summary")


# ---------------------------------------------------------------------------
# Clinical: CBT modules, screening, plans, progress
# ---------------------------------------------------------------------------
@app.get("/api/v1/clinical/modules")
async def clinical_modules() -> dict:
    return {"modules": module_catalog()}


@app.get("/api/v1/clinical/assessments")
async def clinical_assessments() -> dict:
    return {
        "instruments": instrument_catalog(),
        "disclaimer": DISCLAIMER,
    }


@app.post("/api/v1/clinical/assessments")
async def submit_assessment(
    payload: AssessmentPayload,
    background_tasks: BackgroundTasks,
    user: AuthUser = Depends(get_current_user),
) -> dict:
    instrument = get_instrument(payload.instrument)
    if len(payload.answers) != len(instrument["items"]):
        raise HTTPException(
            status_code=422,
            detail=f"{instrument['id']} needs {len(instrument['items'])} answers",
        )
    try:
        result = score_instrument(payload.instrument, payload.answers)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    schedule_job(
        background_tasks,
        "save_assessment",
        [
            user.id,
            payload.instrument,
            payload.answers,
            result["score"],
            result["severity"],
            result["flagged"],
            user.token,
        ],
    )

    if result["flagged"]:
        metrics.increment("safety.events_created")
        schedule_job(
            background_tasks,
            "record_safety_event",
            [
                user.id,
                "high",
                "assessment",
                "phq9_self_harm_item_positive",
                None,
                user.token,
            ],
        )
        result["resources"] = get_emergency_resources(DEFAULT_LOCALE)["contacts"]

    return {"result": result}


@app.get("/api/v1/clinical/assessments/history")
async def assessment_history(
    limit: int = Query(default=20, ge=1, le=100),
    user: AuthUser = Depends(get_current_user),
) -> dict:
    return {
        "assessments": load_assessments(user.id, limit=limit, access_token=user.token),
        "disclaimer": DISCLAIMER,
    }


@app.get("/api/v1/clinical/plan")
async def get_plan(user: AuthUser = Depends(get_current_user)) -> dict:
    return {"plan": (load_care_plan(user.id, user.token) or {}).get("plan", None)}


@app.post("/api/v1/clinical/plan")
async def generate_plan(user: AuthUser = Depends(get_current_user)) -> dict:
    rows = load_assessments(user.id, limit=50, access_token=user.token)
    latest: dict[str, dict[str, Any]] = {}
    for row in rows:  # newest first
        latest.setdefault(row["instrument"], row)
    preferences = load_user_preferences(user.id, user.token)
    topics = preferences.get("topics") or []
    plan = plan_from_scores(latest, recurred_topics=topics)
    plan["generatedAt"] = datetime.now(UTC).isoformat()
    saved = save_care_plan(user.id, plan, user.token)
    if saved is None:
        raise HTTPException(status_code=500, detail="Could not save care plan")
    return {"plan": plan}


@app.get("/api/v1/clinical/progress")
async def clinical_progress(user: AuthUser = Depends(get_current_user)) -> dict:
    assessments = load_assessments(user.id, limit=100, access_token=user.token)
    modules = load_module_progress(user.id, user.token)
    try:
        journal = (
            get_user_client(user.token)
            .table("gratitude_journal")
            .select("mood_score, entry_date, created_at")
            .eq("user_id", user.id)
            .order("entry_date", desc=True)
            .limit(60)
            .execute()
            .data
            or []
        )
    except Exception:  # noqa: BLE001 - mood trend is optional
        journal = []
    summary = progress_summary(assessments, journal)
    summary["modules"] = modules
    completed = sum(1 for m in modules if m.get("status") == "completed")
    summary["moduleCompletion"] = {
        "completed": completed,
        "total": len(module_catalog()),
    }
    return summary


@app.post("/api/v1/clinical/modules/{module_id}/progress")
async def update_module_progress(
    module_id: str,
    payload: ModuleProgressPayload,
    user: AuthUser = Depends(get_current_user),
) -> dict:
    valid_ids = {module["id"] for module in module_catalog()}
    if module_id not in valid_ids:
        raise HTTPException(status_code=404, detail="Unknown module")
    saved = upsert_module_progress(
        user.id, module_id, payload.status, payload.steps_completed, user.token
    )
    if saved is None:
        raise HTTPException(status_code=500, detail="Could not save progress")
    return {"progress": saved}


# ---------------------------------------------------------------------------
# Clinician workflow
# ---------------------------------------------------------------------------
@app.get("/api/v1/clinician/shares")
async def clinician_shares(user: AuthUser = Depends(get_current_user)) -> dict:
    return {"shares": list_clinician_shares(user.id, user.token)}


@app.post("/api/v1/clinician/share")
async def create_share(
    payload: SharePayload, user: AuthUser = Depends(get_current_user)
) -> dict:
    if "messages" in payload.scopes:
        raise HTTPException(
            status_code=422,
            detail="Raw messages cannot be shared; share the generated summary instead",
        )
    share = create_clinician_share(
        user.id,
        payload.clinician_email,
        payload.scopes,
        payload.expires_in_days,
        user.token,
    )
    if share is None:
        raise HTTPException(status_code=500, detail="Could not create share")
    _audit(user.id, "clinician.share.create", share.get("id"), scopes=payload.scopes)
    return {
        "share": share,
        "note": "Give the code to your clinician. It expires automatically.",
    }


@app.delete("/api/v1/clinician/share/{share_id}")
async def revoke_share(
    share_id: str, user: AuthUser = Depends(get_current_user)
) -> dict:
    revoke_clinician_share(user.id, share_id, user.token)
    _audit(user.id, "clinician.share.revoke", share_id)
    return {"status": "revoked"}


@app.get("/api/v1/clinician/report/{code}")
async def clinician_report(
    code: str, user: AuthUser = Depends(get_current_user)
) -> dict:
    """Consent-based report. Requires the clinician/admin role and a live code."""

    role = require_role(user, {"clinician", "admin"})
    share = get_clinician_share(code)
    if not share or share.get("status") != "active":
        raise HTTPException(status_code=404, detail="Share not found or revoked")
    if _share_expired(share.get("expires_at")):
        raise HTTPException(status_code=410, detail="Share has expired")

    # Possession of the code is necessary but not sufficient: a clinician may
    # only open shares addressed to their own account. Admins retain oversight
    # access. A failed/unknown email lookup must deny, never fall through.
    if role == "clinician":
        caller_email = (_email_for(user) or "").lower()
        share_email = str(share.get("clinician_email") or "").lower()
        if not caller_email or caller_email != share_email:
            raise HTTPException(
                status_code=403, detail="Share is not addressed to this clinician"
            )

    subject_id = share["user_id"]
    scopes = set(share.get("scopes") or [])
    # Every read is filtered to the subject in the query, not in Python, and
    # only the columns the consented scopes need are selected.
    assessments = (
        subject_rows(
            "assessments",
            subject_id,
            limit=50,
            columns="instrument, score, severity, flagged, created_at",
        )
        if scopes & {"assessments", "mood"}
        else []
    )
    journal = (
        subject_rows(
            "gratitude_journal",
            subject_id,
            limit=200,
            columns="mood_score, created_at",
        )
        if scopes & {"mood", "summary"}
        else []
    )
    chats = (
        subject_rows("chat_history", subject_id, limit=200, columns="created_at")
        if "summary" in scopes
        else []
    )

    report: dict[str, Any] = {
        "generatedAt": datetime.now(UTC).isoformat(),
        "subject": subject_id,
        "scopes": sorted(scopes),
        "disclaimer": DISCLAIMER,
        "notForDiagnosis": True,
    }
    if "summary" in scopes:
        report["summary"] = {
            "sessions": len(chats),
            "journalEntries": len(journal),
            "firstContact": min((c.get("created_at") for c in chats), default=None),
            "lastContact": max((c.get("created_at") for c in chats), default=None),
        }
    if "assessments" in scopes:
        report["assessments"] = [
            {
                "instrument": a.get("instrument"),
                "score": a.get("score"),
                "severity": a.get("severity"),
                "flagged": a.get("flagged"),
                "createdAt": a.get("created_at"),
            }
            for a in assessments[:20]
        ]
    if "mood" in scopes:
        report["mood"] = progress_summary(assessments, journal).get("mood")

    record_report(subject_id, share.get("id"), report)
    _audit(user.id, "clinician.report.read", share.get("id"), subject=subject_id)
    return {"report": report}


@app.post("/api/v1/clinician/referral")
async def create_referral_route(
    payload: ReferralPayload, user: AuthUser = Depends(get_current_user)
) -> dict:
    referral = create_referral(
        user.id, payload.clinician_email, payload.reason, payload.urgency, user.token
    )
    if referral is None:
        raise HTTPException(status_code=500, detail="Could not create referral")
    _audit(user.id, "clinician.referral.create", referral.get("id"))
    return {"referral": referral}


@app.get("/api/v1/clinician/referrals")
async def referrals(user: AuthUser = Depends(get_current_user)) -> dict:
    return {"referrals": list_referrals(user.id, user.token)}


# ---------------------------------------------------------------------------
# Admin and safety console
# ---------------------------------------------------------------------------
@app.get("/api/v1/admin/safety-events")
async def admin_safety_events(
    status: Literal["open", "reviewed", "all"] = "open",
    limit: int = Query(default=100, ge=1, le=500),
    user: AuthUser = Depends(get_current_user),
) -> dict:
    require_role(user, {"admin"})
    rows = admin_safety_events_rows(status, limit)
    _audit(user.id, "admin.safety_events.list", status=status, count=len(rows))
    return {"events": rows}


@app.post("/api/v1/admin/safety-events/{event_id}/review")
async def admin_review_event(
    event_id: str,
    payload: ReviewPayload,
    user: AuthUser = Depends(get_current_user),
) -> dict:
    require_role(user, {"admin"})
    ok = admin_update(
        "safety_events",
        event_id,
        {
            "reviewed_at": datetime.now(UTC).isoformat(),
            "reviewer_id": user.id,
            "action_taken": payload.notes or "reviewed",
        },
    )
    if not ok:
        raise HTTPException(status_code=500, detail="Could not review event")
    _audit(user.id, "admin.safety_event.review", event_id)
    return {"status": "reviewed"}


@app.get("/api/v1/admin/crisis-resources")
async def admin_crisis_resources(user: AuthUser = Depends(get_current_user)) -> dict:
    require_role(user, {"admin"})
    return {"resources": admin_rows("crisis_resources", limit=200, order_by="sort_order")}


@app.post("/api/v1/admin/crisis-resources")
async def admin_create_resource(
    payload: CrisisResourcePayload, user: AuthUser = Depends(get_current_user)
) -> dict:
    require_role(user, {"admin"})
    created = admin_insert("crisis_resources", payload.model_dump())
    if created is None:
        raise HTTPException(status_code=500, detail="Could not create resource")
    _audit(user.id, "admin.resources.write", created.get("id"), action="create")
    return {"resource": created}


@app.patch("/api/v1/admin/crisis-resources/{resource_id}")
async def admin_update_resource(
    resource_id: str,
    payload: CrisisResourcePayload,
    user: AuthUser = Depends(get_current_user),
) -> dict:
    require_role(user, {"admin"})
    ok = admin_update("crisis_resources", resource_id, payload.model_dump())
    if not ok:
        raise HTTPException(status_code=500, detail="Could not update resource")
    _audit(user.id, "admin.resources.write", resource_id, action="update")
    return {"status": "updated"}


@app.get("/api/v1/admin/model-quality")
async def admin_model_quality(user: AuthUser = Depends(get_current_user)) -> dict:
    require_role(user, {"admin"})
    since = (
        datetime.now(UTC) - timedelta(days=MODEL_HEALTH_WINDOW_DAYS)
    ).isoformat()
    chats = admin_scoped_rows(
        "chat_history",
        columns="emotion, model, confidence, latency_ms",
        limit=5000,
        since=since,
    )
    feedback = admin_scoped_rows(
        "feedback", columns="rating", limit=5000, since=since
    )

    emotions: dict[str, int] = {}
    providers: dict[str, int] = {}
    confidences: list[float] = []
    latencies: list[int] = []
    for row in chats:
        emotion = row.get("emotion") or "unknown"
        emotions[emotion] = emotions.get(emotion, 0) + 1
        provider = row.get("model") or "unknown"
        providers[provider] = providers.get(provider, 0) + 1
        confidence = row.get("confidence")
        if isinstance(confidence, (int, float)):
            confidences.append(float(confidence))
        latency = row.get("latency_ms")
        if isinstance(latency, int):
            latencies.append(latency)

    low_confidence = sum(1 for c in confidences if c < 0.5)
    negatives = sum(1 for f in feedback if f.get("rating") == -1)

    _audit(user.id, "admin.analytics.read", "model-quality")
    return {
        "windowDays": MODEL_HEALTH_WINDOW_DAYS,
        "turns": len(chats),
        "emotionDistribution": dict(sorted(emotions.items(), key=lambda kv: -kv[1])),
        "providerDistribution": providers,
        "confidence": {
            "average": round(sum(confidences) / len(confidences), 3) if confidences else None,
            "lowConfidenceShare": round(100 * low_confidence / len(confidences), 2)
            if confidences else None,
        },
        "latencyMs": {
            "average": round(sum(latencies) / len(latencies)) if latencies else None,
            "p95": sorted(latencies)[int(len(latencies) * 0.95) - 1] if latencies else None,
        },
        "feedback": {
            "total": len(feedback),
            "negative": negatives,
            "negativeShare": round(100 * negatives / len(feedback), 2) if feedback else None,
        },
        "providersConfigured": [p.name for p in provider_chain()],
    }


@app.get("/api/v1/admin/observability")
async def admin_observability(user: AuthUser = Depends(get_current_user)) -> dict:
    """Process-local metrics and estimated LLM spend (admin only)."""

    require_role(user, {"admin"})
    payload = {
        "generatedAt": datetime.now(UTC).isoformat(),
        "rateLimitBackend": RATE_LIMIT_BACKEND,
        "metrics": metrics.snapshot(),
        "spend": spend_guard.snapshot(),
        "note": "Counters are per process; aggregate across instances in the log pipeline.",
    }
    _audit(user.id, "admin.observability.read")
    return payload


@app.get("/api/v1/admin/analytics")
async def admin_analytics(user: AuthUser = Depends(get_current_user)) -> dict:
    require_role(user, {"admin"})
    # Project only what the metric definitions read; analytics never pulls
    # message or journal bodies, and every limit is applied by the database.
    users = admin_scoped_rows("profiles", columns="id, created_at", limit=5000)
    chats = admin_scoped_rows(
        "chat_history",
        columns="user_id, created_at, tokens_in, tokens_out",
        limit=5000,
    )
    journal = admin_scoped_rows(
        "gratitude_journal",
        columns="user_id, mood_score, created_at, entry_date",
        limit=5000,
    )
    safety_events = admin_scoped_rows(
        "safety_events", columns="severity, reviewed_at, created_at", limit=5000
    )
    nps_rows = admin_scoped_rows(
        "nps_responses", columns="score, created_at", limit=5000
    )

    token_usage = {"input_tokens": 0, "output_tokens": 0}
    for row in chats:
        token_usage["input_tokens"] += int(row.get("tokens_in") or 0)
        token_usage["output_tokens"] += int(row.get("tokens_out") or 0)

    metrics = compute_metrics(
        users=users,
        chats=chats,
        journal=journal,
        safety_events=safety_events,
        nps=nps_rows,
        token_usage=token_usage,
        input_price_per_1k=INPUT_PRICE_PER_1K_USD,
        output_price_per_1k=OUTPUT_PRICE_PER_1K_USD,
    )
    _audit(user.id, "admin.analytics.read", "product")
    return metrics


# ---------------------------------------------------------------------------
# Consent, feedback, NPS, events
# ---------------------------------------------------------------------------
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
    schedule_job(
        background_tasks,
        "save_feedback",
        [user.id, payload.rating, payload.chat_id, payload.reason, user.token],
    )
    return {"status": "accepted"}


@app.post("/api/v1/nps")
async def submit_nps(
    payload: NpsPayload, user: AuthUser = Depends(get_current_user)
) -> dict:
    created = admin_insert(
        "nps_responses",
        {"user_id": user.id, "score": payload.score, "comment": payload.comment},
    )
    if created is None:
        raise HTTPException(status_code=500, detail="Could not record response")
    return {"status": "recorded"}


@app.post("/api/v1/analytics/events")
async def track_event(
    payload: AnalyticsEventPayload,
    background_tasks: BackgroundTasks,
    user: AuthUser = Depends(get_current_user),
) -> dict:
    schedule_job(
        background_tasks,
        "save_analytics_event",
        [payload.name, payload.properties, user.id, user.token],
    )
    return {"status": "accepted"}


# ---------------------------------------------------------------------------
# Account
# ---------------------------------------------------------------------------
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
        _audit(user.id, "account.export", user.id, rows=len(chats) + len(journal))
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
        _audit(user.id, "account.delete", user.id)
        get_admin_client().auth.admin.delete_user(user.id)
        return {"status": "deleted"}
    except Exception:
        logger.exception("Failed to delete account for user_id=%s", user.id)
        raise HTTPException(status_code=500, detail="Could not delete account")


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    logger.exception("Unhandled error on %s (request_id=%s)", request.url.path, request_id)
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "request_id": request_id},
    )


if __name__ == "__main__":
    uvicorn.run("main:app", host=HOST, port=PORT)

