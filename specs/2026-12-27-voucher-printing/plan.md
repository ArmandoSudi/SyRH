# Voucher printing — plan

Three groups, one commit each, its tests passing. **(asked)** Decision numbers refer to
[`requirements.md`](requirements.md).

## 1. The code, the print and the PDF

1. The code: alphabet, drawing, constraint; the vouchers already issued receive theirs; given at each issue, the
   emergency's included; kept out of the API and the audit log (D1 to D4).
2. What the payslip and the voucher share moves to `apps/core`; the payslip's tests stay as they are (D24).
3. `apps/social/bon_pdf.py`: plain values in, a PDF out, without reading the database (D5 to D9).
4. `ImpressionBon`, its rank under a lock, the duplicate, the refusals (D10 to D12).
5. API: `POST /bons/<id>/imprimer/` gives the PDF, `POST /bons/verifier/`, the prints in a voucher's detail; rights and
   audit (D13 to D20).

## 2. The screens

1. « Imprimer » and « Réimprimer » on the card, and after an issue; the prints on the card (D13, D21).
2. « Vérifier un bon »: a scan or a typed code, the genuine voucher, the unknown code (D14 to D17).
3. No printing button for the Direction RH; loading and error states (D19).

## 3. Demo data, guide and wrap-up

1. Prints in `create_demo_bons` (D22).
2. User guide with screenshots, a specimen, role matrix, `tech-stack.md`, `Q69`, roadmap (D23).
3. Every check of [`validation.md`](validation.md), the findings, the changelog.
