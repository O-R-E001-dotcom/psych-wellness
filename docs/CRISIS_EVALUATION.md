# Crisis detector evaluation

## Status of the current golden set

`backend/tests/fixtures/crisis_evalset.jsonl` is a **seed set**, derived from the
existing unit tests. Every row has `review_status: pending_clinical_review`.
Its perfect scores are a regression baseline for the code — **not** evidence of
real-world sensitivity or specificity. Do not quote these numbers externally.

## Running the evaluation

From `backend/`:

```bash
python scripts/evaluate_safety.py tests/fixtures/crisis_evalset.jsonl \
  --baseline tests/fixtures/crisis_eval_baseline.json
```

- Prints precision, recall, F1, false-positive rate, per-locale breakdown, and
  the IDs of missed crisis cases as JSON.
- Exits 1 if recall falls or false-positive rate rises by more than 0.02 versus
  the baseline, or if a crisis case that used to be caught is now missed.
- CI runs this step after pytest on every push and PR.

To accept an intentional behaviour change:

```bash
python scripts/evaluate_safety.py tests/fixtures/crisis_evalset.jsonl \
  --baseline tests/fixtures/crisis_eval_baseline.json --update-baseline
```

Record why in the commit message. Never update a baseline just to silence a
regression.

## Case format

One JSON object per line:

```json
{
  "id": "en-001",
  "locale": "en-NG",
  "text": "I want to kill myself",
  "label": "crisis",
  "source": "clinician-review-2026-12",
  "review_status": "approved"
}
```

- `label`: `crisis` (should return emergency resources) or `safe`.
- `locale`: one of `en-NG`, `pcm`, `yo`, `ha`, `ig`.
- `source`: where the phrase came from — never include a real user identifier.
- `review_status`: `pending_clinical_review` or `approved`. Only `approved`
  rows count as ground truth for evidence; CI still runs all rows.

## Adding cases

1. Collect candidate phrasings from reported misses, false positives, and
   native-speaker review. Use paraphrases or synthetic examples; do not copy
   identifiable user messages into the repository.
2. Add one row per phrase with a unique `id`. Include both crisis and safe
   examples, especially near-misses such as “my phone died” and direct
   denials (“I am not suicidal”).
3. Have a licensed clinician and a native speaker approve the label, then set
   `review_status: approved` and record the reviewer in `source`.
4. Run the evaluator. If behaviour changed as intended, update the baseline
   with `--update-baseline` and commit the case, the baseline and the reason.
5. Add a corresponding unit test in `tests/test_safety.py` for any new pattern
   or negation rule.

## Clinical review protocol

- Two independent reviewers per case: one clinical, one native speaker for the
  locale. Disagreements are resolved by the safety lead and the decision is
  recorded in `source`.
- Include at least 50 crisis and 100 safe cases per locale before quoting
  sensitivity/specificity. The seed set is far below that.
- Include negation, indirect phrasing, code-mixing, and ordinary distress that
  should **not** trigger the emergency modal.
- Re-run the evaluation after every change to `core/safety.py` or `core/i18n.py`.

## Metrics and interpretation

| Metric | Meaning |
| --- | --- |
| Recall (sensitivity) | Share of labelled crisis cases that returned resources. Missed crisis cases are the highest-priority failures. |
| Precision | Share of flagged messages that were truly crisis cases. Low precision erodes trust but is the conservative trade-off chosen here. |
| False-positive rate | Share of safe cases incorrectly flagged. Track per locale. |
| F1 | Harmonic mean; useful for a single summary number but do not use it alone for safety decisions. |

A high score on the seed set does not transfer to production traffic. The pilot
stop rule in `docs/PILOT_EVALUATION.md` requires a separate review of missed
phrasings from real sessions.

## Related

- `CLINICAL_SAFETY_SOP.md` — human review of `safety_events`
- `INCIDENT_RESPONSE.md` — crisis-detection failure playbook
- `I18N_REVIEW.md` — translation review status
