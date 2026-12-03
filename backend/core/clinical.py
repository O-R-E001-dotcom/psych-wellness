"""Clinical content: validated CBT modules, PHQ-9 / GAD-7 and care plans.

Design notes
------------

* **Instruments.** PHQ-9 and GAD-7 are public instruments developed by
  Spitzer, Kroenke, Williams and colleagues. They may be used without a
  licence fee, but they must be reproduced verbatim, scored with the original
  thresholds, and attributed. ``INSTRUMENT_LICENSING`` records the terms this
  build relies on; legal review is still required before commercial launch.
* **Safety protocol.** Any positive response to PHQ-9 item 9 (self-harm /
  suicidal ideation) immediately flags the result. A flagged result must not
  be shown to the user as a bare score: the API returns crisis resources and
  a human-review task instead.
* **Not a diagnosis.** Scores are screening signals only. Every response
  carries ``disclaimer`` and the client must show it.

The module catalogue is content-defined in code so it can be reviewed in
version control; the admin console can publish edits later.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

DISCLAIMER = (
    "Screening tools are not a diagnosis. Only a licensed clinician can diagnose "
    "a mental-health condition. If you are in crisis, contact emergency services."
)

INSTRUMENT_LICENSING: dict[str, dict[str, Any]] = {
    "phq-9": {
        "name": "Patient Health Questionnaire-9",
        "authors": "Kroenke, Spitzer & Williams (2001)",
        "terms": (
            "Free to reproduce and use; no permission required for clinical, research "
            "or educational use. Reproduce items verbatim and retain attribution. "
            "Do not alter item wording or scoring thresholds."
        ),
        "requires_clinical_review": True,
    },
    "gad-7": {
        "name": "Generalised Anxiety Disorder-7",
        "authors": "Spitzer, Kroenke, Williams & Löwe (2006)",
        "terms": (
            "Free to reproduce and use with attribution. Items and response options "
            "must be reproduced verbatim and scored with the published thresholds."
        ),
        "requires_clinical_review": True,
    },
}

RESPONSE_OPTIONS = [
    {"value": 0, "label": "Not at all"},
    {"value": 1, "label": "Several days"},
    {"value": 2, "label": "More than half the days"},
    {"value": 3, "label": "Nearly every day"},
]

PHQ9_ITEMS = [
    "Little interest or pleasure in doing things",
    "Feeling down, depressed, or hopeless",
    "Trouble falling or staying asleep, or sleeping too much",
    "Feeling tired or having little energy",
    "Poor appetite or overeating",
    "Feeling bad about yourself - or that you are a failure or have let yourself or your family down",
    "Trouble concentrating on things, such as reading the newspaper or watching television",
    "Moving or speaking so slowly that other people could have noticed. Or the opposite - being so fidgety or restless that you have been moving around a lot more than usual",
    "Thoughts that you would be better off dead, or of hurting yourself in some way",
]

GAD7_ITEMS = [
    "Feeling nervous, anxious, or on edge",
    "Not being able to stop or control worrying",
    "Worrying too much about different things",
    "Trouble relaxing",
    "Being so restless that it is hard to sit still",
    "Becoming easily annoyed or irritable",
    "Feeling afraid, as if something awful might happen",
]

PHQ9_BANDS = [
    (0, 4, "minimal", "Self-care and monitoring"),
    (5, 9, "mild", "Guided self-help; re-screen in 2 weeks"),
    (10, 14, "moderate", "Offer a structured CBT module; consider referral"),
    (15, 19, "moderately_severe", "Recommend clinician referral within 1 week"),
    (20, 27, "severe", "Urgent clinician referral; same-week contact"),
]

GAD7_BANDS = [
    (0, 4, "minimal", "Self-care and monitoring"),
    (5, 9, "mild", "Guided self-help; re-screen in 2 weeks"),
    (10, 14, "moderate", "Offer a structured CBT module; consider referral"),
    (15, 21, "severe", "Recommend clinician referral within 1 week"),
]

INSTRUMENTS: dict[str, dict[str, Any]] = {
    "phq-9": {
        "id": "phq-9",
        "name": INSTRUMENT_LICENSING["phq-9"]["name"],
        "items": PHQ9_ITEMS,
        "options": RESPONSE_OPTIONS,
        "bands": PHQ9_BANDS,
        "max_score": 27,
        "safety_item_index": 8,
        "cadence_days": 14,
    },
    "gad-7": {
        "id": "gad-7",
        "name": INSTRUMENT_LICENSING["gad-7"]["name"],
        "items": GAD7_ITEMS,
        "options": RESPONSE_OPTIONS,
        "bands": GAD7_BANDS,
        "max_score": 21,
        "safety_item_index": None,
        "cadence_days": 14,
    },
}


@dataclass(frozen=True)
class CBTModule:
    id: str
    title: str
    goal: str
    evidence_base: str
    duration_minutes: int
    steps: tuple[str, ...]
    contraindications: str


CBT_MODULES: tuple[CBTModule, ...] = (
    CBTModule(
        id="thought-record",
        title="Thought Record",
        goal="Catch a hot thought, examine the evidence, and build a balanced alternative.",
        evidence_base="Beck's cognitive therapy; seven-column thought record (Greenberger & Padesky).",
        duration_minutes=15,
        steps=(
            "Name the situation: where were you, and what happened?",
            "Notice the emotion and rate its intensity from 0 to 100.",
            "Write the automatic thought in your own words.",
            "List the evidence that supports the thought.",
            "List the evidence that does not support it.",
            "Write a balanced thought that fits all the evidence.",
            "Re-rate the emotion from 0 to 100.",
        ),
        contraindications="Pause and seek clinical support if reviewing the thought raises distress above 80/100.",
    ),
    CBTModule(
        id="behavioural-activation",
        title="Behavioural Activation",
        goal="Rebuild contact with activities that give meaning or pleasure, starting tiny.",
        evidence_base="Behavioural activation for depression (Jacobson, Martell); NICE-recommended.",
        duration_minutes=10,
        steps=(
            "List two activities you used to value, however small.",
            "Pick the smallest possible version of one activity.",
            "Schedule it for a specific day and time this week.",
            "Rate your mood (1-10) before the activity.",
            "Do it, even if motivation arrives late.",
            "Rate your mood afterwards and note what you learned.",
        ),
        contraindications="Choose low-risk activities; avoid anything that needs money or travel you cannot afford.",
    ),
    CBTModule(
        id="grounding-5-4-3-2-1",
        title="5-4-3-2-1 Grounding",
        goal="Bring attention back to the present when anxiety or dissociation rises.",
        evidence_base="Sensory grounding, a core stabilisation skill in trauma-informed CBT and DBT.",
        duration_minutes=5,
        steps=(
            "Name 5 things you can see around you.",
            "Name 4 things you can physically feel.",
            "Name 3 sounds you can hear.",
            "Name 2 things you can smell, or two smells you like.",
            "Name 1 thing you can taste, or one thing you are grateful for.",
            "Breathe out slowly, longer than you breathe in, three times.",
        ),
        contraindications="If grounding increases panic, stop and use paced breathing with a professional.",
    ),
    CBTModule(
        id="sleep-hygiene",
        title="Sleep Hygiene and Stimulus Control",
        goal="Rebuild a stable sleep-wake rhythm and strengthen the bed-sleep link.",
        evidence_base="Cognitive behavioural therapy for insomnia (CBT-I) stimulus-control and sleep-restriction components.",
        duration_minutes=12,
        steps=(
            "Choose a fixed wake time and keep it every day, including weekends.",
            "Only go to bed when sleepy, not merely tired.",
            "If awake for more than 20 minutes, leave the bed and do something quiet in dim light.",
            "Keep the bed for sleep and intimacy only; no work or scrolling.",
            "Stop caffeine after 2pm and screens 45 minutes before bed.",
            "Write tomorrow's worries down before bed so your mind can set them aside.",
        ),
        contraindications="Do not restrict sleep below 6 hours without clinical supervision; avoid if pregnant or driving tired.",
    ),
)

CBT_MODULE_BY_ID = {module.id: module for module in CBT_MODULES}


def module_catalog() -> list[dict[str, Any]]:
    return [
        {
            "id": module.id,
            "title": module.title,
            "goal": module.goal,
            "evidenceBase": module.evidence_base,
            "durationMinutes": module.duration_minutes,
            "steps": list(module.steps),
            "contraindications": module.contraindications,
        }
        for module in CBT_MODULES
    ]


def instrument_catalog() -> list[dict[str, Any]]:
    return [
        {
            "id": instrument["id"],
            "name": instrument["name"],
            "maxScore": instrument["max_score"],
            "cadenceDays": instrument["cadence_days"],
            # Served verbatim so clients never keep a paraphrased copy.
            "items": list(instrument["items"]),
            "options": [dict(option) for option in instrument["options"]],
            "licensing": INSTRUMENT_LICENSING[instrument["id"]],
        }
        for instrument in INSTRUMENTS.values()
    ]


def get_instrument(instrument_id: str) -> dict[str, Any]:
    key = (instrument_id or "").strip().lower()
    if key not in INSTRUMENTS:
        raise ValueError(f"Unknown instrument: {instrument_id!r}")
    return INSTRUMENTS[key]


def _band_for(score: int, bands: list[tuple[int, int, str, str]]) -> tuple[str, str]:
    for low, high, name, action in bands:
        if low <= score <= high:
            return name, action
    last = bands[-1]
    return last[2], last[3]


def score_instrument(instrument_id: str, answers: list[int]) -> dict[str, Any]:
    """Validate and score a completed instrument.

    Raises ``ValueError`` for a wrong number of answers or out-of-range values.
    """

    instrument = get_instrument(instrument_id)
    items: list[str] = instrument["items"]
    if len(answers) != len(items):
        raise ValueError(
            f"{instrument['id']} needs {len(items)} answers, got {len(answers)}"
        )
    for index, value in enumerate(answers):
        if not isinstance(value, int) or value < 0 or value > 3:
            raise ValueError(f"Answer {index + 1} must be an integer from 0 to 3")

    total = sum(answers)
    severity, recommended_action = _band_for(total, instrument["bands"])
    safety_index = instrument["safety_item_index"]
    flagged = bool(
        safety_index is not None
        and answers[safety_index] > 0
    )

    result: dict[str, Any] = {
        "instrument": instrument["id"],
        "name": instrument["name"],
        "score": total,
        "maxScore": instrument["max_score"],
        "severity": severity,
        "recommendedAction": recommended_action,
        "flagged": flagged,
        "disclaimer": DISCLAIMER,
        "safetyProtocol": (
            "Positive response to the self-harm item. Crisis resources have been "
            "returned and a human review task has been created. Do not present the "
            "score alone."
            if flagged
            else "No self-harm signal in this screening. Continue routine monitoring."
        ),
    }
    if flagged:
        result["requiresHumanReview"] = True
    return result


def plan_from_scores(
    latest: dict[str, dict[str, Any]] | None = None,
    *,
    recurred_topics: list[str] | None = None,
) -> dict[str, Any]:
    """Build a personalised, non-prescriptive care plan."""

    latest = latest or {}
    modules: list[dict[str, Any]] = []
    rationale: list[str] = []

    phq = latest.get("phq-9")
    gad = latest.get("gad-7")

    if phq:
        severity = phq.get("severity")
        if severity in {"moderate", "moderately_severe", "severe"}:
            modules.append(_module_summary("behavioural-activation"))
            modules.append(_module_summary("thought-record"))
            rationale.append(f"Depression screen at {severity} level")
        else:
            modules.append(_module_summary("behavioural-activation"))
            rationale.append("Maintain mood with small, scheduled activity")
        if phq.get("flagged"):
            rationale.append("Self-harm item positive: clinician referral is required")

    if gad:
        severity = gad.get("severity")
        if severity in {"moderate", "severe"}:
            modules.append(_module_summary("grounding-5-4-3-2-1"))
            modules.append(_module_summary("thought-record"))
            rationale.append(f"Anxiety screen at {severity} level")
        else:
            modules.append(_module_summary("grounding-5-4-3-2-1"))
            rationale.append("Practise grounding before stressful moments")

    modules.append(_module_summary("sleep-hygiene"))
    rationale.append("Sleep hygiene supports both mood and anxiety")

    if recurred_topics:
        rationale.append("Recurring themes: " + ", ".join(recurred_topics[:5]))

    seen: set[str] = set()
    unique_modules = []
    for module in modules:
        if module["id"] in seen:
            continue
        seen.add(module["id"])
        unique_modules.append(module)

    return {
        "version": 1,
        "generatedAt": None,  # set by the caller so this stays pure
        "modules": unique_modules,
        "rationale": rationale,
        "reviewInDays": 14,
        "disclaimer": DISCLAIMER,
        "escalation": (
            "If your PHQ-9 self-harm item is positive or you feel unsafe, contact a "
            "crisis line now. This plan is self-help content, not treatment."
        ),
    }


def _module_summary(module_id: str) -> dict[str, Any]:
    module = CBT_MODULE_BY_ID[module_id]
    return {
        "id": module.id,
        "title": module.title,
        "goal": module.goal,
        "durationMinutes": module.duration_minutes,
    }


def progress_summary(assessments: list[dict[str, Any]], journal: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarise change over time without making clinical claims."""

    by_instrument: dict[str, list[dict[str, Any]]] = {}
    for row in assessments:
        by_instrument.setdefault(row.get("instrument", "unknown"), []).append(row)

    trend: dict[str, Any] = {}
    for instrument, rows in by_instrument.items():
        ordered = sorted(rows, key=lambda r: r.get("created_at") or "")
        first = ordered[0]
        last = ordered[-1]
        delta = int(last.get("score", 0)) - int(first.get("score", 0))
        if delta <= -5:
            direction = "improving"
        elif delta >= 5:
            direction = "worsening"
        else:
            direction = "stable"
        trend[instrument] = {
            "firstScore": first.get("score"),
            "latestScore": last.get("score"),
            "delta": delta,
            "direction": direction,
            "measurements": len(ordered),
        }

    moods = [entry.get("mood_score") for entry in journal if entry.get("mood_score")]
    mood_stats = None
    if moods:
        mood_stats = {
            "latest": moods[0],
            "average": round(sum(moods) / len(moods), 2),
            "entries": len(moods),
        }

    return {
        "instruments": trend,
        "mood": mood_stats,
        "disclaimer": DISCLAIMER,
        "note": "Five or more points is used as a practical signal, not a clinical threshold.",
    }
