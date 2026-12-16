# Bank transfer — plan

Four groups, one commit each. **(asked)** Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Accounts through the circuit

1. `TypeOperation.COMPTE_BANCAIRE`, its approval rule (off), `CompteBancaire.operation` and `retire`; constraints that
   ignore the withdrawn rows (D1, D4).
2. `agents/comptes.py`: enter, correct, withdraw, the check of the circuit (D1 to D5). A validated account is frozen;
   `compte_bancaire_au()` reads the validated ones only (D2, D3).
3. Django admin read-only (D6). « Validations » gives the account to whoever opens Paie (D7).
4. API `/api/paie/comptes/`: the agents with their account, the entries, the withdrawal (D20).

## 2. Orders, files and API

1. Models `OrdreVirement` and `LigneVirement`, rights `paie.creer_virement` and `paie.signaler_retour` (D14, D15, D17).
2. `virements.py`: what an order would hold, who is left out and why, making it, the returned transfer (D8 to D17).
3. `virement_fichier.py`: the Excel file of a bank (D18, D19).
4. API `/api/paie/virements/`: the month's state, making an order, the file, the returned transfer.

## 3. Screens

1. « Paie › Comptes bancaires »: the agents and their account, filters, entry, correction, withdrawal.
2. « Paie › Virements »: the month, its three totals, what the order would hold, who is left out, the orders with their
   files and lines, the returned transfer.
3. « Validations » and the agent's record show a waiting account.

## 4. Demo data, guide and wrap-up

1. `create_demo_virements`: accounts validated, waiting and missing; a first order. Run twice, it changes nothing.
2. User guide with screenshots, `Q61`, role matrix, `tech-stack.md`, roadmap.
3. Every check of [`validation.md`](validation.md), the findings, the changelog.
