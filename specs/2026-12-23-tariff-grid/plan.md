# Tariff grid — plan

Four groups, one commit each, its tests passing. **(asked)** Decision numbers refer to
[`requirements.md`](requirements.md).

## 1. The versions and their acts

1. `GrilleTarifaire` and `Tarif`, their constraints and French messages (D1 to D3, D6 to D11).
2. A version empty or copied; its date corrected; its cancellation (D3, D22).
3. The grid and the price in force on a day (D17).
4. API: the versions of a provider, the acts by page with their filters, the changes by hand; rights and audit (D18 to
   D20).

## 2. The Excel file and the comparison

1. The shared reading of a workbook taken out of the parallel run, whose tests stay unchanged (D15).
2. The template, empty or filled (D12).
3. The reading, with the errors by cell (D13).
4. The comparison of two versions, or of a file with the version before (D14, D16).
5. The import, first shown, then saved; the replacement at the same date (D2, D14).

## 3. The screens

1. « Tarifs »: the provider, its versions, the acts and their filters, the comparison (D21).
2. « Nouvelle version »: the three starts, the errors of a file, the changes before saving (D14, D22).
3. The acts added, corrected, withdrawn; the date corrected; the cancellation.
4. The link from the provider's card; no writing button for the Direction RH (D18).

## 4. Demo data, guide and wrap-up

1. `create_demo_tarifs` and the command that writes a file to import (D23).
2. User guide with screenshots, `Q13` completed, role matrix, `tech-stack.md`, roadmap (D24).
3. Every check of [`validation.md`](validation.md), the findings, the changelog.
