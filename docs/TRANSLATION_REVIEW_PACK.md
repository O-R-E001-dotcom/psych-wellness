# Translation and safety-language review pack

This pack gives reviewers the exact strings and crisis patterns that ship in the
product. **Do not machine-translate clinical or crisis wording.** Every row must
be reviewed by a native speaker and, for safety wording, by a licensed
clinician.

## Generated files

| File | Contents | Generator |
| --- | --- | --- |
| [`review/i18n-strings.csv`](review/i18n-strings.csv) | All 74 UI strings across `en-NG`, `pcm`, `yo`, `ha`, `ig` | `psych-chatbot-frontend/scripts/export_review_pack.mjs` |
| [`review/safety-patterns.csv`](review/safety-patterns.csv) | All 40 crisis and negation regex patterns from `core/safety.py` | `backend/scripts/export_safety_review.py` |

Regenerate after any string or pattern change:

```bash
cd psych-chatbot-frontend && node scripts/export_review_pack.mjs
cd ../backend && venv/Scripts/python.exe scripts/export_safety_review.py
```

## Review steps

1. **Native-speaker pass.** For each locale column, judge whether the wording is
   natural, respectful, non-jargon, and faithful to the English source. Set
   `native_speaker_verdict` to `approved` or `needs_change` and put the replacement
   in `suggested_wording`.
2. **Clinical pass.** For `safety.*`, `chat.consent*`, `clinical.*`, `privacy.*`
   and all rows in `safety-patterns.csv`, a clinician checks that the meaning is
   accurate and that no wording implies diagnosis, treatment or emergency
   response by the AI. Set `clinical_signoff`.
3. **Pattern checks.** For each regex in `safety-patterns.csv`, fill `locale`
   and provide at least one realistic `example_phrase`. Flag any phrase that
   could match ordinary conversation (false positive) or a real crisis that the
   pattern misses. Add a case to `backend/tests/fixtures/crisis_evalset.jsonl`
   for every decision. See `CRISIS_EVALUATION.md`.
4. **Apply changes.** Edit `psych-chatbot-frontend/src/i18n/config.js` and
   `backend/core/safety.py`, add tests, and regenerate the CSVs so the pack
   stays in sync.
5. **Sign off.** Record reviewer name and date in the CSV rows and in
   `docs/I18N_REVIEW.md`.

## Acceptance criteria

- No row has `pending` in either verdict column for a locale it applies to.
- Every safety pattern has a locale, an example phrase and a clinical verdict.
- Screening instruments (PHQ-9/GAD-7) remain **English only** until separately
  translated and validated; translated instruments are out of scope for this
  pack.
- `npm test`, `npm run lint`, `pytest` and the crisis evaluation all pass after
  changes.

## Status

_All rows are currently `pending`. Review has not started._
