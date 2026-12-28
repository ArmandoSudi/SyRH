# Exit reasons — requirements

Roadmap phase **3.9 New exit reasons**: each exit reason says whether it applies to agents,
interns or consultants, so that the new reasons settled with Rémunération on 2026-12-14
(licenciement, rupture de contrat CDD, rupture de contrat pendant la période d'essai, fin de stage,
fin de consultance) can sit in one list next to retirement, death, révocation and inaptitude
(`CAR-16`, `Q2`, `Q32`). Ninth phase of Milestone 3 (Gestion de carrière), building on
[1.6 Exit and suspension reasons](../2026-11-19-exit-suspension-reasons/requirements.md) and
[3.6 Exit](../2026-12-02-exit/requirements.md).

Branch: `feature/exit-reasons`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**: `CAR-16`, record an exit with its reason, its date and its supporting
  document.
- **`missions.md`**, fixed business rules (2026-12-14): the exit reasons are retirement, death,
  licenciement, révocation, inaptitude, the end of a CDD, the end of a contract during probation;
  for interns the end of the internship, for consultants the end of the consultancy; resignation
  still to confirm (`Q2`). Principles 6 (rules are parameters, not code), 7 (traceable) and 8
  (nothing is physically deleted).
- **`docs/questions-ouvertes.md`**: `Q2` (resignation still open), `Q32` (codes, documents and
  suspension positions still to give), `Q30` (consultants exist and get their own register).
- **Already in place**:
  - `referentiels.MotifSortie` (1.6): code, name, required document type, flags `retraite` and
    `deces`, opening and closing dates, never deleted; edited in Référentiels › Sorties et
    suspensions (1.9) by Gestion de carrière and the Administrateur système, read by every profile
    that opens Référentiels;
  - `agents.Sortie` (3.6): an agent's exit, with `check_rules` refusing a reason closed on the
    exit day (`MOTIF_SORTIE_FERME`); the « Sortie » dialog of the Carrière card lists the reasons
    open on the chosen day;
  - interns end through their register (5.8): the internship's last day, or an early end with a
    free-text motif;
  - consultants do not exist yet: their register is phase 5.10.

## Scope

### In scope **(asked)**

1. **« S'applique à »** on each exit reason: agents, interns, consultants.
2. **The agent exit** offers and accepts only the reasons that apply to agents.
3. **Référentiels screen**: the three checkboxes in the edit dialog, the tags in the list.
4. **Demo data, user guide, roadmap, tech stack and changelog.**

### Out of scope

| Item | Where it goes |
| --- | --- |
| Checking « Rupture de contrat CDD » against a CDD in force, « rupture pendant l'essai » against the probation period | Not built **(asked)**: the reason is data, no code reads its code (exit D6) |
| Loading the real list of reasons by a data migration | Not built **(asked)**: HR enters it in Référentiels, as for every reference list (`Q32`) |
| An exit reason on an intern's early end | Not built **(asked)**: the register keeps its free-text motif |
| Using the « consultants » flag | Phase 5.10, the consultants register |
| Resignation | Stays in the demo list until `Q2` is answered (exit D6) |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-14.

### The reason

- **D1 — Three flags.** `MotifSortie` gets `agents`, `stagiaires` and `consultants`, booleans
  labelled « Agents », « Stagiaires », « Consultants » under « S'applique à ». A database check
  requires at least one, with a French message.
- **D2 — Existing reasons apply to agents.** The schema migration adds `agents` with the default
  True and the two others False: every reason in the database keeps applying to agents, and every
  recorded exit keeps its reason.
- **D3 — Editable in place.** The flags say where a reason can be chosen from now on; they change
  nothing already recorded, so they are edited in place, audited, without closing the reason and
  opening a successor (unlike a change of required document, 1.6).
- **D4 — No link with `retraite` and `deces`.** The two flags keep their meaning and are not tied
  to the new ones: a reason marked `deces` may also apply to interns, for later use.

### The agent exit

- **D5 — Only the agents' reasons.** `Sortie.check_rules` refuses a reason that does not apply to
  agents: « Le motif « {ref} » ne s'applique pas aux agents. », on the `motif` field. The check runs
  on creation and correction, as for a closed reason; a validated exit is never re-checked.
- **D6 — The dialog filters.** The « Sortie » dialog lists the reasons open on the chosen day that
  apply to agents. An exit already recorded with a reason later unticked still shows its reason.

### Screens and access

- **D7 — Référentiels.** The « Motifs de sortie » list shows one tag per population next to
  « Retraite » and « Décès »; the edit dialog shows the three checkboxes under « S'applique à »,
  with the server's message when none is ticked. The API (`/api/referentiels/motifs-sortie/`)
  reads and writes the three fields.
- **D8 — Access unchanged.** Gestion de carrière and the Administrateur système edit the reasons;
  every profile that opens Référentiels reads them; Gestion de carrière records an exit.

### Demo data

- **D9 — The demo list.** `create_demo_sorties` adds, for agents: Licenciement (LIC), Révocation
  (REV), Inaptitude (INA), Rupture de contrat CDD (RUP-CDD), Rupture de contrat pendant la période
  d'essai (RUP-ESS), on the document « Décision »; for interns: Fin de stage (FIN-STA); for
  consultants: Fin de consultance (FIN-CON), on the document « Décision » until `Q32` names the
  real ones. The existing four stay, for agents.

## Findings

- **A column instead of tags (D7).** The populations get their own « S'applique à » column,
  one tag each, rather than sitting next to « Retraite » and « Décès » in the name: a population
  is not a kind of reason, and the column reads at a glance.
- **Three labelled switches (D7).** The edit dialog has no field groups, so the switches read
  « S'applique aux agents », « aux stagiaires », « aux consultants » instead of sitting under an
  « S'applique à » heading. A field may now carry a `defaut`, so « agents » is on in a new form,
  as in the database (D2).
- **The admin form posts no unticked box.** Two admin tests posted a reason without « agents »,
  which the new check refuses; on the real page the box is ticked by default, so the tests now
  send it.
- **The error and its help repeated each other.** Seen in the browser: the help under « agents »
  said « Cochez au moins une population », like the error below it; the help now only says what
  the switch does.
- **The demo reasons rest on « Décision ».** The five new agents' reasons and the two ends use
  the demo document « DEC » until `Q32` names the real documents.
- **Migration on the scratch database (2026-12-14).** Its four reasons (DCD, DEM, RET-AGE,
  RET-ANC) now apply to agents only; the validated exit of ARPTC/0009/2018 kept RET-ANC.
- **The screenshot script stops on an audit shot.** Retaking 14j and 14k ran a later audit-log
  shot that timed out on the scratch data; both pictures were taken before it, the audit shot is
  not part of this phase.
- **Walkthrough on the scratch servers (2026-12-14).** Every step passed. As `demo.carriere`:
  Licenciement refused with no population, the message under « S'applique aux agents », then
  saved for agents and interns; on Mutombo's Carrière card (ARPTC/0016/2026) the reason list
  held the nine agents' reasons, neither « Fin de stage » nor « Fin de consultance », and a
  Licenciement was saved as a draft on « DEC — Décision ». As `demo.auditeur`, the eleven
  reasons with their tags, no « Ajouter » and no row action. No console error but the expected
  `400`, none in the server log.
