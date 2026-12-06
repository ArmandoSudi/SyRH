# Absences — plan

Task groups for roadmap phase 5.2, in this order:

1. the record, its rules and the « Maladie » correction;
2. the circuit, cancel and shorten, and the API;
3. the « Absences » section on the agent's fiche;
4. the « Absences » page;
5. demo data, user guide and walkthrough;
6. wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own. Reuse the agent event pattern of `Sanction`
(`DecisionAgent`, `check_operation_libre`, `check_apres_sortie`, `PieceJointe`, the operation
link), its serializer, views and fiche section, and the list pattern of the « Pièces des
agents » page.

## 1. The record, its rules and the « Maladie » correction

1. `agents.Absence` (D1 to D7, D12 to D14): fields, constraints (last day not before the first,
   actual end within the absence, cancellation fields together), `clean()` with the type open on
   the first day, maximum duration, no overlap, in service; never deleted.
2. `absence` in `TypeOperation` and `MODELES_EVENEMENT`; `TypeAbsence.RELATION = "absences"`
   (D8).
3. Data migration for `MAL` (D18).
4. Admin entry, read only.
5. Tests (validation A1, A4, A6).

## 2. The circuit, cancel and shorten, and the API

1. Submitting an absence creates its operation; validation and rejection through the existing
   services; the piece check at submit (D4); a type without validation recorded validated (D11).
2. Cancel (D13) and shorten (D14) as actions on a validated absence.
3. Permissions for Administration du personnel and its chef (D9) in `accounts/roles.py`; readers
   (D10).
4. API: the agent's absences (list, create, edit a draft, submit, cancel, shorten) and the
   cross-agent list with its filters (D17), pieces through the existing document endpoints.
5. Tests (validation A2, A3, A5).

## 3. The « Absences » section on the agent's fiche

1. API client and types; the section (D16): list, « Ajouter une absence » dialog (type, dates,
   reason, piece upload or choice), row actions; the length in days; status tags; the piece
   shown or « Pièce confidentielle ».
2. Specs.

## 4. The « Absences » page

1. Route and menu entry for readers (D10); filters, pagination, link to the fiche (D17).
2. Specs.

## 5. Demo data, user guide and walkthrough

1. `create_demo_absences`: a validated congé annuel, a maladie with its certificat (validated),
   a mission pending with its ordre de mission, a draft, a rejected one, a cancelled one and a
   shortened one, on agents in service.
2. User guide: « Record an absence » under Agents and the « Absences » page, with screenshots;
   `user-guide.html` rebuilt.
3. Walkthrough on the scratch servers (validation section 3).

## 6. Wrap-up

1. Findings recorded in `requirements.md`.
2. Tick 5.2 in `specs/roadmap.md`; tech stack if something changed.
3. Run the changelog skill. Merging into `main` stays the user's call.
