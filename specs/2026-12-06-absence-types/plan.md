# Absence types — plan

Task groups for roadmap phase 5.1, in this order **(asked)**:

1. the table, its API and the seed;
2. the Référentiels tab « Absences »;
3. demo data, user guide and walkthrough;
4. wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own. Reuse the flat reference list pattern of
`TypeSanction` (`DocumentRules`, `RegleFixeMixin`, `closing_after_opening`, `unique_per_period`,
`NO_DELETE`), its serializer, viewset and audit, and the Référentiels tab of « Sanctions et
distinctions ».

## 1. The table, its API and the seed

1. `referentiels.TypeAbsence` (D1 to D7): the fields, the `effet_paie` and `unite_duree`
   choices, check constraints (positive duration, duration and unit together, a type counting
   against leave is paid), the optional document within its period, the fixed rules for 5.2.
2. Django admin entry, read through the usual `BaseModelAdmin`.
3. Serializer and viewset `/api/referentiels/types-absence/` with the Référentiels permissions
   (D10), the closed types on `?fermes=1` as the other lists do.
4. Data migration: the document types `CMD` and `ODM` if missing (D9), then the seven types (D8).
5. Tests (validation A1 to A4).

## 2. The Référentiels tab « Absences »

1. API client and types; the tab in `ReferentielsView` (D11): list, add, edit, close, closed
   types on demand; the effect, unit and document as selects; French errors from the API.
2. Specs: list, form, validation messages, read-only for readers.

## 3. Demo data, user guide and walkthrough

1. `create_demo_pieces`: `ODM` « Ordre de mission » next to `CMD`, so the demo list matches the
   seed.
2. User guide: a « Types d'absence » subsection in Référentiels, with the pay effects explained;
   screenshots; `user-guide.html` rebuilt.
3. Walkthrough on the scratch servers (validation section 3).

## 4. Wrap-up

1. Findings recorded in `requirements.md`.
2. Tick 5.1 in `specs/roadmap.md`; tech stack if something changed.
3. Run the changelog skill. Merging into `main` stays the user's call.
