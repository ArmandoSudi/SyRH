# Retroactive adjustments — plan

Four groups, one commit each. **(asked)** Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Computing the adjustments

1. `variables.py`: a closed month with the corrections of the later statements (D5). `prestation.py`: a closed month
   computed again, without catch-up, with the affiliation as it was paid (D9).
2. Models: `RappelPaie`, `LigneBulletin.rappel`; role and item « Trop-perçu »; signed amounts for these lines only (D3,
   D11, D13).
3. `touches.py`: whose closed months may have changed (D20).
4. `rappels.py`: what is due, month by month and item by item, and why (D1 to D9, D16, D17).

## 2. Paying them

1. The month in progress: adjustments, trop-perçu, then the CNSS catch-up (D10 to D12, D14).
2. The saved lines, the catch-up of the CNSS, the payslip PDF (D9, D13, D15).
3. The control report: two causes, the anomalies (D16, D17).
4. The API of « Calcul » (D18).

## 3. Screens

1. « Calcul »: the total, the agents no longer in service, the detail of an agent.
2. « État de contrôle »: the two causes; the texts that said the corrections were not paid.

## 4. Demo data, guide and wrap-up

1. Demo: a late promotion, a corrected absence. Run twice, it changes nothing.
2. User guide with screenshots, `Q62`, role matrix, `tech-stack.md`, roadmap.
3. Every check of [`validation.md`](validation.md), the findings, the changelog.
