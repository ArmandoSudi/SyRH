# Payroll registers and statutory returns — plan

Four groups, one commit each. **(asked)** Decision numbers refer to [`requirements.md`](requirements.md).

## 1. The registers

1. `etats.py`: a month's saved payslips read once, and the description of a document: tables, columns, rows (D1, D15).
2. The livre, the journal and the summary (D3 to D7).
3. `etats_fichiers.py`: the PDF and the Excel file (D2, D16).
4. API: `/api/paie/etats/<code>/`, `/pdf/`, `/excel/` (D17).

## 2. The returns

1. `RubriquePaie.organisme`, with its migration; the items INPP and ONEM (D8, D9).
2. `declarations.py`: the four returns, their three parts and their notices (D10 to D14).

## 3. Screens

1. « Paie › États et déclarations »: the month, the document, its tables, its files.
2. « Organisme » in « Rubriques ».

## 4. Demo data, guide and wrap-up

1. A rate for the INPP in the demo data, none for the ONEM.
2. User guide with screenshots, `Q65`, role matrix, `tech-stack.md`, roadmap.
3. Every check of [`validation.md`](validation.md), the findings, the changelog.
