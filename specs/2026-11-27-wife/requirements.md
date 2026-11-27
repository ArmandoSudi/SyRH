# Wife — requirements

Roadmap phase **2.12 Wife**: an agent's wife is recorded on a marriage certificate; the husband
of a female agent is never a dependant (`ADM-12`, `ADM-14`). Twelfth phase of Milestone 2 (agent
record, MVP) and the first dependant.

Branch: `feature/wife`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `ADM-12`: record an agent's wife when the marriage certificate is received; a female agent's
    husband is not a dependant.
  - `ADM-14`: refuse validating a dependant without its scanned piece.
  - `ADM-17`, `ADM-18`: validated dependants open family allowances (Milestone 6) and care
    vouchers (Milestone 7).
- **`missions.md`**:
  - lifecycle step 3, social evolution: wife and children, on proof of a civil-status document;
  - fixed rule: the proof for a wife is the marriage certificate;
  - principles 3 (history never overwritten), 4 (no proof, no validation) and 5 (who enters does
    not validate).
- **Already in place**:
  - the validation workflow (phase 2.11): operations, routing by function, approval rules per kind
    of operation, the "in force means validated" rule;
  - documents attached to events, required pieces per event kind (phases 2.6, 2.7);
  - the agent summary with its timeline (phase 2.10).
- **Next phases**: 2.13 adds children on the same pattern; 2.14 ends a dependant's status (death,
  divorce, a child's marriage, 25 years).

## Scope

### In scope

1. **The wife record** (`agents.Conjoint`): her identity and the date of the marriage, refused for
   a female agent, one wife per agent.
2. **A new event kind and operation type**, Mariage, with the marriage certificate as its required
   piece, under the 2.11 workflow.
3. **Entry by Administration du personnel**: a Dépendants card on the agent summary, with a form
   to add the wife and correct her while she is a draft or rejected.
4. **Display**: the wife on the summary, Mariage on the timeline and the Pièces page, her status
   in the workflow.
5. **Demo data and user guide.**

### Out of scope

| Item | Where it goes |
| --- | --- |
| Children | Phase 2.13 |
| End of the wife's status (death, divorce) and a remarriage | Phase 2.14 |
| Family allowances, care vouchers | Milestones 6 and 7 read validated dependants |
| A female agent's husband as a dependant | Never (`ADM-12`) |
| Several wives in force at once | Not built (see "Open points") |
| Correcting a validated wife | Django admin, as for the other records, until a correction phase |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-11-27. The others follow
from the cahier des charges, `missions.md`, `tech-stack.md` and earlier phases.

### The record

| # | Decision | Reason |
| --- | --- | --- |
| D1 | New model `agents.Conjoint`: agent, nom, postnom, prénom, date and place of birth, date of the marriage, and the 2.11 `operation`. Never deleted. **(asked)** | `ADM-12`; the same shape as the agent's identity. |
| D2 | Refused when the agent is a woman: « L'époux d'une agente n'est pas pris en compte comme dépendant. » Checked on the record and on the form. | `ADM-12`. |
| D3 | One wife per agent: a second one is refused, whatever the first one's status. **(asked: one in force at a time)** | Phase 2.14 adds the end of the status; the rule becomes "one without an end" then. |
| D4 | Dates: the marriage is not in the future, not before either spouse's birth; the wife's birth is not in the future. The agent never changes. | Plain consistency, as for the agent's identity. |

### Event and workflow

| # | Decision | Reason |
| --- | --- | --- |
| D5 | `Evenement.MARIAGE` (« Mariage ») and `TypeOperation.MARIAGE`; the event's date is the marriage date. `Conjoint` joins `MODELES_EVENEMENT` and `evenements_de()`. | One event protocol for every record (phase 2.7). |
| D6 | The demo and the initial reference data require the **Acte de mariage**, mandatory, for Mariage. | Fixed rule: the proof for a wife is the marriage certificate. |
| D7 | Creating a wife opens a Mariage operation in `brouillon`, authored by the user. She is a dependant only once validated (`validee()`); submission is refused while the certificate is missing; a submitted wife and her pieces are frozen. **(asked)** | 2.11 D13, D14, D16, D17; `ADM-14`. |
| D8 | The initial approval rule for Mariage is "no approval by the Direction RH". | `Q20` MVP assumption: dependants stop at the superior. |

### Entry and display

| # | Decision | Reason |
| --- | --- | --- |
| D9 | `agents.add_conjoint` and `agents.change_conjoint` go to Administration du personnel and its chef de service; every profile that opens Agents reads the wife. | `ADM-12` is an Administration du personnel requirement; Social will read dependants for care vouchers. |
| D10 | API: `POST /api/agents/<id>/conjoint/` creates her; `PATCH /api/agents/<id>/conjoint/<pk>/` corrects her while her operation is `brouillon` or `rejetee`. The agent detail returns `conjoint` with its operation, or `null`. | The form can correct a rejected entry without the admin (2.11 `Q25` assumption). |
| D11 | The agent summary gets a **Dépendants** card: the wife with her status tag, or "Aucun dépendant enregistré"; **Ajouter l'épouse** for those who may add, hidden for a female agent or when a wife exists; **Corriger** on a draft or rejected wife. Mariage appears on the timeline, with **Soumettre** for its author. **(asked)** | One place to read and enter the agent's dependants; 2.13 adds the children there. |
| D12 | The Pièces page lists Mariage with its required piece, like the other events. | Pieces are attached where they already are (phase 2.7). |

## Open points

| Point | Assumption until answered |
| --- | --- |
| Several wives (customary marriages) | One wife per agent (D3), as the Family Code recognises monogamous marriage; to confirm with the Direction RH. |
| Does the marriage need to fall during the agent's employment? | No: a wife married before the hiring is recorded with her real marriage date. |
| Which fields does pay need for the wife (profession, employer)? | None now; Milestone 6 adds what the allowances need. |

## Found during implementation

| # | Decision | Reason |
| --- | --- | --- |
| D13 | `Evenement.MARIAGE` and the demo requirement of the Acte de mariage (`AMA`) already existed (document types, phase 1.5); only `TypeOperation.MARIAGE` is new. | The reference data had listed the dependants' events ahead of time. |
| D14 | `Conjoint.agent` is a foreign key with a unique constraint on the agent, not a one-to-one field. | Phase 2.14 turns it into "one wife without an end" without changing the field. |
| D15 | The admin's Épouses page reads and corrects; a wife is added only on the agent page (inline) or in the app, both opening her operation. | A wife added elsewhere would escape the workflow. |
| D16 | The agent detail prefetches the wife with her operation: five queries instead of four, still fixed. | The Dépendants card reads it from the detail (D10). |
| D17 | Demo: the chef of Service Administration du personnel (`ARPTC/0015/2017`) joins the demo agents; `demo.personnel` is linked to `ARPTC/0007/2015` and `demo.chef-personnel` to her; `ARPTC/0001/2008` has a wife entered before the workflow, with her certificate. | The walkthrough needs the Administration du personnel circuit. |

