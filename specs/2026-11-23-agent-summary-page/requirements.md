# Agent summary page — requirements

Roadmap phase **2.10 Agent summary page**: one read-only, printable page per agent — identity,
current position, computed age and seniority, contact details and the full dated timeline of
their file (`SOC-05`, `SOC-07`). Tenth phase of Milestone 2 (agent record, MVP).

Branch: `feature/agent-summary-page`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- Cahier des charges: `SOC-05`, a printable summary of the agent with their complete timeline;
  `SOC-07`, age and seniority computed from the birth and hiring dates; `CAR-10` and the
  retirement rule (30 years of career or 65 years of age) will reuse the same computation
  (Milestone 4 alerts).
- `missions.md`: "an HR officer finds any agent and reads their full dated history on one
  screen"; principle 3, history is never overwritten; principle 9, least privilege (the bank
  account is read by the pay profiles only); fixed rule, the 30-year count starts at the hiring
  date at ARPTC.
- `Q3` (does mise en disponibilité count toward seniority) is open; suspensions arrive in
  Milestone 3 with the "compte dans l'ancienneté" flag per suspension type.
- Already in place: `GET /api/agents/<id>/` returns identity, status, assignment and
  classification in force today, contact details, hiring date and the contract, assignment and
  classification histories (phases 2.1 to 2.4, 2.8); `GET /api/agents/<id>/evenements/` returns
  the events newest first with their kind and pieces (phase 2.7);
  `GET /api/agents/<id>/comptes-bancaires/` is read by the pay profiles (phase 2.5).
- Phase 2.8: rows of the Agents list open the agent's Pièces page; phase 2.9: hiring ends on
  the Pièces page.

## Scope

### In scope

1. **Age and seniority** computed by the server, in one module the alerts will reuse, and
   returned with the agent detail.
2. **The summary page** at `/agents/<id>`: header, current position, identity, contact details,
   bank account (pay profiles only) and the timeline.
3. **Entry points**: list rows open the summary; the summary links to the Pièces page and back.
4. **Printing**: a print stylesheet and an "Imprimer" button (browser print).
5. **User guide**: "Consulter la fiche d'un agent" with screenshots.

### Out of scope

| Item | Where it goes |
| --- | --- |
| Correcting identity, contact details, contracts or positions from the app | Milestone 3 and later phases; Django admin until then |
| Server-generated PDF with an ARPTC letterhead | Later, if the browser print is not enough |
| Suspensions and exits in the seniority and the timeline | Milestone 3 (`Q3`) |
| Dependants on the summary | Phases 2.12 to 2.14 add their section |
| Validation status of the record | Phase 2.11 |
| Salary, pay items | Milestone 6 |
| Photo of the agent | Later phase |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-11-23; the others
follow from the cahier des charges, `missions.md`, `tech-stack.md` and earlier phases.

### Age and seniority

