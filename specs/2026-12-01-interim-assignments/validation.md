# Interim assignments — validation

How to know phase 3.3 is done and `feature/interim-assignments` can be merged. All parts must pass:
quality gates, automated tests for every acceptance criterion, the access checks and the
end-to-end browser walkthrough. **(asked)**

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

### The record

| # | Criterion | Decision |
| --- | --- | --- |
| R1 | An interim is saved with its post, period and decision, audited with its author, never deleted; half a decision and an end before the start are refused by the model and the database. | D1, D5, D7 |
| R2 | A function below chef de bureau, or a unit or function closed on the start date, is refused on its field. | D2 |
| R3 | The replaced holder is the post's holder on the start date; a vacant post is accepted with none; correcting a draft recomputes it; the API ignores a value sent for it. | D3 |
| R4 | Holding one's own post by interim is refused. | D4 |
| R5 | Retroactive and future periods accepted; a period outside the agent's contract refused; a decision in the future refused. | D5 |
| R6 | A second interim on the same post, or for the same agent, over an overlapping period is refused, naming the other; adjacent periods are accepted. | D6 |
| R7 | An interim entered through the workflow without its decision is refused; rows outside it need none. | D7 |
| R8 | The 3.2 one-holder tests still pass after the holder lookup is factored out. | — |

### Event, workflow and API

| # | Criterion | Decision |
| --- | --- | --- |
| E1 | An interim opens an Intérim operation in `brouillon`; submission without the Décision is refused; validation by the superior ends it, with no approval step. | D8 |
| E2 | The timeline shows the Intérim with its post, replaced holder, period and decision. | D9 |
| E3 | `en_vigueur` returns an interim only once validated, from its start day to its end day inclusive. | D10 |
| A1 | The endpoint lists the agent's interims as holder and as replaced holder; create and correct return per-field French errors; a submitted row cannot be changed. | D13, D14 |

### The circuit hand-over

| # | Criterion | Decision |
| --- | --- | --- |
| C1 | An entry waiting for the replaced holder is validated by the interim holder from the start date, by the replaced holder again the day after the end date; the replaced holder cannot validate it during the period. | D11 |
| C2 | A pending or rejected interim changes nothing in the circuit. | D10, D11 |
| C3 | An interim of a vacant post fills it; an interim directeur approves for the Direction RH. | D11 |
| C4 | When the interim holder is the author, the entry goes to the next superior; the interim holder's own entries go to their own post's superior. | D12 |

### Screens

| # | Criterion | Decision |
| --- | --- | --- |
| S1 | The Carrière card shows Postes, Classements and Intérims; the replaced holder's card shows "Remplacé par …"; an interim in force today is tagged "en cours". | D14 |
| S2 | "Nouvel intérim" and corrections appear by permission; the dialog offers only functions of level ≥ 2 open on the start date, shows the replaced holder (or "poste vacant") and the server's messages under their fields. | D13, D14 |
| S3 | The summary shows the interim in force today next to the current position. | D15 |

## 3. Access checks **(asked)**

| # | Check |
| --- | --- |
| P1 | Gestion de carrière creates and corrects; every other profile gets `403` on writes. |
| P2 | Readers of the agent record read the interims; anonymous gets `401`. |
| P3 | The author cannot validate their own interim; their superior can. |
| P4 | Every create, correction and decision is in the audit log with its author. |

## 4. Browser walkthrough, end to end **(asked)**

On the **scratch servers** (`backend-scratch` and `frontend-scratch`, database `syrh_walkthrough`,
rebuilt with `migrate`, `create_demo_users`, `create_demo_sorties` and `create_demo_agents`), so
the dev database is left as it is. **(asked)** Light and dark themes, a screenshot per step:

1. As `demo.carriere`, open an agent's summary: the Carrière card shows Postes, Classements and
   Intérims.
2. "Nouvel intérim": an attaché de bureau function is not offered; the agent's own post is
   refused; an overlapping interim on the same post is refused, naming it.
3. Record an interim of `demo.chef-bureau-carriere`'s post with its decision, starting today;
   the replaced holder is shown. Attach the Décision on the Pièces page, submit.
4. As the superior shown in Validations, validate it.
5. Back on the summary: the interim is tagged "en cours", the summary shows it next to the
   position, the timeline shows the Intérim; the replaced holder's card shows "Remplacé par …".
6. **Circuit hand-over** **(asked)**: an entry by `demo.carriere` submitted before the interim
   now appears in the interim holder's Validations and no longer in
   `demo.chef-bureau-carriere`'s; sign in as the interim holder and validate it.
7. At phone width, the card and dialog work without horizontal scroll.
