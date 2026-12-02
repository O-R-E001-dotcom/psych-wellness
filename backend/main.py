
import os
from fastapi import FastAPI, Request, BackgroundTasks, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime, timedelta, timezone
import uvicorn

# Import our specialized core modules
from core.agents import process_hybrid_ai, generate_weekly_summary
from core.safety import crisis_detection_agent, get_emergency_resources
from core.database import supabase, save_chat_to_db

app = FastAPI(title="SoulSync AI", version="1.0.0")

# 1. CORS Configuration for Production/Docker
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ], # In production, replace with your specific domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 2. Data Models
class ChatPayload(BaseModel):
    message: str

class JournalEntry(BaseModel):
    entry: str
    mood_score: int

def get_current_user(authorization: str = Header(None)):
    """
    Validate Supabase JWT from Authorization: Bearer <token>
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header")

    token = authorization.split(" ", 1)[1].strip()
    try:
        user_response = supabase.auth.get_user(token)
        user = getattr(user_response, "user", None)
        if not user or not getattr(user, "id", None):
            raise HTTPException(status_code=401, detail="Invalid token")
        return user
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Auth failed: {str(e)}")

# 3. Routes

@app.get("/")
async def health_check():
    return {"status": "SoulSync Backend is running", "timestamp": datetime.now()}

@app.post("/chat")
async def handle_chat(
    payload: ChatPayload,
    background_tasks: BackgroundTasks,
    user=Depends(get_current_user),
):
    """
    Main Chat Pipeline: Safety -> Hybrid AI -> Background Storage
    """
    user_msg = payload.message
    user_id = user.id

    # STEP 1: Safety Filter (Crisis Detection)
    if crisis_detection_agent(user_msg):
        resources = get_emergency_resources(language="en-NG")
        return {
            "reply": resources["message"],
            "emotion": "crisis",
            "is_emergency": True,
            "resources": resources["contacts"]
        }

    # STEP 2: Hybrid AI Processing (DistilRoBERTa + Gemini)
    ai_result = await process_hybrid_ai(user_msg)

    # STEP 3: Background Storage (Saves to Supabase without making user wait)
    background_tasks.add_task(
        save_chat_to_db, 
        user_id, 
        user_msg, 
        ai_result['reply'], 
        ai_result['emotion_label']
    )

    return {
        "reply": ai_result['reply'],
        "emotion": ai_result['emotion_label'],
        "confidence": ai_result['confidence'],
        "is_emergency": False
    }

@app.get("/chat/history")
async def get_chat_history(user=Depends(get_current_user)):
    """
    Returns chat history for the current authenticated user.
    """
    try:
        response = supabase.table("chat_history") \
            .select("id, user_message, ai_response, emotion, created_at") \
            .eq("user_id", user.id) \
            .order("created_at", desc=False) \
            .execute()
        return {"history": response.data or []}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch chat history: {str(e)}")

@app.post("/api/v1/journal")
async def add_journal_entry(entry: JournalEntry, user=Depends(get_current_user)):
    """
    Saves a gratitude journal entry to Supabase
    """
    try:
        entry_date = datetime.now(timezone.utc).date().isoformat()
        data = {
            "user_id": user.id,
            "entry": entry.entry,
            "mood_score": entry.mood_score,
            "entry_date": entry_date
        }
        result = supabase.table("gratitude_journal") \
            .upsert(data, on_conflict="user_id,entry_date") \
            .execute()
        return {"status": "success", "data": result.data}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/journal/summary")
async def get_weekly_insights(user=Depends(get_current_user)):
    """
    Fetches the last 7 days of entries and generates a Gemini summary
    """
    try:
        # Calculate timeframe
        seven_days_ago = (datetime.now() - timedelta(days=7)).isoformat()

        # Query Supabase for recent entries
        response = supabase.table("gratitude_journal") \
            .select("entry, mood_score") \
            .eq("user_id", user.id) \
            .gte("created_at", seven_days_ago) \
            .execute()

        if not response.data:
            return {"summary": "You haven't written anything this week yet. Start small!"}

        # Generate AI Summary using Gemini
        summary = await generate_weekly_summary(response.data)
        return {"summary": summary}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate summary: {str(e)}")

# 4. Global Error Handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return {"error": "Internal Server Error", "message": str(exc)}

if __name__ == "__main__":
    print(os.getenv("host"))
    print(os.getenv("port"))    
    uvicorn.run(app, host=os.getenv("HOST"), port=int(os.getenv("PORT")))
