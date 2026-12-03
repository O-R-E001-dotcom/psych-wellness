from __future__ import annotations

import pytest

from core.i18n import (
    DEFAULT_LOCALE,
    LOCALES,
    crisis_payload,
    lexicon_emotion,
    locale_catalog,
    normalize_locale,
    system_instruction,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (None, DEFAULT_LOCALE),
        ("", DEFAULT_LOCALE),
        ("pcm", "pcm"),
        ("pidgin", "pcm"),
        ("yo-NG", "yo"),
        ("ha", "ha"),
        ("igbo", "ig"),
        ("en-GB", "en-NG"),
        ("fr-FR", DEFAULT_LOCALE),
        ("yo-NG;q=0.9, en;q=0.8", "yo"),
    ],
)
def test_normalize_locale(raw, expected):
    assert normalize_locale(raw) == expected


def test_every_locale_has_crisis_content():
    for code in LOCALES:
        payload = crisis_payload(code)
        assert payload["message"]
        assert len(payload["contacts"]) >= 3
        assert payload["language"] == code
        for contact in payload["contacts"]:
            assert contact["name"] and contact["number"]


def test_system_instruction_is_localised():
    instructions = {code: system_instruction(code) for code in LOCALES}
    assert len(set(instructions.values())) == len(LOCALES)
    assert "Pidgin" in instructions["pcm"]
    assert "Yoruba" in instructions["yo"]


def test_locale_catalog_has_native_labels():
    catalog = {entry["code"]: entry for entry in locale_catalog()}
    assert catalog["yo"]["native"] == "Yorùbá"
    assert catalog["ig"]["native"] == "Igbo"


@pytest.mark.parametrize(
    ("text", "locale", "expected"),
    [
        ("I dey cry, my heart dey pain me", "pcm", "sadness"),
        ("Ẹ̀rù ń bà mi gan-an", "yo", "fear"),
        ("Ina jin tsoro sosai", "ha", "fear"),
        ("Obi ụtọ dị m taa", "ig", "joy"),
        ("I got the job, I am so happy", "en-NG", "joy"),
    ],
)
def test_lexicon_detects_emotion_across_locales(text, locale, expected):
    hit = lexicon_emotion(text, locale)
    assert hit is not None
    assert hit[0] == expected
    assert 0.5 <= hit[1] <= 0.85


def test_lexicon_returns_none_when_nothing_matches():
    assert lexicon_emotion("The weather is ordinary today", "en-NG") is None
    assert lexicon_emotion("", "pcm") is None
