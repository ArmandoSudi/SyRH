# Validation workflow — requirements

Roadmap phase **2.11 Validation workflow**: an entry is a draft, then submitted, then validated
or rejected with a reason. The author's superior validates it, and some types of operation also
need approval by the Direction RH (`TRA-01`, `TRA-02`, `Q20`, `Q23`). Eleventh phase of
Milestone 2 (agent record, MVP).

Branch: `feature/validation-workflow`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `TRA-01`: anything that affects pay goes through entry, then validation, then integration.
    The author's superior validates; a rejection gives a reason and goes back to the author.
  - `TRA-02`: the circuits are configurable per type of operation.
  - Section 3: whoever enters a piece of data does not validate it.
  - `SOC-04`: the supporting document is attached to each event.
- **`missions.md`**: principle 4, no proof, no validation; principle 5, who enters does not
  validate; principle 6, the approval steps are reference data; principle 7, every validation is
  logged.
- **ARPTC answers of 26 November 2026**:
  - `Q20`: whether an operation goes to the Direction RH is a parameter per type of operation.
  - `Q23`: validation follows the hierarchy given by the author's function, from highest to
    lowest: directeur, chef de service, chef de bureau, attaché de bureau. An attaché de bureau's
    entry goes to their chef de bureau, a chef de bureau's to the chef de service, a chef de
    service's to the directeur. The directeur makes no entries: they are in charge of all of HR.
  - `Q15`: for now only the staff of the Direction des Ressources Humaines use SyRH. Every
    circuit therefore stays inside that direction: bureau, then service, then direction.
  - `Q27`: at ARPTC a département is a direction. The bureaux are missing from the organisation
    chart; HR adds them by hand.
