# Exit reasons — validation

How to know phase 3.9 is done and `feature/exit-reasons` can be merged. All parts must pass:
quality gates, automated tests for every acceptance criterion, the migration on existing data, the
access checks and the browser walkthrough **(asked)**.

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

## 2. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| M1 | A reason with none of the three flags is refused by the model and the database, with a French message. | D1 |
| M2 | A new reason applies to agents by default, not to interns or consultants. | D2 |
| M3 | Changing a flag edits the reason in place and writes an audit entry with the old and new value. | D3 |
| M4 | The API reads and writes the three flags; an editor saves them, the message comes back under the field. | D7 |
| S1 | An exit with a reason that does not apply to agents is refused on creation and on correction, under `motif`. | D5 |
| S2 | A validated exit keeps its reason after the reason stops applying to agents. | D5, D6 |
| S3 | The « Sortie » dialog lists only the reasons open on the day that apply to agents, and still shows an existing exit's reason. | D6 |
| S4 | The « Motifs de sortie » list shows the population tags; the edit dialog shows the three checkboxes. | D7 |
| D1′ | `create_demo_sorties` creates the new reasons once, run twice without duplicates. | D9 |

## 3. Migration on existing data **(asked)**

On a database loaded with the demo data before the branch (`create_demo_sorties`, the demo exit
of 3.6):

1. `migrate` runs without error.
2. Every existing reason applies to agents only; the demo exit keeps its reason and its state.
3. `makemigrations --check` reports nothing.

## 4. Access checks **(asked)**

| # | Check |
| --- | --- |
| P1 | Gestion de carrière and the Administrateur système change the flags; every other profile gets `403` on writes. |
| P2 | Every profile that opens Référentiels reads the flags; anonymous gets `401`. |
| P3 | Only Gestion de carrière records an exit; the refusal of D5 reaches it, other profiles get `403` first. |

## 5. Browser walkthrough **(asked)**

On the dev servers with the demo data, Claude runs and screenshots:

1. As `demo.carriere`, Référentiels › Sorties et suspensions: the new reasons with their tags;
   untick every flag of one and see the message; tick « Stagiaires » on Licenciement and save.
2. As `demo.carriere`, an agent's Carrière card › « Enregistrer la sortie »: the list holds the
   agents' reasons and neither « Fin de stage » nor « Fin de consultance »; record a Licenciement.
3. As `demo.auditeur`, the same list read-only.

Each step passes with no error in the browser console or the server log.
