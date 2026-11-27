# End of dependant status — requirements

Roadmap phase **2.14 End of dependant status**: a dependant stops being one on a death, a divorce,
a child's marriage, or when a child reaches 25 completed years, with no extension (`ADM-15`,
`ADM-16`, `Q1`). Fourteenth phase of Milestone 2 (agent record, MVP), after the wife (2.12) and
the children (2.13).

Branch: `feature/end-of-dependant-status`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `ADM-15`: record the end of dependant status: death, divorce, a child's marriage, a child
    reaching 25 completed years;
  - `ADM-16`: warn before a child reaches 25 completed years, when it stops being a dependant
    whatever the reason (no extension for studies), and remove it from family allowances and care
    vouchers;
  - `ADM-14`: no validation without the scanned piece;
  - `TRA-04`: the age limit of a child is one of the deadlines notified (in-app and email,
    phase 4.4).
- **`questions-ouvertes.md`**, `Q1`: a child is a dependant until 25 completed years; a child who
  marries is no longer one.
- **Already in place**:
  - the wife and the children as event records under the 2.11 workflow, on the **Dépendants**
    card;
  - `Evenement.FIN_DEPENDANCE` (« Fin de qualité de dépendant »), with the Acte de décès (`ADC`)
    and the Jugement de divorce (`JDV`) both optional in the demo: document types D4 leaves to
    this phase the check of the right one for the cause;
  - the general parameter `age_limite_enfant` (25 in the demo).
- **Next phase**: 2.15 imports existing agents and dependants.

## Scope

### In scope

