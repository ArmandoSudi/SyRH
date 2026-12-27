# Voucher printing — validation

How to know phase 7.4 is done and `feature/voucher-printing` can be merged. All parts must pass **(asked)**: quality
gates, automated tests for every criterion, the access checks, the migration on existing data, the PDF read back and its
QR code decoded, a specimen shown to the product owner, and the browser walkthrough.

Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six, from [`tech-stack.md`](../tech-stack.md), green on the branch tip: backend tests, `ruff check` and
`ruff format --check`, `makemigrations --check`, `npx vitest run`, `npm run lint`, `npm run build`.

## 2. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL. Each database constraint is also
tested without going through the model's own checks.

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | Every issued voucher, ordinary or emergency, has a well-formed code; two never share one, by the database too | D1, D2 |
| A2 | A code drawn twice is drawn again: the issue does not fail | D1, D2 |
| A3 | A code never changes, also when a rejected emergency is corrected | D2 |
| A4 | The code is in no answer of the API and in no entry of the audit log | D4 |
| A5 | The PDF is one A4 page and carries each item of D6, read back from the file | D5, D6 |
| A6 | The QR code, decoded from the drawn page, holds exactly the code printed below it | D9 |
| A7 | The longest names the database accepts still fit on one page, without overlap | D5 |
| A8 | After a correction of the agent's or the provider's name, the PDF keeps the names of the issue | D6 |
| A9 | An emergency's PDF gives the day of the care, not its reason | D7 |
| A10 | An emergency waiting or rejected is refused, with the reason, and leaves no print | D10 |
| A11 | The first print is not a duplicate, the second is n° 1, the third n° 2 | D12 |
| A12 | Two prints asked at the same moment get two ranks, in two real transactions | D11 |
| A13 | A print can be neither changed nor deleted | D11 |
| A14 | A code is found in lower case, with spaces, with or without its hyphen | D14 |
| A15 | An unknown code, a badly formed one and an emergency that does not count each have their answer | D16, D17 |
| A16 | A check shows the names of the issue, the number of prints, and says when the validity has passed | D15 |
| A17 | A check writes nothing | D18 |
| A18 | A print is in the audit log for the Direction RH, and not for the Auditeur | D20 |
| A19 | The payslip's tests pass without being changed | D24 |
| A20 | The screens show their loading and error states; « Réimprimer » warns before printing | D21 |
| A21 | The demo command changes nothing the second time | D22 |

## 3. Access checks

| Profile | Check a code, read the prints | Print |
| --- | --- | --- |
| Social | Yes | Yes |
| Chef de service — Social | Yes | Yes |
| Direction RH | Yes | 403 |
| Auditeur, Administrateur système, other profiles, an account without a profile | 403 | 403 |
| Not signed in | 401 | 401 |

## 4. Migration on existing data

A database with the vouchers of 7.3, then `migrate`: each voucher has its own code, every other value is unchanged, no
print exists. The migration also applies to an empty database and reverses. A second `migrate` changes nothing.

## 5. The specimen **(asked)**

Three PDFs made from the demo data, looked at as images and sent to the product owner:

1. an ordinary voucher for a child, first print;
2. an emergency's voucher, validated;
3. a duplicate, with the longest names.

Nothing overlaps or is cut, the QR code is sharp, the areas to sign leave room for a stamp, and a print in black and
white stays readable.

## 6. Browser walkthrough

1. As Social: issue a voucher, print it at once, then read the print on its card.
2. Print it again: the warning shows, and the PDF is marked « Duplicata n° 1 ».
3. Type its code as printed, then in lower case without the hyphen: the genuine voucher shows.
4. Type an unknown code, then a badly formed one.
5. An emergency waiting: no printing. As the chef, validate it; as Social, print it.
6. As the Direction RH: check a code and read the prints, no printing button. As Rémunération and the Auditeur: refused.
7. At 1280 and 390 px, in both themes, with no unexpected error in the console.

## 7. Definition of done

- [x] Parts 1 to 6 pass.
- [x] Nothing out of scope slipped in: no public page, camera, email, cancellation or use of a voucher.
- [x] The decisions changed on the way are under « Findings » in `requirements.md`.
- [x] User guide, role matrix, `tech-stack.md` and `Q69` are up to date; **7.4** is ticked in the roadmap.
- [x] The changelog has been updated on the branch.
