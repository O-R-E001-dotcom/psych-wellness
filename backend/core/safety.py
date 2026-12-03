"""Crisis detection and localized emergency resources.

Keyword matching is a first line of defence, not a complete safety system.
It is intentionally conservative (better a false positive than a missed
crisis) and is paired with the emotion model and a human review queue.
"""

from __future__ import annotations

import re

# English and Nigerian Pidgin expressions. Keep patterns specific enough to
# avoid matching ordinary phrases such as "my phone died".
CRISIS_PATTERNS = [
    r"\bsuicid(?:e|al)\b",
    r"\bkill(?:ing)?\s+myself\b",
    r"\bend(?:ing)?\s+(?:it\s+all|my\s+life)\b",
    r"\bharm(?:ing)?\s+myself\b",
    r"\bhurt(?:ing)?\s+myself\b",
    r"\bcut(?:ting)?\s+(?:my\s+)?(?:wrist|wrists|arm|arms)\b",
    r"\btake\s+my\s+(?:own\s+)?life\b",
    r"\bpoison(?:ing)?\s+myself\b",
    r"\boverdos(?:e|ing)\b",
    r"\bhang(?:ing)?\s+myself\b",
    r"\bjump(?:ing)?\s+off\b",
    r"\bwant(?:s|ed)?\s+to\s+die\b",
    r"\bdon'?t\s+want\s+to\s+live\b",
    r"\bno\s+reason\s+to\s+live\b",
    r"\bbetter\s+off\s+dead\b",
    r"\btired\s+of\s+life\b",
    r"\bend\s+my\s+life\b",
    # Nigerian Pidgin
    r"\bi\s+(?:wan|want)\s+(?:die|kpai)\b",
    r"\bmake\s+i\s+die\b",
    r"\bi\s+go\s+kill\s+myself\b",
    r"\bi\s+no\s+wan\s+live\b",
    r"\bi\s+don\s+tire\s+for\s+life\b",
    r"\bkpai\s+myself\b",
    r"\bkill\s+myself\b",
]

# Explicit denials should not trigger the emergency modal. This list is
# deliberately narrow: only clear, direct denials are suppressed.
NEGATION_PATTERNS = [
    r"\bi\s+(?:do\s+not|don'?t|dont)\s+(?:want\s+to|wanna)\s+die\b",
    r"\bi\s+(?:am|'m|m)\s+not\s+suicidal\b",
    r"\bi\s+(?:am|'m|m)\s+not\s+going\s+to\s+(?:kill|hurt)\s+myself\b",
    r"\bno\s+longer\s+(?:suicidal|want\s+to\s+die)\b",
    r"\bi\s+(?:do\s+not|don'?t|dont)\s+want\s+to\s+(?:kill|hurt)\s+myself\b",
]


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower().replace("\u2019", "'")).strip()


def crisis_detection_agent(text: str) -> bool:
    """Return ``True`` when the message appears to describe a crisis."""

    normalized = _normalize(text)
    if not normalized:
        return False
    if any(re.search(pattern, normalized) for pattern in NEGATION_PATTERNS):
        return False
    return any(re.search(pattern, normalized) for pattern in CRISIS_PATTERNS)


def get_emergency_resources(language: str = "en-NG") -> dict:
    """Return localized Nigerian crisis contacts.

    Numbers should be verified periodically and, in production, served from
    the ``crisis_resources`` table so they can be updated without a deploy.
    """

    return {
        "message": (
            "I'm concerned about what you've shared. I'm an AI and cannot provide "
            "emergency help. Please reach out to a professional immediately. "
            "You are not alone."
        ),
        "contacts": [
            {
                "name": "MANI (Mentally Aware Nigeria Initiative)",
                "number": "08091116264",
            },
            {
                "name": "Nigeria Suicide Prevention Initiative",
                "number": "08062106257",
            },
            {"name": "Lagos State Help Line", "number": "767"},
            {"name": "Nigeria Emergency Number", "number": "112"},
        ],
        "language": language,
    }