| # | Decision | Reason |
| --- | --- | --- |
| D1 | Age and seniority are computed **by the server**, in `apps/agents/durees.py`, as pure functions of dates (`age_au(naissance, jour)`, `anciennete_au(agent, jour)`), never stored. **(asked)** | `SOC-07`; the retirement and seniority alerts (Milestone 4) need the same rule. |
| D2 | **Age** = completed years at the day. A 29 February birthday is reached on 1 March in a common year. | Usual reading of "completed years". |
| D3 | **Seniority** = years, months and days from the **hiring date** (start of the first contract) to the day; or to the end of the last contract when no contract is in force on the day and none starts later. Gaps between contracts count. `null` before hiring or without a contract. **(asked)** | Fixed rule: the count starts at the hiring date at ARPTC. Suspensions (`Q3`) wait for Milestone 3. |
| D4 | `GET /api/agents/<id>/` adds `age` (integer) and `anciennete` (`{"annees", "mois", "jours"}` or `null`), computed on today (the view's `aujourdhui`). The list is unchanged. | One call fills the page; the list stays light. |

### Timeline

| # | Decision | Reason |
| --- | --- | --- |
| D5 | The timeline is the events of `GET /api/agents/<id>/evenements/`, newest first: contracts (Engagement, Renouvellement), assignments (Mutation or part of the Engagement), classifications (Promotion, Avancement d'échelon or part of the Engagement). Rows of one event on the same day are grouped. | One source for events (phase 2.7); no second ordering rule. |
| D6 | Each row shows its effective date, kind, what changed (contract type and dates, unit and function, grade and échelon) and its pieces state ("complet", "n pièces manquantes"). The endpoint adds the fields the row needs when its label does not carry them. | `SOC-05`: the full timeline, with the proof behind each event (principle 4). |

### Screen

| # | Decision | Reason |
| --- | --- | --- |
| D7 | `/agents/<id>`, read-only. **Header**: name, matricule, status tag, age, seniority ("12 ans 3 mois"), hiring date. Then cards: **Poste actuel** (unit with its parents, function, grade and échelon, contract in force with its end and end of probation), **Identité**, **Coordonnées** (or "Non renseignées"), **Compte bancaire**, **Chronologie**. **(asked)** | One screen for the whole file. |
| D8 | The **Compte bancaire** card shows only when the user opens the `paie` module; the page then reads `comptes-bancaires/`. Others never request it. | Principle 9; bank account D18. |
| D9 | Rows of the Agents list open `/agents/<id>`. The summary has a "Pièces" button to `/agents/pieces?agent=<id>`, and the Pièces page a link back to the summary. Hiring still ends on the Pièces page. **(asked)** | The summary becomes the agent's home; attaching pieces stays where it is. |
| D10 | The route requires the `agents` module, like the list. An unknown id shows "Agent introuvable" with a link to the list. | Same access as the list (agent list D11). |
| D11 | **Print**: an "Imprimer" button calls the browser's print; a print stylesheet hides the menu, top bar and buttons, prints in light colours, keeps cards unsplit where possible, and adds a footer with the print date and the user. **(asked: browser print, no server PDF)** | `SOC-05` "imprimable" without a new library. |

## Open points

| Point | Assumption until answered |
| --- | --- |
| `Q3` — does mise en disponibilité count toward seniority? | No suspension exists yet; seniority runs from the hiring date (D3). |
| Do gaps between two contracts count toward seniority? | Yes (D3); to confirm with Gestion de carrière. |
| Should the printed summary carry an ARPTC letterhead or signature block? | No; plain print (D11). |

## Found during implementation

| # | Decision | Reason |
| --- | --- | --- |
| D12 | After the last contract has ended, seniority stops at the day **after** its last day: a contract from 1 January 2019 to 31 December 2022 gives exactly 4 years. | Contracts store the last day printed on the signed contract (`tech-stack.md`); that day counts in full. |
| D13 | Seniority months follow the same rule as birthdays (D2): a monthly anniversary on a day the month lacks falls on the 1st of the next month (31 January + 1 month = 1 March). No `dateutil` dependency. | One rule for age and seniority. |
| D14 | The agent detail also returns `contrat_actuel`, the contract in force today (`Agent.contrat_au`). | The Poste actuel card would otherwise repeat the contract date rule in the browser. |
| D15 | The theme store drops the dark class between `beforeprint` and `afterprint`, synchronously; the print stylesheet lives in `main.css` (`sy-no-print`, `sy-print-only`) and `AppShell.vue` (menu and top bar). | PrimeVue's dark tokens hang on the `dark` class; printing any page from the dark theme now gives a light page. |
| D16 | Links styled as buttons use PrimeVue `Button as="router-link"`. | Plain links with `p-button-*` modifier classes are not styled by PrimeVue 4. |
| D17 | The cards need at least 24rem each: one column at tablet width, two or more on a desktop, two on paper. | At 20rem the Identité card split the matricule over two lines at tablet width. |