- **Still open**: `Q21` (thresholds), `Q22` (decisions signed outside SyRH), `Q24` (deputies and
  delays), `Q25` (rejection and correction) and `Q26` (the Direction RH's follow-up views). This
  phase builds their MVP assumptions (see "Open points").
- **Already in place**:
  - Hiring through the app, `POST /api/agents/` (phase 2.9).
  - Contracts, assignments and classifications, entered in the Django admin outside hiring
    (phases 2.3 and 2.4). Their event kind is computed from the agent's history: Engagement,
    Renouvellement, Mutation, Promotion, Avancement d'échelon (phase 2.7, D12).
  - Pieces attached to events, and `etats_pieces()` telling whether an event is complete. Phase
    2.7 left two things to this phase: refusing validation while a mandatory piece is missing, and
    freezing the links of a validated event.
  - The agent summary page and its timeline (phase 2.10).
- **Gaps this phase fills**:
  - User accounts are not linked to agents.
  - Functions say only "Responsabilité" or "Exécution", not their level in the hierarchy.
  - Nothing is validated yet: every row is in force as soon as it is saved.

## Scope

### In scope

1. **Hierarchy data**: each user account linked to its agent, and each function given a
   hierarchical level.
2. **A reusable workflow** in a new app `apps/validations`. It holds the operation, its status,
   its steps and the history of its decisions. Later phases reuse it (dependants, absences,
   overtime).
3. **Routing**: the validator is the nearest superior in the author's bureau, service and
   direction. Approval by the Direction RH is a parameter per type of operation.
4. **Career events under the workflow**: Engagement, Renouvellement de contrat, Mutation,
   Promotion, Avancement d'échelon. A row counts as in force only once its operation is
   validated.
5. **Pieces**: an operation cannot be submitted or validated while a mandatory piece is missing,
   and its pieces are frozen once it is submitted.
6. **Screens**:
   - a **Validations** page: "À valider", "Mes saisies", and "Suivi" for the Direction RH;
   - the validation status on the agent summary, the Pièces page and the agent list;
   - the approval parameter per type of operation.
7. **Demo data and user guide**.

### Out of scope

| Item | Where it goes |
| --- | --- |
| Deputies, reminders after a delay (`Q24`) | When `Q24` is answered; alerts in Milestone 4 |
| Email or in-app notifications | Phase 4.4 |
| Thresholds that send an operation up to the Direction RH (`Q21`) | Overtime and invoices (Milestones 5 and 7) |
| Routing a request to the Directeur général for signature (`Q22`) | Promotions and exits (Milestone 3) record the signed decision |
| Correcting an entry in the app | Milestone 3 forms; the Django admin until then |
| Cancelling an entry | When needed; the Django admin corrects it until then |
| Re-validating a correction made in the admin to a validated row | Milestone 3, with the correction forms |
| Contact details, bank accounts, documents outside events | Not operations; unchanged |
| Dependants, absences, overtime, pay | Phases 2.12 to 2.14 and Milestones 5 and 6 reuse the workflow |
| Users outside the Direction des Ressources Humaines | When other directions use SyRH (`Q15`) |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-11-26. The others
follow from the cahier des charges, `missions.md`, `tech-stack.md`, the ARPTC answers and
earlier phases.

### Hierarchy

| # | Decision | Reason |
| --- | --- | --- |
| D1 | `Fonction` gains `niveau_hierarchique`, empty or one of: directeur (4), chef de service (3), chef de bureau (2), attaché de bureau (1). A function without a level counts as attaché de bureau: it validates nothing. It is edited on the Référentiels screen. | `Q23`: the level comes from the function. The function list is editable (`Q29`). |
| D2 | `User` gains `agent`, a unique, optional link to an agent, set by the Administrateur système in the admin. A user without an agent can draft but cannot submit or validate. | The hierarchy is read from the user's agent: their assignment in force gives their unit and function. |
| D3 | The **validators** of an author are found from the author's assignment on the day of the check. Start at its unit and go up through its parents (bureau, service, direction). At each unit, look for agents assigned there with a function of a higher level than the author's. The validators are those of the lowest such level in the nearest unit, and only the ones linked to a user. A vacant level is skipped, so an entry goes up to the next level. | `Q23`, with the units already modelled as a tree (phase 1.1). Skipping a vacant post keeps an entry moving until deputies exist (`Q24`). |
| D4 | Validators are **computed when read**, never stored: a change of chef reroutes the pending entries. Only the person who decides is stored, with their decision. | The hierarchy changes with assignments; a stored validator could strand an entry. |
| D5 | When no validator is found (a directeur, or an agent without an assignment), submission is refused: « Aucun supérieur hiérarchique ne peut valider cette saisie. » | `Q23`: the directeur makes no entries. |

### Workflow

| # | Decision | Reason |
| --- | --- | --- |
| D6 | The new app `apps/validations` holds `Operation` (kind, agent, status, author) and `Decision`. A decision is a submission, validation, approval or rejection, with its step, author, time and reason. Decisions are never changed or deleted. Both models log to the audit under the `agents` module. | One reusable engine (`TRA-02`). The history of decisions answers `Q25`'s question on rejected entries. |
| D7 | **Statuses**: `brouillon` → `soumise` → (`a_approuver`) → `validee`; `soumise` or `a_approuver` → `rejetee` → `soumise` again. The author submits; a validator validates or rejects; the directeur approves or rejects. A rejection needs a reason of at least 10 characters. | `TRA-01`; `Q25` MVP: the same entry is corrected and resubmitted. |
| D8 | **Who enters does not validate**: a user can never decide on an operation they authored or submitted, even if they hold a higher function. | Principle 5, checked separately from the hierarchy. |
| D9 | `RegleApprobation` holds, per kind of operation, "approbation par la Direction RH" (yes or no). It is read when the operation is submitted, and edited by the Direction RH on the Référentiels screens. Initial values, from the `Q20` MVP assumption: yes for Engagement and Promotion; no for Renouvellement, Mutation and Avancement d'échelon. | `Q20`: configurable per kind. Principle 6. |
| D10 | **Approval step**: after validation, an operation that needs approval goes to `a_approuver`. Its approvers are the directeurs found by D3. When the validator is already a directeur, a single decision both validates and approves it. | The directeur is in charge of all of HR (`Q23`); they need not decide twice. |
| D11 | Decisions are serialised: a decision locks its operation, and a second decision on the same step is refused (« Cette saisie a déjà été traitée. »). | Two validators of one level can open the same entry. |

### Career events

| # | Decision | Reason |
| --- | --- | --- |
| D12 | `Contrat`, `Affectation` and `Classement` gain an optional `operation`. Rows saved before this phase keep it empty and count as validated. An Engagement links its contract, assignment and classification to one operation. | Existing data was entered before the workflow; one hiring is one decision. |
| D13 | `POST /api/agents/` creates the hiring rows and an Engagement operation in `brouillon`, authored by the user. A row added in the admin creates an operation of its kind in `brouillon`. A row whose kind is "part of the Engagement" joins the Engagement's operation. | Every new event goes through the workflow, whichever way it is entered. |
| D14 | **In force means validated.** `contrat_au`, `affectation_au`, `classement_au`, `statut_au`, `with_statut`, `date_engagement`, seniority, and every filter of the agent list read only rows whose operation is empty or `validee`. Pending rows still take part in the overlap and same-date rules. | `TRA-01`: no entry reaches pay before validation. The overlap rules stop two concurrent entries for the same period. |
| D15 | `StatutAgent` gains `en_validation`, « Engagement à valider »: an agent whose only contracts belong to an Engagement that is not validated. The list filters on it. | The author must find the new agent to attach pieces and submit. |
| D16 | The rows of a `soumise` or `a_approuver` operation cannot be changed, even in the admin: « Cette saisie est en cours de validation. » A rejected operation's rows can be corrected in the admin, then resubmitted. | The validator decides on what they saw. |
| D17 | **No proof, no validation**: submitting, validating and approving are refused while `etats_pieces()` reports a missing mandatory piece. Pieces can be attached or removed only in `brouillon` or `rejetee`. | Principle 4; the two items phase 2.7 left to this phase. |

### API and screens

| # | Decision | Reason |
| --- | --- | --- |
| D18 | Endpoints under `/api/validations/`: a list of operations filtered by `boite` (`a_valider`, `mes_saisies`, `suivi`); the operation detail with its decisions; `soumettre/`, `valider/`, `rejeter/` (reason); `compteur/` for the menu badge. `suivi` is open to the Direction RH: the pending operations with their step, service and days waiting. | `TRA-01`; `Q26` MVP: what waits, where and since when. |
| D19 | Every event of `GET /api/agents/<id>/evenements/` and of the summary's timeline carries its operation (id, status, last rejection reason), and the agent detail its hiring status. `GET /api/auth/me/` returns the user's agent. | One call per screen, as in phase 2.10. |
| D20 | A **Validations** page in the menu, with a badge counting "À valider". Rows show kind, agent, author, date, days waiting and pieces state, with links to the summary and the Pièces page. "Valider" asks for confirmation; "Rejeter" opens a dialog with a mandatory reason. **(asked)** | The validator's inbox. |
| D21 | The agent summary shows each timeline row's status as a tag, the last rejection reason, and "Soumettre" for the author on a `brouillon` or `rejetee` row. The header says when the hiring is not validated. The Pièces page explains why attaching is closed. The agent list shows « Engagement à valider ». | The author follows their entries where they work. |

## Open points

| Point | Assumption until answered |
| --- | --- |
| `Q21` — thresholds that send an operation to the Direction RH | None: the only parameter is per kind of operation (D9). |
| `Q22` — decisions signed outside SyRH | Not routed; the signed decision is recorded as a piece. |
| `Q24` — deputies and delays | No deputy; a vacant level is skipped (D3); the Suivi tab shows the days waiting. |
| `Q25` — rejection and correction | The same entry is corrected in the admin and resubmitted; every rejection and its reason stay in the history (D7). |
| `Q26` — follow-up views for the Direction RH | The Suivi tab: pending operations by step and service, with their days waiting (D18). |
| Which kinds need approval by the Direction RH | Engagement and Promotion (D9), until the Direction RH changes the parameter. |
| May a chef de bureau enter for agents of another bureau? | Yes: routing follows the author, not the agent concerned (D3). |

## Found during implementation

| # | Decision | Reason |
| --- | --- | --- |
| D22 | Holders of a post are read with `Affectation.objects.en_vigueur(jour)`: each agent's latest validated assignment on the day, while under a validated contract. Inactive accounts are skipped like vacant posts. | A superior whose contract has ended, or whose account is disabled, cannot validate. |
| D23 | Only the author submits; a decision is never taken by the author, checked before the hierarchy. | D8 made explicit: a superior entering for a subordinate does not decide on it. |
| D24 | The "under contract" rule of an assignment or classification counts every contract, validated or not. | A pending hiring holds its own assignment and classification. |
| D25 | Bank accounts are not operations: `compte_bancaire_au` reads every row. | Out of scope; bank account phase rules unchanged. |
| D26 | The pieces lock reads the operation's status from the database; rows without an operation (entered before the workflow) keep their pieces open. | The event object attached to a link may be stale; existing files still need their missing pieces. |
| D27 | A row of the hiring added once the Engagement was submitted or validated opens a new Engagement operation of its own. | A submitted operation cannot change under its validator (D16). |
| D28 | The Suivi tab needs `validations.suivre_operations`; the rules are changed with `validations.change_regleapprobation`; both are given to the Direction RH. The rules are a "Circuits de validation" tab of Référentiels, a list of switches, served by `/api/validations/regles/`. | The generic flat-list screen edits dated rows; a rule has no dates. |
| D29 | The days waiting count from the operation's last step; the unit shown is the author's. | One figure per row, the one the Direction RH follows (`Q26`). |
| D30 | Demo: an "Attaché de bureau" function, a Bureau Gestion des carrières with its chef (`ARPTC/0013/2019`) and an attaché (`ARPTC/0014/2021`), and the account `demo.chef-bureau-carriere`; `demo.carriere`, `demo.chef-carriere` and `demo.direction` are linked to the attaché, the chef de service and the directeur. | The walkthrough needs every level of the circuit. |
| D31 | The menu badge stays visible, over the icon, on the narrow menu. | The narrow menu hides labels, and the count with them. |
