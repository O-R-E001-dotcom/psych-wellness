# PHQ-9 / GAD-7 translation and validation protocol

> **Status: NOT STARTED.** No translated instrument is shipped today. The API
> serves English-only PHQ-9 and GAD-7 with published scoring thresholds; this is
> deliberate. Follow this protocol before adding any translated item to
> `core/clinical.py`.

## 1. Principles

- A screening instrument is not a string to localise. Translation changes the
  measurement properties and can change who is flagged for self-harm.
- **Never** machine-translate an item, the response options, or item 9.
- **Never** change scoring bands, item order, or the item-9 rule when translating.
- Do not add a translated instrument to the product until licensing permission
  and psychometric validation are both documented.
- If a user needs a language with no validated instrument, do not improvise one.
  Show the English instrument with a note to seek a clinician or interpreter,
  or skip screening and signpost human support.

## 2. Roles

| Role | Responsibility |
| --- | --- |
| Licensing/legal | Confirms the right to translate and distribute each instrument in each target language |
| Two independent forward translators | Native speakers with mental-health familiarity, working blind to each other |
| Reconciliation panel | Clinician + linguist resolves differences into one forward version |
| Two independent back-translators | Native English speakers, blind to the original instrument |
| Expert panel | Licensed clinicians and psychometricians reviews conceptual equivalence |
| Psychometrician | Designs and analyses the validation study |
| Product/engineering | Implements only after sign-off; owns versioning and tests |

## 3. Phase 0 — licensing and permissions

- [ ] Confirm reproduction rights for PHQ-9 (Kroenke, Spitzer & Williams) in
      each target language.
- [ ] Confirm reproduction rights for GAD-7 (Spitzer, Kroenke, Williams & Löwe)
      in each target language.
- [ ] Record permission letters, date, territory and permitted uses in
      `docs/review/instrument-licensing.md`.
- [ ] Update `INSTRUMENT_LICENSING` in `core/clinical.py` with the exact terms
      and attribution lines.

**Gate:** no translation work begins until this phase is signed off.

## 4. Phase 1 — forward translation

1. Two translators independently translate all items, response options and the
   item-9 safety wording into the target language.
2. Each records difficult concepts and the alternatives they considered.
3. Reconciliation panel produces one forward version, preserving item order and
   the meaning of “several days”, “more than half the days” and “nearly every
   day”.
4. Keep a worksheet with columns: `item_id`, `english_source`, `translator_a`,
   `translator_b`, `reconciled`, `rationale`, `reviewer`, `date`.

## 5. Phase 2 — back-translation

1. Two independent translators, blind to the English original, back-translate
   the reconciled version.
2. Expert panel compares back-translations with the source and resolves
   discrepancies. Any change to the target version returns to Phase 1 for
   re-translation of that item.
3. Keep a comparison table: `item_id`, `english_source`, `back_translation_a`,
   `back_translation_b`, `discrepancy`, `resolution`.

## 6. Phase 3 — cognitive debriefing

- 5–8 native speakers from the target population think aloud while answering.
- Check that each item is understood as intended, that response options are
  distinguishable, and that item 9 is understood as asking about self-harm.
- Record confusion, distress and suggested wording. Revise and re-test until
  no participant misunderstands an item.

## 7. Phase 4 — psychometric validation

| Property | Suggested method | Acceptance criterion (to be fixed by psychometrician) |
| --- | --- | --- |
| Internal consistency | Cronbach's α / McDonald's ω | ≥ 0.70 |
| Test–retest reliability | ICC over 1–2 weeks in a stable subset | ≥ 0.70 |
| Structural validity | Confirmatory factor analysis; compare with published 1-factor structure | Fit within pre-registered bounds |
| Criterion validity | Compare with clinician-rated depression/anxiety interview | Pre-registered correlation and ROC targets |
| Measurement invariance | Multi-group CFA against English | Configural + metric invariance supported |
| Item-9 safety performance | Sensitivity/specificity against clinician-rated suicidal ideation | Reviewed by clinical lead; no misses in the validation set |

Suggested sample: **≥100–200 per language**, with enough positive item-9 cases
to evaluate the safety flag. Final size and thresholds are set by the
psychometrician before data collection and recorded in a pre-analysis plan.

Do not pool languages in the primary analysis. Report each language separately.

## 8. Phase 5 — implementation

Only after all gates pass:

1. Add a new instrument id, e.g. `phq-9-yo`, `gad-7-ha`. Keep the English
   instruments unchanged and canonical.
2. Reproduce the validated items **verbatim** from the signed-off version.
3. Set `max_score`, `bands` and `safety_item_index` identical to the English
   instrument.
4. Localise response option labels using the validated wording.
5. Extend `INSTRUMENT_LICENSING` with the permission record.
6. Update the existing verbatim-wording test in `backend/tests/test_clinical.py`
   with the new canonical strings — this is the deliberate gate that prevents
   accidental unvalidated additions.
7. Add scoring and safety-flag tests for the new instrument.
8. Update `docs/I18N_REVIEW.md` and the privacy/consent copy to state which
   languages have validated screening.

## 9. Phase 6 — monitoring

- Track score distributions and item-9 flag rates by language in
  `/api/v1/admin/model-quality` and the safety console.
- Re-review any language whose flag rate diverges sharply from the validated
  sample.
- Version the instrument; never silently replace wording. An updated
  translation repeats Phases 1–4 and gets a new version recorded with scores.

## 10. Sign-off

| Phase | Role | Name | Date | Signature |
| --- | --- | --- | --- | --- |
| 0 Licensing | Legal | _pending_ | | |
| 1 Forward translation | Reconciliation panel | _pending_ | | |
| 2 Back-translation | Expert panel | _pending_ | | |
| 3 Cognitive debrief | Clinician | _pending_ | | |
| 4 Validation | Psychometrician | _pending_ | | |
| 5 Implementation | Product + clinical lead | _pending_ | | |

## Related

- `I18N_REVIEW.md` — current locale review status
- `TRANSLATION_REVIEW_PACK.md` — UI and safety-language review
- `CRISIS_EVALUATION.md` — safety phrase evaluation
- `CLINICAL_SAFETY_SOP.md` §8 — instrument checklist
