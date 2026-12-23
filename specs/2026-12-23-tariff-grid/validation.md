# Tariff grid — validation

How to know phase 7.2 is done and `feature/tariff-grid` can be merged. All parts must pass **(asked)**: quality gates,
the worked cases, automated tests for every criterion, the access checks, the migration on existing data, the volume
check and the browser walkthrough.

Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six, from [`tech-stack.md`](../tech-stack.md), green on the branch tip: backend tests, `ruff check` and
`ruff format --check`, `makemigrations --check`, `npx vitest run`, `npm run lint`, `npm run build`.

## 2. Worked cases **(asked)**

The hospital HDF has one version, from 1 January 2026: `C01` Consultation 20.00 USD, `R01` Radiographie 35.00 USD,
`L01` Glycémie 15 000 CDF.

| # | Case | Expected |
| --- | --- | --- |
| K1 | A file from 1 July 2026: `C01` 25.00, `R01` unchanged, `E01` Échographie 60.00 USD, no `L01` | 1 price changed (+5.00, +25 %), 1 added, 1 withdrawn, 1 unchanged; nothing saved before the confirmation |
| K2 | K1 saved | 30 June: `C01` 20.00 and `L01` priced; 1 July: `C01` 25.00 and `L01` without a price |
| K3 | A file with `C01` twice, `R01` at « abc », `E01` without a currency | Refused, the three errors with their row and column, nothing saved |
| K4 | The template of another provider | Refused, naming that sheet |
| K5 | `L01` goes from 15 000 CDF to 7.00 USD | A change of currency, both prices, no percentage |
| K6 | K1 imported again from 1 July with `C01` 24.00 | Asks to replace; then `C01` 24.00, the earlier version « Remplacée » and readable |
| K7 | The version of 1 July cancelled | `C01` 20.00 on 2 July, `L01` priced again |
| K8 | The version of January downloaded, then imported unchanged from 1 August | 3 unchanged, nothing else; `0012` would have stayed `0012` |
| K9 | Prices of 12.345, 0, −5 and 19.999999999 | Three refused; the last one gives 20.00 |
| K10 | A copy from 1 September, `C01` corrected by hand to 26.00 | 31 August keeps its price; 1 September gives 26.00 |

## 3. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL. Each database constraint is also
tested without going through the model's own checks.

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | A version applies from its date until the day before the next one; before the first one there is no price | D1, D17 |
| A2 | Two versions in use at the same date for one provider are refused; replaced and cancelled ones do not count | D2, D3 |
| A3 | Correcting a date onto another version's is refused; a version can neither change provider nor be deleted | D2, D3 |
| A4 | An act needs a code, a label, a price above zero and a known currency; the category is optional | D6, D8, D9 |
| A5 | The code is saved in capitals and appears once in a version; a withdrawn one can be entered again | D7, D11 |
| A6 | « consultation » and « Consultation » give one category | D10 |
| A7 | A file with several errors reports them all and saves nothing | D13 |
| A8 | A wrong sheet, a missing, unknown or double column, an empty file, another type of file, a file too large are refused, each with its reason | D13 |
| A9 | The preview saves nothing; what is saved is what it showed | D14 |
| A10 | The comparison is the same from the file and from the saved version | D14, D16 |
| A11 | The filled template, read again, gives the same acts | D12 |
| A12 | A replaced or cancelled version no longer accepts changes | D2, D3 |
| A13 | The audit log holds one entry per version, one per act changed by hand, with their author | D19 |
| A14 | The number of queries of the list, of the acts and of the comparison does not grow with the acts | D20 |
| A15 | The parallel run's import tests pass unchanged | D15 |
| A16 | The screens show their loading, empty and error states | D21 |
| A17 | The demo commands are refused without `DEBUG` and change nothing the second time | D23 |

## 4. Access checks

| Profile | Read, download | Create, import, correct, cancel |
| --- | --- | --- |
| Social | Yes | Yes |
| Chef de service — Social | Yes | Yes |
| Direction RH | Yes | 403 |
| Auditeur, Administrateur système, other profiles, an account without a profile | 403 | 403 |
| Not signed in | 401 | 401 |

## 5. Migration on existing data

Demo data made by `main`, `create_demo_prestataires` included, then `migrate` on the branch: the existing rows are
unchanged and no grid exists. The migration also applies to an empty database and reverses. A second `migrate` changes
nothing.

## 6. Volume check **(asked)**

A grid of 3,000 fictional acts: the preview and the import each take under 10 seconds, a page of acts under 1, the
comparison of two such versions under 2, the filled template under 10. The database is deleted afterwards.

## 7. Browser walkthrough

1. As Social: open « Tarifs » from a provider's card; read the version in force, filter the acts, compare it with the
   one before.
2. Download the filled template; import a file with errors, then the right one; read the changes; save.
3. Import again at the same date: the replacement and its confirmation.
4. Start a version from a copy; add, correct and withdraw an act; correct the date; cancel the version.
5. A pharmacy in CDF, and a provider without a grid.
6. As the Direction RH: reading and download, no writing button. As the Auditeur: refused.
7. At 1280 and 390 px, in both themes, with no unexpected error in the console.

## 8. Definition of done

- [ ] Parts 1 to 7 pass.
- [ ] Nothing out of scope slipped in: no approval, invoice check, exchange rate or common list of acts.
- [ ] The decisions changed on the way are under « Findings » in `requirements.md`.
- [ ] User guide, `Q13`, role matrix and `tech-stack.md` are up to date; **7.2** is ticked in the roadmap.
- [ ] The changelog has been updated on the branch.
