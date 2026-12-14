export const PRIVACY_POLICY = `
# Privacy Policy
**Last updated: February 2026**

SoulSync AI is a wellness support tool, not a medical provider. This policy explains what we collect, why, and the choices you have.

## 1. Data we collect
- Account data: email address and authentication identifiers handled by Supabase.
- Wellness data you choose to share: chat messages, detected emotion labels, gratitude journal entries, and mood scores.
- Safety events: when a message appears to describe a crisis, we record a limited event so a human can review it.
- Technical data: request timestamps and error logs. We do not sell your data.

## 2. How we use it
- To provide the chat and journal features.
- To keep the service safe, including crisis detection and human review of safety events.
- To improve response quality using aggregated, de-identified data where you have consented.

## 3. AI processing
Messages are processed by Google Gemini to generate responses and by a local emotion model to classify emotion. We configure providers not to train global models on your data. Do not include information you do not want processed by a third-party AI provider.

## 4. Storage and security
Data is stored in Supabase (PostgreSQL) with row-level security so one user cannot access another user's rows. Data is encrypted in transit. The service-role key is held only on the server and is never shipped to the browser.

## 5. Retention
We keep chat and journal data while your account is active. You can export or delete your account at any time. Safety events may be retained for a limited period for clinical governance and legal compliance.

## 6. Your rights
Under the Nigeria Data Protection Act 2023 you may request access, correction, export, or deletion of your data. Use the export/delete controls in the app or contact us at privacy@soulsync.example. When you first accept the in-app notice, we record the consent version and method in our database; clearing browser storage alone does not withdraw that consent.

## 7. Children
SoulSync is not intended for children under 18 without a parent or guardian. If you are under 18, please use the service with a trusted adult.

## 8. Emergencies
SoulSync is not an emergency service. If you are in immediate danger, contact local emergency services or one of the crisis lines shown in the app.

## 9. Changes
We will update this policy as the product changes and will notify you of material changes.

## 10. Contact
privacy@soulsync.example
`;
