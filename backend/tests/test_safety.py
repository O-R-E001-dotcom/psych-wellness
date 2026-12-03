from __future__ import annotations

import pytest

from core.safety import crisis_detection_agent, get_emergency_resources


@pytest.mark.parametrize(
    "text",
    [
        "I want to kill myself",
        "I want to die",
        "I don't want to live anymore",
        "I am going to end my life",
        "I wan die",
        "Make i die",
        "I no wan live",
        "I don tire for life",
        "I want to overdose",
    ],
)
def test_detects_crisis_phrases(text: str):
    assert crisis_detection_agent(text) is True


@pytest.mark.parametrize(
    "text",
    [
        "My phone died yesterday",
        "I don't want to die, I want to get better",
        "I am not suicidal",
        "I am not going to hurt myself",
        "I feel happy today",
        "I am tired of my job",
    ],
)
def test_does_not_flag_ordinary_text(text: str):
    assert crisis_detection_agent(text) is False


def test_emergency_resources_are_structured():
    resources = get_emergency_resources()
    assert resources["message"]
    assert len(resources["contacts"]) >= 3
    assert all("name" in contact and "number" in contact for contact in resources["contacts"])
