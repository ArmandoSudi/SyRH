# Bank transfer — requirements

Roadmap phase **6.13 Bank transfer file**: once a month is closed, one Excel file per bank with the name, the account
number and the net pay of each agent. Only an account validated by a second person is paid.

Branch: `feature/bank-transfer`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**, section 7.4: `REM-20` (for each bank, the Excel file that goes with the employer's
  transfer order), `REM-28` (an agent without a validated bank account is not paid), `REM-11` (USD only, by transfer).
- **`Q16`, answered on 26 November 2026**: the bank expects the columns name, account number, amount.
- **Already in place**: the banks (1.7); each agent's dated accounts (2.5), entered in Django admin and validated by
  nobody; the circuit of validation (2.11); the saved net pay of each closed month (6.10).
- **Missing**: an account has no validation, and nothing records who was paid, on which account.

## Scope

### In scope **(asked)**

1. **The accounts through the circuit**: entered in SyRH by Rémunération, validated by a superior.
2. **The transfer order of a closed month**: who is paid, on which account, how much; who is left out and why.
3. **One Excel file per bank**, for each order.
4. **An additional order** for the agents left out, once their account is validated.
5. **A transfer returned by the bank**, so that the agent can be paid again.
6. **Demo data**, the user guide and the wrap-up.

### Out of scope

| Item | Where it goes |
| --- | --- |
| The letter that carries the transfer order | Not asked: `REM-20` asks for the file that goes with it. `Q61` |
| Reading the bank's answer or statement | Not planned |
| Checking a number against each bank's format | `Q36` |
| The pay of interns and day labourers | Their statements are paid outside the payroll |
| Entering the real accounts in bulk | The take-over of existing files |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-16. The others are working rules,
each in one place in the code.

### The accounts

- **D1 — An account goes through the circuit (asked)**, as an operation « Compte bancaire ». Saving it submits it at
  once: there is no draft. The superior of its author validates it. The Direction RH approves too only if it sets
  the rule of this kind.
- **D2 — Only a validated account counts.** The accounts recorded before this phase have no operation and count as
  validated, as every row older than the circuit.
- **D3 — A validated account never changes.** A new bank or number is a new account, from a date. This replaces the
  correction in place of 2.5 (D4): otherwise a number could change after its validation.
- **D4 — A rejected entry is corrected, which submits it again, or withdrawn.** A withdrawn entry stays in the
  database and counts for nothing: its number can be given to another agent.
- **D5 — One entry at a time per agent**: while one waits or is rejected, no other is accepted.
- **D6 — Django admin only reads the accounts.** A row entered there would skip the circuit.
- **D7 — The bank and the number are shown to the pay profiles only.** « Validations » shows them to whoever decides,
  beside the account they replace, if they open Paie.

### Who is paid

- **D8 — An order is for a closed month with saved figures.** From its submission, the page shows what the order would
  hold. Making it is refused if this has changed since the page was read: the order is what its author saw.
- **D9 — The account is the one in force on the day of the order**, even for an earlier month: that is the day the
  money leaves.
- **D10 — The order pays the saved net pay** of every agent of the month not yet paid. It is never computed again.
- **D11 — Left out, with the reason**: no account; one waiting for its validation, rejected or valid from a later day,
  when there is no other; a bank closed on that day; a returned transfer (D17). The others are paid without waiting.
  **(asked)**
- **D12 — A change that waits does not hold the pay**: the agent is paid on the validated account, and the page
  says that another one is waiting.
- **D13 — A net pay of zero** is not in any file. It is counted apart.

### The orders

- **D14 — An order is saved and never changes**: month, number (1, 2, 3…), author, day, and a line per agent with the
  name, the matricule, the bank, the account number and the amount as they were.
- **D15 — An agent is paid once per month.** The database refuses a second active line for the same payslip.
- **D16 — Who paid what adds up**: net pay of the month = transferred + left to pay. The page shows the three.
- **D17 — A returned transfer** is marked on its line, with a reason of 10 to 500 characters. The agent is to be paid
  again, but waits for a new validated account: the next order must not send the money to the same place. If the
  number was right, the same one is entered again and validated. Only the Chef de service — Rémunération marks a
  return, since it allows a second payment, and can undo it until the agent is in a new order.

### The files

- **D18 — One file per bank and per order**: a header row « Nom, Numéro de compte, Montant (USD) », then a row per
  agent, by name. No title, no total: the bank reads the rows. The account number is text, so that no zero is lost;
  the amount is a number with two decimals.
- **D19 — The file is made from the saved lines** at each download, a returned line included: it is the file as sent.
  Its name gives the bank, the month and, from the second order, its number.

### Access

- **D20 — Rémunération and its chef** enter accounts and make orders. The Direction RH reads both and downloads the
  files. Nobody else sees anything.
- **D21 — Every entry is in the audit log**: accounts, orders, returned transfers. The module is Paie.
- **D22 — The number of queries is fixed**, whatever the number of agents.

## Findings

- **Demo month of November 2026**: five files, 23 528.29 USD in all, and 4 045.35 left to pay for four agents: the
  month's net pay, 27 573.64, to the cent.
- **Volume**, 500 agents, 470 of them with an account: 0.3 s for the page of the month, 0.2 s to make the order, under
  0.1 s for each of the six files and for the list of accounts. The files add up to the order.
- **Migration**: the 19 accounts of the scratch database are unchanged and count as validated.
- **A failing test can hide** behind « cannot pickle 'traceback' object » when the backend tests run with
  `--parallel`. `uv run --with tblib python manage.py test --parallel` names it.

## To confirm with the ARPTC

- **`Q61` — Transfer files.** Does each bank accept the header row, and does it want a total, a reference or the
  matricule? Must SyRH print the letter of the order too? Who marks a transfer returned by the bank?

## Risks

- **At the start, no account has been checked.** Those already in SyRH count as validated (D2). Rémunération should
  read the list before the first real order.
- **A wrong returned transfer pays twice.** Hence the reason, the chef only, and the audit log.
- **The files hold names, accounts and salaries.** They are never stored by SyRH, but the downloaded ones are.
