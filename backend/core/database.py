
import os
from supabase import create_client, Client
from dotenv import load_dotenv

load_dotenv()

# Initialize Supabase Client
url: str = os.environ.get("SUPABASE_URL")
key: str = os.environ.get("SUPABASE_KEY") # Use Service Role for backend bypass RLS

if not url or not key:
    raise ValueError("Supabase URL or Key missing in .env file")

supabase: Client = create_client(url, key)

def save_chat_to_db(user_id: str, message: str, response: str, emotion: str):
    """
    Saves a single chat interaction to the Supabase chat_history table.
    """
    try:
        data = {
            "user_id": user_id,
            "user_message": message,
            "ai_response": response,
            "emotion": emotion
        }
        supabase.table("chat_history").insert(data).execute()
        return True
    except Exception as e:
        print(f"Database Error: {e}")
        return False