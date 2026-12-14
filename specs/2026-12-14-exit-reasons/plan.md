# Exit reasons — plan

Task groups for roadmap phase 3.9, backend first, then the screens **(asked)**:

1. the model and its migration;
2. the check on the agent exit;
3. the screens;
4. demo data, user guide and wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own.

## 1. Backend: the model

1. `MotifSortie.agents`, `stagiaires`, `consultants` (D1), with French labels and help texts; the
   « at least one » database check with its message; `clean()` giving the same message on the
   form (D1).
2. Schema migration: `agents` default True, the others False (D2).
3. `MotifSortieSerializer` and the admin read and write the three fields (D7); edited in place,
   audited (D3).
4. Tests (`referentiels/test_motifs_sortie.py` or the existing 1.6 tests): the check in the model
   and the database, the defaults, the API fields, the audit entry on a change of flag.

## 2. Backend: the agent exit

1. `MOTIF_SORTIE_AUTRE_POPULATION` and the check in `Sortie.check_rules` (D5), next to
   `MOTIF_SORTIE_FERME`.
2. Tests (`agents/test_sorties_agent.py`): a reason for interns only refused on creation and on
   correction; a validated exit whose reason is later unticked unchanged; the API returns the
   message under `motif`.

## 3. Screens

1. `referentiels.ts`: the three fields on `MotifSortie`.
2. `champs.ts`: the three checkboxes under « S'applique à » in the edit dialog (D7).
3. `SortiesSuspensions.vue`: the population tags in the « Motifs de sortie » list (D7).
4. `SortieDialog.vue`: only the reasons that apply to agents, keeping an existing exit's reason
   (D6).
5. Tests: `lists.spec.ts`, `EditionDialog.spec.ts`, `SortieDialog.spec.ts`.

## 4. Demo data, guide and wrap-up

1. `create_demo_sorties`: the new reasons (D9), idempotent.
2. User guide: « Sorties et suspensions » explains « S'applique à »; new screenshot of the list.
3. `roadmap.md`: tick 3.9. `tech-stack.md`: the `MotifSortie` line names the three flags.
4. Findings in `requirements.md`; `CHANGELOG.md` with the changelog skill before the merge.
5. Run every check of [`validation.md`](validation.md).
