# Overtime — plan

Task groups for roadmap phase 5.6, in this order **(asked)**:

1. the bands, rates and parameters;
2. the entry, its split and the ceiling;
3. the page and the fiche;
4. the monthly statement;
5. demo data, user guide, walkthrough and wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own.

## 1. The bands, rates and parameters

1. `TrancheHeures` and the dated `MajorationHeures` in `referentiels`, with its API, roles and
   « Heures supplémentaires » tab (D1, D3).
2. `Cle.NUIT_DEBUT`, `Cle.NUIT_FIN` and `Cle.PLAFOND_HEURES_SUP`; the first two seeded, after the
   schema migration (D4, D5).
3. Tests for the rates and parameters, and the specs of Référentiels.

## 2. The entry, its split and the ceiling

1. `agents/heures_sup.py`: `repartir(debut, fin)`, the minutes per month and band (D2, D6).
2. `HeuresSup`, audited, never deleted, with its checks (D7 to D9) and the matching check on
   `Absence` (D8); the seeded document type.
3. `TypeOperation.HEURES_SUP` and its approval rule, off; the piece check at submission; the
   ceiling hook in `services.approbations` (D10, D11).
4. The API: list, entry for several agents, preview, correction, cancellation (D10, D12, D13);
   roles (D18).
5. Tests (validation A1, A2, A4).

## 3. The page and the fiche

1. `HeuresSupView.vue`, its route and menu entry, and the entry dialog with its preview (D12, D13).
2. `HeuresSupCard.vue` on the fiche (D14).
3. Specs for the page, the dialog and the card.

## 4. The monthly statement

1. `LigneHeures`, frozen like `LigneReleve`; `releves.py` counts, freezes and corrects the minutes
   next to the days (D15, D16).
2. The page: the hours per band, their corrections and the pending entries; the new names (D17).
3. Tests (validation A3) and the page's spec.

## 5. Demo data, user guide, walkthrough and wrap-up

1. `create_demo_heures_sup`: an evening, a Sunday and a night shared by two agents; one entry
   awaiting validation, one past the demo ceiling awaiting the Direction RH; one entered late for
   last month. Demo rates marked as such. Added to the demo loop in `docs/deployment.md`; a demo
   test.
2. User guide with screenshots; rebuild `user-guide.html`.
3. The walkthrough of [`validation.md`](validation.md) on the scratch servers.
4. Findings in `requirements.md`, tick 5.6 in `specs/roadmap.md`, changelog.
