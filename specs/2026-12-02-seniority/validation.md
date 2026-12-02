# Seniority — validation

How to know phase 3.5 is done and `feature/seniority` can be merged. All parts must pass: quality
gates, automated tests for every acceptance criterion and the browser walkthrough. **(asked)**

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
| C1 | Without suspensions, seniority is unchanged from 2.10, gaps between contracts included. | D1, D4 |
| C2 | A validated mise en disponibilité stops seniority from its first day to the day before its validated reprise, past the planned end included; its renewals too. | D2, D3 |
| C3 | A validated détachement does not stop it. | D2 |
| C4 | Pending or rejected suspensions and reprises change nothing. | D3 |
| C5 | Days before the hiring date or after the last contract's end are not taken out twice. | D4, D5 |
| C6 | Correcting a type's flag in place changes the result for its past suspensions. | D6 |
| C7 | The reference date is the hiring date moved by the days not counted; the next annuité is its next anniversary; « suspendue » while a suspension that does not count is in progress. | D5, D7 |
| C8 | The 30-year career reads the same computation. | D8 |
| C9 | The agent detail returns the new fields, at a fixed number of queries; the summary shows the days not counted and the next annuité or « Annuité suspendue ». | D9 |

## 3. Browser walkthrough **(asked)**

On the **scratch servers** (`backend-scratch` and `frontend-scratch`, database `syrh_walkthrough`,
rebuilt with `migrate`, `create_demo_users`, `create_demo_sorties` and `create_demo_agents`).
Light and dark themes, a screenshot per step:

1. **Disponibilité stops it** **(asked)**: open Ngalula (ARPTC/0010/2020, en disponibilité): the
   seniority is net of the suspended time, shown underneath, with « Annuité suspendue ».
2. **Détachement counts** **(asked)**: open Kahindo (ARPTC/0008/2016, détachée): the seniority
   runs from her hiring date, no day taken out, with her next annuité.
3. **Next annuité** **(asked)**: open an agent without suspension: the next annuité is the next
   anniversary of the hiring date.
4. **Flag change applies** **(asked)**: as `demo.carriere`, in Référentiels → Sorties et
   suspensions, correct DETA to « ne compte pas »: Kahindo's seniority now shows days taken out
   and « Annuité suspendue »; correct it back.
5. At phone width, the header stays readable without horizontal scroll.