1. **The end record** (`agents.FinDependance`): which dependant, the cause (death, divorce, a
   child's marriage) and its date, under the 2.11 workflow, with the piece of its cause.
2. **The 25-year end, automatic**: a child stops being a dependant the day it reaches the age
   limit, with no entry.
3. **Dependants in force on a day**: one reading for later milestones, which drops ended
   dependants and children past the limit.
4. **A remarriage** once the previous wife's status has ended.
5. **Entry and display**: **Fin de qualité** on each dependant of the Dépendants card, ended
   dependants shown apart, the event on the timeline and the Pièces page.
6. **The warning**: a list of children who reach the limit in the next 90 days.
7. **Demo data and user guide.**

### Out of scope

| Item | Where it goes |
| --- | --- |
| Notifications in the application and by email | Phase 4.4 reads the same deadlines |
| Removing the dependant from allowances and care vouchers | Milestones 6 and 7 read the dependants in force |
| The agent's own death or exit and its effect on dependants | The exit phase |
| Reinstating an ended dependant | Not built; the Django admin corrects a wrong entry |
| An entry for the 25-year end | Not built: the end is automatic **(asked)** |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-11-27. The others follow
from the cahier des charges, `missions.md`, `tech-stack.md` and earlier phases.

### The record

| # | Decision | Reason |
| --- | --- | --- |
| D1 | New model `agents.FinDependance`: agent, either a wife (`conjoint`) or a child (`enfant`), never both, the cause (`motif`: `deces`, `divorce`, `mariage_enfant`), the date of the end, and the 2.11 `operation`. Never deleted. **(asked)** | `ADM-15`; one record shape for every cause. |
| D2 | Causes by dependant: death for either; divorce for a wife only; marriage for a child only. | A divorce ends a marriage; a child's marriage is `Q1`. |
| D3 | One end per dependant; the dependant belongs to the agent; it must be validated before it can end. | An unvalidated dependant was never one: correct or leave the draft instead. |
| D4 | The date is not in the future and not before the dependant's start (the marriage for a wife, the birth for a child). | Plain consistency. |
| D5 | The piece of the cause is mandatory, fixed in code: Acte de décès for a death, Jugement de divorce for a divorce, Acte de mariage for a child's marriage. The other optional pieces of the event can still be attached. | Document types D4: the event cannot say which piece, the cause does. |

### Workflow and the dependants in force

| # | Decision | Reason |
| --- | --- | --- |
| D6 | `TypeOperation.FIN_DEPENDANCE`; the event is `Evenement.FIN_DEPENDANCE`, dated on the end. Creating an end opens its operation in `brouillon`; submission is refused without the piece of D5; a submitted end is frozen. **(asked)** | 2.11 D13, D14, D16, D17. |
| D7 | The initial approval rule for Fin de qualité de dépendant is "no approval by the Direction RH". | As for adding a dependant (2.12 D8, 2.13 D9). |
| D8 | A dependant is in force on a day when it is validated, has no validated end on or before that day, and, for a child, is under the age limit on that day. `Agent.conjoint_a_charge(jour)` and `Agent.enfants_a_charge(jour)` read it, from prefetched rows when present. | The one rule Milestones 6 and 7 will read; an end under validation leaves the dependant in force (2.11 D14). |
| D9 | The 25-year end needs no entry: the child stops counting the day it reaches `age_limite_enfant` (read on that day). Without a value of the parameter, no automatic end. **(asked)** | `Q1`: no extension, whatever the reason; nothing to prove. |
| D10 | A new wife is allowed once every earlier wife has a validated end, and the new marriage is after that end; the database constraint "one wife per agent" goes. | 2.12 D3 announced it; the model checks what the database cannot. |

### Entry and display

| # | Decision | Reason |
| --- | --- | --- |
| D11 | `agents.add_findependance` and `agents.change_findependance` go to Administration du personnel and its chef de service; every Agents reader sees the ends. | Same profiles as the dependants (2.12 D9, 2.13 D11). |
| D12 | API: `POST /api/agents/<id>/fins-dependance/` records an end; `PATCH /api/agents/<id>/fins-dependance/<pk>/` corrects it while `brouillon` or `rejetee`. The wife and each child in the agent detail carry their `fin` (with its operation) or `null`, and a child its `date_limite` (the day it reaches the limit). | The card reads everything from the detail. |
| D13 | The Dépendants card: **Fin de qualité** on a validated dependant without an end, for those who may add; an ended dependant shows its cause and date, muted, with the end's status while it is pending; a child past the limit shows « 25 ans révolus le … ». **(asked)** | One place for the agent's dependants. |
| D14 | `GET /api/agents/echeances-enfants/?jours=90` lists the children in force who reach the limit within the days asked, soonest first, with their agent; a **Enfants atteignant 25 ans** card on the dashboard shows it to the readers of children. **(asked)** | `ADM-16` until phase 4.4 notifies it. |
| D15 | The timeline shows the end as « Fin de qualité de dépendant » with the dependant and the cause; the Pièces page lists it with the piece of its cause. | Phases 2.7 and 2.10. |

## Open points

| Point | Assumption until answered |
| --- | --- |
| How many days ahead to warn before 25 years | 90 days, a parameter of the request; phase 4.4 may make it a setting. |
| Does a child's end at 25 fall on the birthday or at the end of the month? | On the birthday (25 completed years); pay may round it in Milestone 6. |
| A wife's death: does the agent need another piece (an inheritance file)? | No: the death certificate only. |

## Found during implementation

| # | Decision | Reason |
| --- | --- | --- |
| D16 | The agent detail returns every wife as `conjoints` (by marriage date), in place of the single `conjoint`. | After a remarriage, an agent has an ended wife and a current one. |
| D17 | `FinDependance.conjoint` and `.enfant` are one-to-one fields, so each dependant reads its end as `fin` and the database refuses a second end. | D3 without a separate unique constraint. |
| D18 | The piece of the cause is added to the event's pieces by code even when the reference data does not list it for the event (the Acte de mariage for a child's marriage). | D5: the cause decides, not the reference data. |
| D19 | The dependant API ignores DRF's own unique validators; the model's rules answer with their French messages. | DRF's English-style "already exists" message came before the model's. |
| D20 | Ended dependants stay in the card's list, in grey with the cause and date, rather than in a separate list. | One list keeps the wife and children in order and the labels aligned (2.13 D19). |
| D21 | The dashboard card sits at the top, above the "Données de démonstration" label, as the dashboard's first real data. | The rest of the dashboard is still a design preview. |
| D22 | Demo: `ARPTC/0005/2012` has a wife divorced in 2021 with her judgment; `ARPTC/0003/2010` has a son who reaches 25 45 days after the command first runs. | The card, the divorced wife and remarriage show in the demo and the screenshots. |
