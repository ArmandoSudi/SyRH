# Care vouchers — validation

How to know phase 7.3 is done and `feature/care-vouchers` can be merged. All parts must pass **(asked)**: quality gates,
the worked cases, automated tests for every criterion, the access checks, the migration on existing data, the volume
check and the browser walkthrough.

Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six, from [`tech-stack.md`](../tech-stack.md), green on the branch tip: backend tests, `ruff check` and
`ruff format --check`, `makemigrations --check`, `npx vitest run`, `npm run lint`, `npm run build`.

## 2. Worked cases **(asked)**

The day is 10 March 2026 and the validity 30 days. Unless a case says otherwise, the agent is « En activité » under a
contract without an end, and the hospital HDF has an agreement without an end.

| # | Case | Expected |
| --- | --- | --- |
| K1 | The agent, a consultation at HDF | Issued at once, `BS/26/00001`, valid until 8 April |
| K2 | Their wife, marriage validated | Issued, `BS/26/00002`, attached to the agent |
| K3 | Their wife, marriage still waiting for validation | Refused: not validated |
| K4 | Their former wife, divorce validated on 1 March | Refused: no longer a dependant |
| K5 | A child born on 20 March 2001 | Issued, valid until 19 March, the reason shown |
| K6 | A child born on 10 March 2001 | Refused: 25 years reached |
| K7 | An agent on détachement since February, then their child | Both refused: suspended |
| K8 | An agent whose exit is validated, last day 9 March | Refused, and so are their dependants |
| K9 | An agent whose exit is validated, last day 20 March | Issued, valid until 20 March |
| K10 | HDF's agreement ends on 31 March; then it ended on 28 February | Issued until 31 March; then refused |
| K11 | An emergency on 5 March for an agent whose last day was 7 March | Accepted for submission: covered on the day of the care |
| K12 | An emergency on 5 March at a hospital whose agreement starts on 6 March | Refused |
| K13 | An emergency submitted, rejected, corrected, validated | One number throughout; it counts only after the validation |
| K14 | The validity goes from 30 to 15 days on 1 April | K1 keeps 8 April; a voucher of 1 April is valid until 15 April |
| K15 | The first voucher of 2027 | `BS/27/00001` |

## 3. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL. Each database constraint is also
tested without going through the model's own checks.

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | Two vouchers issued at the same moment get two numbers, in two real transactions | D2 |
| A2 | A number sent by the client is ignored; one already used is refused by the database | D2 |
| A3 | A voucher with two dependants, or another agent's dependant, is refused | D3 |
| A4 | Correcting a name in the agent's record or the provider's leaves the voucher as issued | D4 |
| A5 | An issued voucher can be neither changed nor deleted | D5 |
| A6 | Each refusal of D6 to D8 has its own reason, also when the form is bypassed | D6 to D10 |
| A7 | The beneficiaries offered for a day are exactly those the server accepts | D7, D10 |
| A8 | A closed care type is no longer offered, and stays readable on earlier vouchers | D11 |
| A9 | The last day is the earliest of the validity and of each end known in D13 | D12, D13 |
| A10 | An emergency without a day or a reason, or with a day to come, is refused; an ordinary voucher has neither | D14 |
| A11 | The author cannot validate their own emergency; their superior can | D15 |
| A12 | An emergency no longer covered at the validation is refused, with the reason | D16 |
| A13 | The approval of the Direction RH applies once set for this kind | D15 |
| A14 | The one reading leaves out the emergencies waiting or rejected | D18 |
| A15 | An operation « Bon d'urgence » cannot be opened by another service, and its reasons appear nowhere else | D20, D22 |
| A16 | The Auditeur finds no trace of a voucher or its operation in the audit log; the Direction RH does | D21 |
| A17 | The number of queries of the list does not grow with the vouchers | D23 |
| A18 | The screens show their loading, empty and error states | D23 to D26 |
| A19 | The demo command is refused without `DEBUG` and changes nothing the second time | D27 |

## 4. Access checks

| Profile | Read | Issue, enter an emergency, keep the care types |
| --- | --- | --- |
| Social | Yes | Yes |
| Chef de service — Social | Yes | Yes |
| Direction RH | Yes | 403 |
| Auditeur, Administrateur système, other profiles, an account without a profile | 403 | 403 |
| Not signed in | 401 | 401 |

## 5. Migration on existing data

Demo data made by `main`, `create_demo_prestataires` and `create_demo_tarifs` included, then `migrate` on the branch: the
existing rows are unchanged, no voucher exists, the care types and the validity parameter are there. The migration also
applies to an empty database and reverses. A second `migrate` changes nothing.

## 6. Volume check **(asked)**

20,000 fictional vouchers for 500 agents: a page of the list, filtered or not, and a search by name each take under
1 second; issuing one takes under 1 second. The database is deleted afterwards.

## 7. Browser walkthrough

1. As Social: issue a voucher for an agent, then for a wife and a child; read the last day before issuing, then the card.
2. Look for a suspended agent and an exited one: the reason shows and nothing can be issued.
3. Filter the list by provider, period and emergency; find a voucher by its number.
4. Enter an emergency and submit it. As the chef: reject it. As Social: correct it and submit it again. As the chef:
   validate it.
5. Add a care type, close another.
6. As the Direction RH: reading, no writing button. As Rémunération and the Auditeur: refused, the link of the
   operation included.
7. At 1280 and 390 px, in both themes, with no unexpected error in the console.

## 8. Definition of done

- [ ] Parts 1 to 7 pass.
- [ ] Nothing out of scope slipped in: no printing, cancellation, expiry, exclusion or price.
- [ ] The decisions changed on the way are under « Findings » in `requirements.md`.
- [ ] User guide, role matrix, `tech-stack.md`, the circuits table and `Q68` are up to date; **7.3** is ticked in the
  roadmap and names `SOC-M-06`.
- [ ] The changelog has been updated on the branch.
