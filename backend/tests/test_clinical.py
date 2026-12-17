from __future__ import annotations

import pytest

from core.clinical import (
    INSTRUMENTS,
    instrument_catalog,
    module_catalog,
    plan_from_scores,
    progress_summary,
    score_instrument,
)

# Published wording, transcribed independently of core.clinical. These literals
# are the reference: a paraphrase in the backend must fail this test.
CANONICAL_PHQ9 = [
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

CANONICAL_GAD7 = [
    "Feeling nervous, anxious, or on edge",
    "Not being able to stop or control worrying",
    "Worrying too much about different things",
    "Trouble relaxing",
    "Being so restless that it is hard to sit still",
    "Becoming easily annoyed or irritable",
    "Feeling afraid, as if something awful might happen",
]

CANONICAL_OPTIONS = [
    {"value": 0, "label": "Not at all"},
    {"value": 1, "label": "Several days"},
    {"value": 2, "label": "More than half the days"},
    {"value": 3, "label": "Nearly every day"},
]


def test_phq9_mild_band():
    answers = [1] * 8 + [0]
    result = score_instrument("phq-9", answers)
    assert result["score"] == 8
    assert result["severity"] == "mild"
    assert result["flagged"] is False


def test_phq9_severe_band():
    result = score_instrument("phq-9", [3] * 9)
    assert result["score"] == 27
    assert result["severity"] == "severe"
    assert result["flagged"] is True  # item 9 positive


def test_phq9_self_harm_item_flags_and_requires_review():
    answers = [0] * 9
    answers[8] = 1
    result = score_instrument("phq-9", answers)
    assert result["flagged"] is True
    assert result["requiresHumanReview"] is True


def test_gad7_thresholds():
    assert score_instrument("gad-7", [1] * 7)["severity"] == "mild"
    assert score_instrument("gad-7", [2] * 7)["severity"] == "moderate"
    assert score_instrument("gad-7", [3] * 7)["severity"] == "severe"


def test_wrong_answer_count_is_rejected():
    with pytest.raises(ValueError):
        score_instrument("phq-9", [1] * 8)


def test_out_of_range_answer_is_rejected():
    answers = [1] * 9
    answers[0] = 4
    with pytest.raises(ValueError):
        score_instrument("phq-9", answers)


def test_unknown_instrument_is_rejected():
    with pytest.raises(ValueError):
        score_instrument("bdI", [1])


def test_instrument_catalogue_lists_licensing():
    catalogue = {entry["id"]: entry for entry in instrument_catalog()}
    # Deliberate gate: add a translated instrument only after the validation
    # protocol in docs/INSTRUMENT_TRANSLATION_PROTOCOL.md is signed off.
    assert set(catalogue) == {"phq-9", "gad-7"}
    assert catalogue["phq-9"]["licensing"]["terms"]


def test_instrument_catalogue_serves_verbatim_items_and_options():
    """Clients render the questionnaire from the API, so wording must match
    the published instrument exactly and never be paraphrased."""

    catalogue = {entry["id"]: entry for entry in instrument_catalog()}
    assert catalogue["phq-9"]["items"] == CANONICAL_PHQ9
    assert catalogue["gad-7"]["items"] == CANONICAL_GAD7
    assert catalogue["phq-9"]["options"] == CANONICAL_OPTIONS
    assert catalogue["gad-7"]["options"] == CANONICAL_OPTIONS
    assert INSTRUMENTS["phq-9"]["safety_item_index"] == 8
    assert INSTRUMENTS["gad-7"]["safety_item_index"] is None


def test_module_catalogue_covers_required_cbt_skills():
    ids = {module["id"] for module in module_catalog()}
    assert {"thought-record", "behavioural-activation", "grounding-5-4-3-2-1", "sleep-hygiene"} <= ids
    assert all(module["steps"] for module in module_catalog())


def test_plan_is_non_prescriptive_and_deduplicated():
    plan = plan_from_scores(
        {
            "phq-9": {"severity": "moderate", "flagged": False},
            "gad-7": {"severity": "severe", "flagged": False},
        },
        recurred_topics=["work", "family"],
    )
    ids = [module["id"] for module in plan["modules"]]
    assert len(ids) == len(set(ids))
    assert "thought-record" in ids
    assert "sleep-hygiene" in ids
    assert plan["escalation"]
    assert plan["disclaimer"]


def test_progress_summary_detects_improvement():
    assessments = [
        {"instrument": "phq-9", "score": 18, "created_at": "2026-01-01T00:00:00Z"},
        {"instrument": "phq-9", "score": 11, "created_at": "2026-01-15T00:00:00Z"},
    ]
    summary = progress_summary(assessments, [{"mood_score": 6}])
    assert summary["instruments"]["phq-9"]["direction"] == "improving"
    assert summary["instruments"]["phq-9"]["delta"] == -7
    assert summary["mood"]["average"] == 6
