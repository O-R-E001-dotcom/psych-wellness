
import os
from google import genai
from transformers import pipeline
from dotenv import load_dotenv
import torch

load_dotenv()



# 1. LOCAL ANALYST: DistilRoBERTa
# Used for mathematically consistent mood tracking in Supabase
print("Loading local emotion model...")
MODEL_ID = os.getenv("EMOTION_MODEL_ID", "j-hartmann/emotion-english-distilroberta-base")
MODEL_DIR = os.getenv("EMOTION_MODEL_DIR", os.path.join("backend", "models", "emotion"))

# Force offline usage if files already exist locally
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("HF_HUB_OFFLINE", "1")

emotion_analyzer = pipeline(
    "text-classification",
    model=MODEL_DIR,
    tokenizer=MODEL_DIR,
    local_files_only=True
)

# 2. GENERATIVE VOICE: Gemini
# Used for culturally nuanced, empathetic conversation (en-NG / Pidgin)
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

# Defining the Persona
SYSTEM_INSTRUCTION = (
    "You are 'SoulSync Guide', a supportive wellness companion for Nigerians. "
    "Your goal is to provide gentle, CBT-inspired guidance. "
    "1. Language: Understand Nigerian Pidgin and en-NG perfectly. "
    "2. Tone: Be like a 'Senior Friend'—empathetic, grounded, and respectful. "
    "3. Constraint: Ask only ONE gentle question at a time to avoid overwhelming the user. "
    "4. Context: Use the provided emotion label to validate the user's feelings "
    "before offering a reflection or grounding exercise."
)

CHAT_MODEL = os.getenv("GEMINI_CHAT_MODEL", "gemini-1.5-flash")
SUMMARY_MODEL = os.getenv("GEMINI_SUMMARY_MODEL", "gemini-1.5-flash")

async def process_hybrid_ai(user_text: str):
    """
    Orchestrates the hybrid flow: 
    Local analysis for data + Gemini for conversation.
    """
    try:
        # Step A: Instant Local Analysis
        # We get the top emotion label for the mood dashboard
        local_results = emotion_analyzer(user_text)
        top_emotion = local_results[0]['label']
        confidence_score = local_results[0]['score']

        # Step B: Gemini Conversational Generation
        # We pass the text and the detected label to Gemini for better accuracy
        prompt = f"User says: '{user_text}'. Local Analysis detected: {top_emotion}. Respond as SoulSync Guide."
        
        response = await client.aio.models.generate_content(
            model=CHAT_MODEL,
            config={'system_instruction': SYSTEM_INSTRUCTION},
            contents=prompt
        )
        
        return {
            "reply": response.text.strip(),
            "emotion_label": top_emotion,
            "confidence": round(confidence_score, 4)
        }
    except Exception as e:
        print(f"Error in Hybrid AI: {e}")
        return {
            "reply": "I'm here for you, but I'm having a little trouble connecting. How are you feeling right now?",
            "emotion_label": "neutral",
            "confidence": 0.0
        }
        
def get_gratitude_summary_prompt(entries: list):
    """
    Helper for the Journal Finalizer: 
    Summarizes a week of gratitude entries.
    """
    formatted_entries = "\n".join([f"- {e}" for e in entries])
    return f"Based on these gratitude entries from the past week, give me a warm 2-sentence summary of the user's growth:\n{formatted_entries}"

async def generate_weekly_summary(entries: list):
    """
    Summarizes a list of journal entries into a warm, 
    2-sentence growth reflection in en-NG/Pidgin.
    """
    if not entries:
        return "You haven't written in your journal yet this week. Small steps lead to big changes!"

    # Combine entries into a single string for context
    journal_text = "\n".join([f"- {e['entry']} (Mood: {e['mood_score']}/10)" for e in entries])
    
    prompt = (
        f"The following are a user's gratitude journal entries for the week:\n{journal_text}\n\n"
        "As 'SoulSync Guide', provide a warm, 2-sentence summary of their week. "
        "Highlight any positive patterns you see. Use a touch of Nigerian Pidgin to make it feel homey."
    )

    try:
        response = await client.aio.models.generate_content(
            model=SUMMARY_MODEL,
            config={'system_instruction': SYSTEM_INSTRUCTION},
            contents=prompt
        )
        return response.text.strip()
    except Exception as e:
        print(f"Summary Error: {e}")
        return "I've been looking over your notes—you're doing great. Keep showing up for yourself!"
