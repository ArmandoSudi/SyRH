# Seniority — plan

Task groups for roadmap phase 3.5, in this order:

1. the computation;
2. the API and the summary;
3. the user guide and the walkthrough;
4. wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own.

## 1. Backend: the computation

1. `durees.py`: the periods that do not count (validated suspensions of a type with
   `compte_anciennete` off, each period to the next one's start, the last to the day before its
   validated reprise) clipped to the hiring date and the day (D2, D3); their days summed (D5).
2. `Anciennete` gains `jours_non_comptes`, `date_reference`, `prochaine_annuite`, `suspendue`;
   `anciennete_au` returns them; the gaps rule of 2.10 unchanged (D4); `carriere_au` for 3.7 (D8).
3. Prefetch the suspensions and reprises where the detail reads them, so the query count stays
   fixed.
4. Tests (`test_durees.py`): no suspension (unchanged); a mise en disponibilité in progress, past
   its end without reprise, ended by a reprise; a renewal; a détachement (counts); a pending or
   rejected suspension or reprise (no effect); a suspension before the hiring or after the last
   contract (clipped); a flag corrected in place (D6); anniversaries shifted, « suspendue » (D7).

## 2. API and summary

1. The agent detail returns the new fields with `anciennete` (D9).
2. The summary header shows the days not counted and the next annuité; `fiche.ts` formats them.
3. Vitest tests: header with and without days taken out, « Annuité suspendue ».

## 3. User guide and walkthrough

1. User guide: « Ancienneté » in the agent summary section; rebuild `user-guide.html`.
2. Walkthrough on the scratch servers (see [`validation.md`](validation.md)).

## 4. Wrap-up

1. Tick 3.5 in [`roadmap.md`](../roadmap.md); update [`tech-stack.md`](../tech-stack.md).
2. Record findings in `requirements.md`.
3. Run the changelog skill. Merging into `main` stays the user's call.
