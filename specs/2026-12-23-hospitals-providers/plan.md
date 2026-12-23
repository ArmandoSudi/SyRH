# Hospitals and providers — plan

Three groups, one commit each, its tests passing. **(asked)** Decision numbers refer to
[`requirements.md`](requirements.md).

## 1. Backend: data, rules, access and API

1. The app `apps/social`: `Prestataire` and `Convention`, their constraints and French messages (D1 to D5, D7, D9, D10).
2. The phone rule of the contact details, shared from one place (D6).
3. The state of a provider and « under agreement on a day » (D8, D11).
4. The permissions of Social, its chef and the Direction RH; the audit (D12, D14).
5. The API: list, card, creation with a first agreement, corrections, a new agreement (D15, D19).
6. Tests: each constraint, also bypassing the model; each profile; the number of queries.

## 2. The screen

1. « Social » with its tabs, in place of the page « à venir » (D16).
2. The list, its filters, its loading, empty and error states (D17).
3. The card and its agreements (D18).
4. The forms: a provider with its first agreement, a correction, a renewal, the errors beside their field (D19).
5. No button for the Direction RH (D12).

## 3. Demo data, guide and wrap-up

1. `create_demo_prestataires` (D20).
2. User guide with screenshots, `Q13` completed, role matrix, `tech-stack.md`, roadmap (D21).
3. Every check of [`validation.md`](validation.md), the findings, the changelog.
