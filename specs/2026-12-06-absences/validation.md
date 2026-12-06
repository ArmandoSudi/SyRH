# Absences — validation

How to know phase 5.2 is done and `feature/absences` can be merged. All parts must pass: quality
gates, automated tests for every acceptance criterion, the walkthrough and the documentation.

Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six, from [`tech-stack.md`](../tech-stack.md), green on the branch tip:

| Check | Command |
| --- | --- |
| Backend tests | `cd backend && uv run python manage.py test` |
| Backend lint and format | `cd backend && uv run ruff check . && uv run ruff format --check .` |
| No missing migration | `cd backend && uv run python manage.py makemigrations --check` |
| Frontend tests | `cd frontend && npx vitest run` |
| Frontend lint | `cd frontend && npm run lint` |
| Frontend type-check and build | `cd frontend && npm run build` |

## 2. Acceptance criteria **(asked)**

Each criterion is covered by at least one automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | **Type rules**: a type closed on the first day, a last day before the first, an absence longer than the type's maximum (in days and in months), an overlap with another live absence of the agent, and a day outside the contract, after the exit or during a suspension are each refused with a French message on the field; rejected and cancelled absences do not block; a shortened one blocks only to its actual end. | D2 to D7 |
| A2 | **Piece**: a draft without the required piece is saved; submitting it is refused until a document of the type's document type is attached; a type without a piece submits without one. | D4 |
| A3 | **Circuit and lifecycle**: submit, validate and reject through the circuit, the author never validating; a type without validation is stored validated, with no operation, after the same checks; a validated absence is cancelled with a reason and shortened to an actual end within its dates, neither allowed on a draft or pending one; each step writes an audit entry; no delete (`405`). | D9, D11 to D14 |
| A4 | **Fixed type rules**: once an absence uses a type, changing its pay effect, piece, duration or flags is refused; its name may still be corrected. | D8 |
| A5 | **Access**: only Administration du personnel and its Chef de service create, submit, cancel and shorten (others `403`, anonymous `401`); agent file readers list absences, on the fiche and the page with its filters; a confidential certificat médical opens only for its groups, others see that a piece is attached. | D9, D10, D15, D17 |
| A6 | **Maladie correction**: after `migrate`, the open `MAL` is « Retenue sur salaire »; the migration leaves `MAL` alone when it was changed by an editor or is already used. | D18 |
| A7 | **The screens**: the fiche section lists, adds, submits, cancels and shortens, and is read only for readers; the page filters and links to the fiche; the API's errors show under the fields. | D16, D17 |

## 3. Walkthrough on the scratch servers **(asked)**

On the scratch database with the demo data, backend and frontend running:

1. As Administration du personnel: on an agent's fiche, add a maladie without its certificat;
   the draft saves, submitting is refused; attach the certificat and submit.
2. As the author's superior: validate it; as the author, the validate button is absent.
3. Add an absence overlapping it, and one longer than the type allows: both refused in French.
4. Record an absence of a type set to « Sans validation »: it is validated at once.
5. Shorten the validated maladie, then cancel another validated absence with a reason; both show
   in the audit log.
6. The « Absences » page: filter by type, service, period and status; a row opens the fiche.
7. As a reader outside Social: the certificat shows as confidential; no add or action buttons.
8. Dark theme and phone width.

## 4. Documentation **(asked)**

- `docs/user-guide.md`: recording absences on the fiche and the « Absences » page, with
  screenshots; `user-guide.html` rebuilt.
- `specs/roadmap.md`: 5.2 ticked; `specs/tech-stack.md` if something changed.
- `CHANGELOG.md`: through the changelog skill.
- Findings recorded in `requirements.md`.
