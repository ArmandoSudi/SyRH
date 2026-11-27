# Children — requirements

Roadmap phase **2.13 Children**: each child of an agent, male or female, is recorded on a birth
certificate, with no maximum number (`ADM-13`, `ADM-17`, `Q34`). Thirteenth phase of Milestone 2
(agent record, MVP) and the second dependant, on the pattern of phase 2.12.

Branch: `feature/children`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `ADM-13`: record each child when its birth certificate is received;
  - `ADM-14`: refuse validating a dependant without its scanned piece;
  - `ADM-17`: the number of children recorded as dependants is not limited;
  - glossary: a dependant is an agent's wife, or a child of an agent **or of a female agent**.
- **`questions-ouvertes.md`**:
  - `Q1`: a child is a dependant until 25 completed years, with no extension for studies;
  - `Q34`: no maximum number of dependant children; at most six children receive the school
    bonus (Milestone 6);
  - circuits table: adding a child is entered by Administration du personnel with the birth
    certificate, validated by the chef de service, with no approval by the Direction RH.
- **`missions.md`**: fixed rule, the proof for a child is the birth certificate; principles 3, 4
  and 5.
- **Already in place**:
  - the validation workflow (phase 2.11) and the wife under it (phase 2.12), with the
    **Dépendants** card on the agent summary;
  - `Evenement.NAISSANCE` and the demo requirement of the Acte de naissance (`ANA`) for it
    (phase 1.5);
  - the general parameter `age_limite_enfant` (phase 1.8).
- **Next phases**: 2.14 ends a dependant's status (death, divorce, a child's marriage, 25 years);
  2.15 imports existing dependants.

## Scope

### In scope

1. **The child record** (`agents.Enfant`): identity, sex, date and place of birth, for any agent,
   with no maximum number.
2. **A new operation type**, Naissance, on the existing event kind, with the birth certificate as
   its required piece, under the 2.11 workflow.
3. **Entry by Administration du personnel**: the children on the Dépendants card, with a form to
   add a child and correct it while it is a draft or rejected.
4. **Display**: the children on the summary with their age, Naissance on the timeline and the
   Pièces page, their status in the workflow.
5. **Demo data and user guide.**

### Out of scope

| Item | Where it goes |
| --- | --- |
| End of a child's status (25 years, marriage, death) and the alert before 25 years | Phase 2.14 |
| Adopted children and the adoption judgment | Not built (see "Open points") |
| A link from the child to its mother or father | Not built |
| School bonus, its six-children limit, family allowances, care vouchers | Milestones 6 and 7 read validated children |
| Correcting a validated child | Django admin, as for the wife, until a correction phase |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-11-27. The others follow
from the cahier des charges, `missions.md`, `tech-stack.md` and earlier phases.

### The record

| # | Decision | Reason |
| --- | --- | --- |
| D1 | New model `agents.Enfant`: agent, nom, postnom, prénom, sexe, date and place of birth, and the 2.11 `operation`. Allowed for a male or a female agent; no maximum number. Never deleted. **(asked)** | `ADM-13`, `ADM-17`, `Q34`; the glossary counts the children of a female agent. |
| D2 | A child is recorded once: the same nom, postnom, prénom and date of birth (ignoring case and spaces) under any agent is refused with « Cet enfant est déjà enregistré pour l'agent {matricule}. » **(asked: a child of two agents is recorded once)** | Two parents both agents must not count the child twice for pay and care. |
| D3 | Dates: the birth is not in the future, not before 1900, not before the agent's birth. | Plain consistency. |
| D4 | A child who has reached the age limit (`age_limite_enfant`, read on the day of entry) is refused: « Un enfant de {n} ans révolus n'est plus à charge. » Without a value of the parameter, no check. | `Q1`; the end of a recorded child's status is phase 2.14. |
| D5 | The agent never changes once saved. | As for the wife. |

### Event and workflow

| # | Decision | Reason |
| --- | --- | --- |
| D6 | `TypeOperation.NAISSANCE`; the event kind `Evenement.NAISSANCE` already exists. The event's date is the birth date. `Enfant` joins `MODELES_EVENEMENT` and `evenements_de()`. | One event protocol for every record (phase 2.7). |
| D7 | The demo reference data keep the **Acte de naissance**, mandatory, for Naissance. | Fixed rule: the proof for a child is the birth certificate. |
| D8 | Creating a child opens a Naissance operation in `brouillon`, authored by the user. A child is a dependant only once validated; submission is refused while the certificate is missing; a submitted child and its pieces are frozen. **(asked)** | 2.11 D13, D14, D16, D17; `ADM-14`. |
| D9 | The initial approval rule for Naissance is "no approval by the Direction RH". | Circuits table: the rule is objective. |
| D10 | `Agent.enfants_valides()` returns the validated children, oldest first. | What Milestones 6 and 7 read. |

### Entry and display

| # | Decision | Reason |
| --- | --- | --- |
| D11 | `agents.add_enfant` and `agents.change_enfant` go to Administration du personnel and its chef de service, like the wife; every profile that opens Agents reads the children. | `ADM-13`; same profiles as 2.12 D9. |
| D12 | API: `POST /api/agents/<id>/enfants/` creates a child; `PATCH /api/agents/<id>/enfants/<pk>/` corrects it while its operation is `brouillon` or `rejetee`. The agent detail returns `enfants`, oldest first, each with its operation. | The same shape as the wife's API. |
| D13 | The Dépendants card lists the wife, then the children oldest first: name, sex, date of birth and age, status tag; **Ajouter un enfant** for those who may add, whatever the agent's sex; **Corriger** on a draft or rejected child. Naissance appears on the timeline, with **Soumettre** for its author. **(asked)** | One place for the agent's dependants (2.12 D11). |
| D14 | The Pièces page lists Naissance with its required piece. | Pieces are attached where they already are (phase 2.7). |

## Open points

| Point | Assumption until answered |
| --- | --- |
| Adopted children, and a wife's children from an earlier union | Not recorded; only a child on a birth certificate naming the agent as parent. To confirm with the Direction RH. |
| Which parent records a child of two agents | Whoever's file receives the certificate first; D2 refuses the second. |
| The `enfants_max` parameter | Not applied to recording (`Q34`); Milestone 6 reads it for the school bonus. |

## Found during implementation

| # | Decision | Reason |
| --- | --- | --- |
| D15 | The duplicate-child message shows under the **Nom** field, so the form displays it in place. | The rule compares the names; a general message would sit far from them. |
| D16 | The age limit is checked only when a child is added, not when a draft is corrected. | A recorded child's end of status belongs to phase 2.14. |
| D17 | The wife's and the children's API share one `DependantViewSet` (`conjoint_views.py` renamed `dependant_views.py`). | The two endpoints differ only by model, fields and messages. |
| D18 | The agent detail returns each child's `age`, computed by the server on the day. | The same rule as the agent's age (completed years), shown on the card. |
| D19 | The wife and the children sit in one list on the Dépendants card. | Two lists left their label columns misaligned. |
| D20 | Demo: `ARPTC/0001/2008` has two children and `ARPTC/0002/2008`, a female agent, one, all entered before the workflow with their birth certificates. | The card and the screenshots show both cases. |
