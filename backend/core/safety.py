
import re

# High-priority keywords for intervention
CRISIS_KEYWORDS = [
    r"suicide", r"kill myself", r"end it all", r"harm myself", 
    r"don't want to live", r"better off dead", r"hurt myself",
    r"cut my wrist", r"take my life", r"poison myself",
    r"want to die", r"better off dead"
]

def crisis_detection_agent(text: str) -> bool:
    """
    Checks if the user input suggests an immediate crisis.
    """
    text = text.lower()
    for pattern in CRISIS_KEYWORDS:
        if re.search(pattern, text):
            return True
    return False

def get_emergency_resources(language="en-NG"):
    """
    Returns localized Nigerian resources for immediate help.
    """
    return {
        "message": "I'm very concerned about what you've shared. Because I'm an AI, I can't provide the emergency help you need right now. Please talk to a professional immediately.",
        "contacts": [
            {"name": "MANI (Mentally Aware Nigeria Initiative)", "number": "08091116264"},
            {"name": "Nigeria Suicide Prevention Initiative", "number": "08062106257"},
            {"name": "Lagos State Help Line", "number": "767"}
        ],
        "message": "I'm concerned about what you've shared. Please reach out to these professionals immediately. You are not alone."
    }