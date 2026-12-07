# Days of absence for pay — plan

Task groups for roadmap phase 5.5, in this order **(asked)**:

1. the days per agent and effect;
2. the statement, its validation and corrections;
3. the page « Absences pour la paie »;
4. the « Saisie du mois » grid;
5. demo data, user guide, walkthrough and wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own.

## 1. The days per agent and effect

1. `Cle.JOURS_BASE_PAIE` with its bounds and default, schema migration before the data migration
   (D6).
2. `agents/jours_paie.py`: the countable days of a month (D3), and `decompte(mois_debut,
   mois_fin)`, the days per month, agent and effect with the absences behind them (D1, D2, D4,
   D5). One query for the whole range.
3. Tests (validation A1).

## 2. The statement, its validation and corrections

1. `Operation.agent` nullable, with the constraint of D8; `TypeOperation.RELEVE_ABSENCES` and its
   approval rule (none by default). Serializer, « À valider » and the audit log accept an
   operation without an agent.
2. `ReleveAbsences` (month, operation, `remplace`; one per month that is not replaced) and
   `LigneReleve` (D7, D9), both audited, never deleted.
3. `agents/releves.py`: `soumettre(mois, auteur)` under a lock, with the month order (D10) and the
   corrections (D12); a check that refuses to resubmit a rejected statement (D9).
4. `GET /api/agents/absences/paie/?mois=&unite=` rewritten for D7, D11, D13 and D19;
   `POST /api/agents/absences/paie/soumettre/`; `soumettre_releve_absences` in the roles (D21).
5. Tests (validation A2, A4).

## 3. The page « Absences pour la paie »

1. `AbsencesPaieView.vue` in place of `MaladieMaterniteView.vue`, its route, redirect and menu
   entry (D19, D20); the submission with its warning (D13).
2. « À valider »: the statement's row and its link (D8).
3. Specs for the page, the menu and the validation list.

## 4. The « Saisie du mois » grid

1. `GET` and `POST /api/agents/absences/saisie/`: the month of a service, then the clicked days
   per agent (D14 to D18), through `absences.enregistrer` and `services.soumettre` in one
   transaction.
2. `SaisieMoisView.vue`, opened from the page, on the pattern of `PlanningCongesView.vue`.
3. Tests (validation A3, A4) and a spec for the grid.

## 5. Demo data, user guide, walkthrough and wrap-up

1. `create_demo_releves`: last month's statement validated, then one absence added late and one
   cancelled, so that this month shows corrections; an absence awaiting validation. Added to the
   demo loop in `docs/deployment.md`; a demo test.
2. User guide with screenshots; rebuild `user-guide.html`.
3. The walkthrough of [`validation.md`](validation.md) on the scratch servers.
4. Findings in `requirements.md`, tick 5.5 in `specs/roadmap.md`, changelog.
