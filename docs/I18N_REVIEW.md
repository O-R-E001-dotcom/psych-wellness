# Localization review

SoulSync ships five locales: `en-NG`, `pcm` (Nigerian Pidgin), `yo` (Yoruba),
`ha` (Hausa) and `ig` (Igbo).

## Where strings live

| Layer | File | Notes |
| --- | --- | --- |
| UI chrome | `psych-chatbot-frontend/src/i18n/config.js` | Same keys in every locale; English is the fallback |
| Crisis message + contacts | `backend/core/i18n.py` | Numbers are Nigeria-wide |
| System prompt per locale | `backend/core/i18n.py` | Sets reply language and tone |
| Safety keywords | `backend/core/safety.py` | Patterns for all five languages |

## Status

| Content | Status | Reviewer |
| --- | --- | --- |
| UI labels (nav, chat, disclaimers) | First pass complete | Pending native review |
| Crisis message and contact labels | First pass complete | Pending clinical review |
| System prompts | First pass complete | Pending clinical review |
| Safety keywords | Seeded with common phrases | Pending native review |
| Emotion lexicon (`EMOTION_LEXICON`) | Seed vocabulary per language | Pending native review |
| PHQ-9 / GAD-7 items | English only | **Do not translate** without a licensed Yoruba/Hausa/Igbo instrument version |

## Rules

1. **Never machine-translate screening instruments.** Validated translations
   must come from the instrument publisher or a published validation study.
   Until then, show the English items with a note that a translated version is
   being validated.
2. **Clinical and crisis wording needs a clinician who is a native speaker.**
   Two independent reviewers sign off before a public pilot.
3. **Keep locale codes identical** between `core/i18n.py` and the frontend so
   the reply language and the UI language cannot diverge.
4. **Fallback is explicit.** A missing key falls back to English; a missing
   locale falls back to `en-NG`. Both are visible in review, not silent.
6. **The emotion model is English-only.** Non-English text is matched against
   `EMOTION_LEXICON` first; unmatched text falls back to the English model with
   a 0.6 confidence penalty. Expand the lexicon as review turns up misses.
5. **Numbers are verified quarterly.** Crisis lines change; the admin console
   can update `crisis_resources` without a deploy.

## Adding a locale

1. Add the code to `LOCALES` in `core/i18n.py` and to the frontend `LOCALES`.
2. Add the system prompt, crisis message and contacts (with a named reviewer).
3. Add safety patterns for the language, plus tests in `tests/test_safety.py`
   and `tests/test_i18n.py`.
4. Add the UI dictionary and run `npm run lint && npm run build`.
