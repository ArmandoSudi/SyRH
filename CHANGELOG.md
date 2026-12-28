# Changelog

All notable changes to SyRH, newest first. Each section is written from the git history before
the work is merged.

## 2026-12-28

- Voucher lifecycle (roadmap 7.5): every care voucher shows where it stands today, « Émis », « Utilisé », « Expiré » or
  « Annulé », in the list, its filter, its card and the check of a code.
- Social marks a voucher used with the day of the care, withdraws a wrong mark, and cancels a voucher for good with a
  reason. A cancelled one no longer prints. Only the chef cancels a validated emergency.
- When a right ends after the issue (exit, suspension, end of a dependant or of an agreement), SyRH lists the open
  vouchers concerned and Social decides. An alert warns Social 3 days before an unused voucher expires.
- Run `migrate` (`referentiels.0048`, `social.0008`).
- Social › Factures: the providers' invoices, typed line by line or imported from SyRH's Excel template, kept as the
  provider wrote them, with the total written beside the sum of the lines (roadmap 7.6). Run `migrate`; demo:
  `create_demo_factures`.
- Invoice control: each line compared with its voucher and the price list of the day of the care, ten anomalies with the
  amount contested, an Excel statement, and the status « Facturé » of a voucher (roadmap 7.7). Run `migrate`.
- Circuit of the providers' invoices: Social decides on a contested line, submits, the chef validates and the Direction RH
  approves above a threshold or when an amount is contested; the amount to pay, and a PDF statement of disputes for the
  provider (roadmap 7.8). Run `migrate`, and set « Facture de soins : seuil d'approbation » in Référentiels.
- Medical consumption, from the validated invoices: by agent, beneficiary, provider or month, with an Excel file and the
  acts behind it (roadmap 7.9).
- Exclusions from medical cover, by person or family, dated and approved by the Direction RH; the agents' share of the
  care, taken into the month's pay. Milestone 7 is complete (roadmap 7.10).
- Module Formation: the catalogue of the trainings and the organisations that give them (roadmap 8.1).
- Training sessions: where, when, by whom and at what cost a training is given; agents enrolled together, validated by the
  chef of Formation, withdrawn or refused with a reason (roadmap 8.2).
- Attendance, results and certificates of a training, and a card in the agent's record with the trainings followed and the
  skills acquired (roadmap 8.3).
- Agents in training: neither absent nor unpaid on these days, in pay, on « Présences » and in overtime; an unpaid absence
  or a leave on them is refused, and « Absences » lists who is in training (roadmap 8.4).
- « Formation › Besoins » and « Plan et budget »: what the services ask for, a yearly plan approved by the Direction RH and
  revised by versions, and its budget against the sessions; an enrolment outside the plan needs the Direction RH
  (roadmap 8.5). Run `migrate`.
- « Formation › Statistiques »: agents trained, hours and cost by service, sex, category and training, with an Excel file (roadmap 8.6).
- Documents filled from the agent's record: attestations, decisions and letters, numbered, in PDF, from templates HR edits in « Référentiels › Modèles de documents » (roadmap 9.1). Run `migrate`.
- « Listes »: any list of the staff (agents, dependants, career events, absences, trainings), with chosen columns, filters and sorts, saved, shared, exported in Excel and PDF (roadmap 9.2). Run `migrate`.
- The home page shows the real figures, each by rights: headcount and its splits, planned departures, payroll mass, absenteeism, medical spend (roadmap 9.3).
- Sign-in: a code from a phone for the sensitive profiles, a lock after five failures, a sign-out after thirty minutes without activity, passwords of twelve characters; Django admin signs in through SyRH (roadmap 9.4). Run `migrate`; on a server with shared accounts, set `SYRH_DOUBLE_AUTHENTIFICATION=False` before updating.
- Backups: every night the database, encrypted, and the documents, copied to another site; a restore test every quarter; an email when something is missing; « Système » shows it all; `docs/restauration.md` (roadmap 9.5). On the server, set them up once (`docs/deployment.md`).
- Production prepared: HTTPS site for nginx with a strict content policy, the environment named in a band on test and training, `verifier_production` before opening, updates by version with a backup first, and `docs/production.md` (roadmap 9.6). The installation waits for the ARPTC's server. On the test server, set `SYRH_ENVIRONNEMENT=test`.
- Manuals in French, one per profile, with a common « Prise en main », an administration manual and a training plan with exercises: `docs/manuels`, in Markdown and PDF (roadmap 9.7). The sessions wait for their dates (`Q85`). The full guide in English is up to date, and its HTML went from 79 to 21 MB.
<!-- commits: b78915f fb1ef05 9ebad9b 414bf08 dc3f597 a6c8da7 e5183cc a1c4e00 b663ff0 c99a8b9 78b1f7c b8d89dd 1934c72 545882d 4188c20 02f369a 189807c 074f0b4 ebe49e1 b2aa8db 71b2b10 f209635 d190896 343b4ba c990f05 94a9445 dcfa8b2 88628cc a356d00 b19d12c 8ecbadd 0f77313 c33e8e6 ea7b8a9 7e5fed5 c905115 0c7fb24 8edb0bc 9e1ee8a f989b9a 48b100a c6ee295 e32dd38 a8a6824 e8dc92b ce31182 dd37ebb 6b55ab8 4008a88 79b4c56 6b4cf54 c25e9ad 8b3a96f e89419f 367470a c9ac379 ea064d5 92bc100 ed82f19 be8f5df e02786c 62c6b19 adb7a74 a7ff631 b2a8e9d b28f3f8 0c6c6f1 35a0fff 7490cbb 81df260 4b78882 ec4f64f caa8ce0 f65c3f3 e62471d 8a11c99 1578f41 -->

## 2026-12-27

- Care vouchers (roadmap 7.3): « Social › Bons de soins » issues a voucher at once to an agent « En activité », their
  validated wife or child, at a provider under agreement. Anyone else is refused, with the reason.
- Each voucher has its number (`BS/26/00001`), is never changed or deleted, and is valid 30 days (a dated parameter), or
  less when a right already known to end does. Social keeps the list of care types.
- Emergencies are entered after the care, checked on the day of the care, and count only once the author's superior has
  validated them. A rejected one is corrected and submitted again under its number.
- Social and its chef write, the Direction RH reads. Outside Social nothing shows, in « Validations » or the audit log,
  except to the superior who must decide.
- Run `migrate` (`referentiels.0047`, `validations.0043`, `social.0005`). Demo: `create_demo_bons`, after the pay
  commands; it adds two agents to the Service Social. Open question `Q68`.
- Voucher printing (roadmap 7.4): « Imprimer » on a voucher's card gives one A4 page, with two boxes to sign and a
  verification code in letters and as a QR code. An emergency prints once validated.
- Every print is recorded. From the second one the page is marked « Duplicata n° 1 », then n° 2.
- « Vérifier un bon » finds the genuine voucher of a code, to compare with the paper. The code is on the paper only.
  Social and its chef print and check; the Direction RH checks and sees the prints.
- Run `migrate` (`social.0007`): the vouchers already issued receive a code. Open question `Q69`.
<!-- commits: 9188dcc 899d266 65c7758 a168230 e93b825 92fc2d8 c0a3d58 2bcd3a6 7a21a59 -->

## 2026-12-23

- Hospitals and providers (roadmap 7.1): « Social » gets its first screen, « Prestataires », the hospitals, pharmacies,
  laboratories and opticians the ARPTC works with, with their contact details and the state of their agreement today.
- Agreements are dated and never overlap for one provider; a renewal is added after the earlier one, which stays. The
  number and the end date are optional. Nothing is deleted, and the audit log keeps every change.
- Social and its chef add and correct, the Direction RH reads, every other profile is refused.
- Run `migrate` (`social.0001`). Demo: `create_demo_prestataires`; the user guide, roles matrix and open question `Q13`
  cover the providers.
- Tariff grid (roadmap 7.2): « Social › Tarifs » holds each provider's prices, act by act, in dated versions, in USD or
  CDF. A version applies until the next one, so that SyRH can say what an act cost on the day of the care.
- A version starts from SyRH's Excel template, a copy of the one before, or an empty list. The changes of a file are
  shown before anything is saved; a file with errors is refused whole, with each error's row and column.
- Any version compares with the one before and downloads as Excel. One replaced or cancelled stays readable and no longer
  counts. Social and its chef write, the Direction RH reads and downloads.
- Run `migrate` (`social.0002`). Demo: `create_demo_tarifs`, and `fichier_tarifs_demo` for a file to import.
<!-- commits: 1b7ee57 d0396a2 6c5240f 6908b8e 1ac235f 337d015 3bac65d c5a9add 41275dc -->

## 2026-12-22

- Payslips by email (roadmap 6.20): once a month's closing is approved, Rémunération sends each agent their own payslip
  as a PDF, at the address of their contact details, from the month's detail in « Paie › Périodes ». The worker does
  the sending; a confirmation says how many will leave and how many have no address.
- The report counts the payslips sent, failed, without address or of a deceased agent, with each agent's outcome and
  the mail server's answer. « Renvoyer ce qui reste » never sends a payslip twice. No address is ever shown.
- « Messagerie », for the Administrateur système: the mail server, account, password (stored encrypted) and sender,
  with a test message. Every email of SyRH uses them, the daily digest included; `EMAIL_URL` remains the fallback.
  Needs `migrate` and the worker running.
- Demo: `create_demo_envois` and a local test mail server, `serveur_smtp_essai`; the user guide, deployment notes,
  roles matrix and open question `Q66` cover the sending.
- Parallel run (roadmap 6.18): « Paie › Double paie » compares SyRH's pay with the official payroll's, item by item,
  while the official payroll still pays. Its figures come in an Excel template filled by Rémunération; a file with an
  error is refused whole, with the list of errors. Start it before the first month is closed.
- Every difference is explained in writing, one by one or for many agents at once; the comparison downloads as PDF and
  Excel. During the run SyRH refuses transfers and payslips by email, and marks the payslips not to be issued.
- After two months in a row fully explained, Rémunération submits the switch and the Direction RH approves it: SyRH pays
  the next month. A late change to a month of the run is named in « Calcul » and « État de contrôle », never paid.
- Run `migrate` (`paie.0029`, `validations.0041`). Demo: `create_demo_double`, in place of `create_demo_periodes`, and
  `ecrire_paie_officielle_demo` for a file to import; the open question is `Q67`.
<!-- commits: 213a9f0 b374d79 88370f2 77f6a16 7f30604 ee62bc1 b3748b4 ad11607 0b6d0a6 e133832 0cf01f1 -->

## 2026-12-18

- Bank loan deductions (roadmap 6.19): in « Paie › Prêts et avances », a third kind, « Prêt bancaire », for an agent
  who changed bank or died owing a bank. It is entered from the bank's letter, which is attached, and validated by the
  superior.
- After a change of bank it is withheld by instalments, and refused while the agent is still paid by that bank. After
  a death all of it is withheld with the final settlement. It comes after the ARPTC's own advances and loans, never
  below a net pay of zero.
- « États et déclarations » gives « Retenues pour prêts bancaires » for one bank at a time: what the ARPTC pays that
  bank, in PDF and Excel. SyRH pays no bank (`Q42` to confirm with the ARPTC).
- Run `migrate` (`paie.0027`). `create_demo_prets` and `create_demo_decomptes` add a bank loan each.
<!-- commits: fbeb2b7 45736a1 ff86ed8 41d01bd -->

## 2026-12-17

- Final settlement (roadmap 6.16): « Paie › Décomptes finals » lists the agents who left. Rémunération prepares the
  leave not taken, the indemnities and the deductions with an estimate of the pay, and their superior validates it.
- It is paid with the month of the exit, or with the next one open, even with no day in service. What the agent owes
  is withheld within the net pay, loans in full; what is left is shown.
- « Calcul », the control report and the payslip (« Décompte final / Final settlement ») show it. After a death, the
  pay is left out of the bank transfer and the heirs are named.
- The amounts of the indemnities are typed, until the ARPTC sets its rules (`Q64`).
- Run `migrate`: it adds three items to « Rubriques », `IND-CGE`, `IND-PRE` and `IND-FIN`.
  `create_demo_decomptes` loads examples; run it last.
- Payroll registers and returns (roadmap 6.17), in « Paie › États et déclarations »: the livre, the journal and the
  summary of a month, on the screen, in PDF and in Excel, from the saved payslips. « PROVISOIRE » until approved.
- The figures to declare to the CNSS, the DGI, the INPP and the ONEM, per agent, to copy onto their forms. SyRH sends
  nothing (`Q65` to confirm with the ARPTC).
- « Rubriques »: an « Organisme » says which return counts a deduction or an employer's share.
- Run `migrate`: it adds the INPP and the ONEM, without a rate. Enter it in « Barèmes » before closing a month, or their
  returns give the base and « à renseigner ».
- `create_demo_agents` can be run again after `create_demo_periodes`.
<!-- commits: 420c83b bf9c6a9 a24cb76 28a555b 1f4edda 7831625 df0e0f8 51cce54 0839fd5 e8a69e9 2d4c870 -->

## 2026-12-16

- Typed items and bonuses (roadmap 6.21): every item added in « Paie › Rubriques » now counts in the pay,
  whatever its mode: an amount per grade by days due, a rate of the base salary or of the gross total,
  or an amount or a quantity × rate typed for the month.
- « Paie › Éléments du mois »: Rémunération types bonuses, allowances and advances, for one or several agents
  at once; the Direction RH reads them. They are locked when the closing is submitted and validated with it.
- « Calcul » shows the added items in « Variables », « Avantages » (housing, transport and added benefits) and
  « Retenues ». Deductions above the pay make the agent « À compléter », with the excess.
- The CNSS, the IPR and the union dues stay on the base salary only (`Q56`, `Q57` to confirm with the ARPTC).
- Run `migrate`. Then check « Rubriques » and « Barèmes »: an item already open and without a scale makes the
  agents « À compléter »; close it or enter its scale.
- `create_demo_elements` loads four items and five entries; run `create_demo_calcul` first.
- Payroll run (roadmap 6.10): submitting the closing of a month saves the figures of every agent, a payslip
  with its lines, and the circuit approves them. It is refused while an agent is « À compléter ». A
  rejected month is computed live again.
- « Calcul » offers the closed months and says whether it shows a simulation or saved figures;
  « Périodes » and « Soumettre la clôture » show the agents paid, the gross, the deductions and the net.
- A submitted month locks the scale versions dated before its end, and the rules of the items it paid:
  enter a new version instead.
- The CNSS of the months paid before an agent's affiliation is withheld with the first pay after it, as far
  as the net pay allows (`Q51` to confirm with the ARPTC).
- Run `migrate`. The months already closed have no figures and give no CNSS catch-up; a closing still in
  the circuit must be rejected, then submitted again.
- Payslips as PDF (roadmap 6.11), in French and English with the ARPTC's logo, for an agent or the whole staff,
  from « Calcul » and « Périodes ». They print the saved figures, so a reprint gives the same content.
- Until the Direction RH approves the closing, a payslip is marked « PROVISOIRE », and so is its file name.
- « Paie › En-tête du bulletin »: Rémunération enters the address and, if needed, another logo, by date, with a
  preview. A closed month locks its header.
- Run `uv sync` (ReportLab) and `migrate`, sign in again for the new rights, then enter the ARPTC's address:
  payslips print without one until then (`Q58`, `Q59` to confirm with the ARPTC).
- `create_demo_periodes` also loads a header with an example address.
- Control report (roadmap 6.12): « Paie › État de contrôle » compares each agent's pay with the month before, or
  any earlier one, item by item, with the cause of every difference, the entries, the exits and the totals;
  filters, PDF and Excel.
- A file changed after the last paid month without a validated event is an anomaly. The closing is refused until
  it is corrected, or justified in writing by Rémunération or its chef.
- The report is saved with the closing, for the chef and the Direction RH who approve it (`Q60` to confirm).
- Run `migrate`, then sign in again for the new rights. In the demo months, one hiring date is now corrected after
  the closing, so there is an anomaly to justify.
- Bank accounts (roadmap 6.13): « Paie › Comptes bancaires » lists every agent's account. Rémunération enters one,
  its superior validates it in « Validations », and only a validated account is paid. A validated account no longer
  changes: the next one takes over from its date. The administration site only shows them.
- « Paie › Virements »: the transfer order of a closed month and one Excel file per bank, with the name, the account
  number and the amount. Agents without a usable account are listed with the reason, then paid by an additional
  order; nobody is paid twice.
- The Chef de service of Rémunération can mark a transfer sent back by the bank: the agent is paid again once a new
  account is validated (`Q61` to confirm with the ARPTC).
- Run `migrate`, then sign in again for the new rights. The accounts already recorded count as validated: read the
  list before the first real order. `create_demo_virements` loads accounts and an order.
- Retroactive adjustments (roadmap 6.14): what a late decision changes in the closed months is paid, or withheld,
  with the next pay, item by item, at the rates of the month concerned: a promotion, a birth or an absence
  recorded late, a scale dated back. The payslip names each month.
- When an agent owes more than the net pay, it is zero and the rest, the « Trop-perçu », waits for the next pay.
- « Calcul » shows the adjustments with their causes, and names the agents no longer in service. « État de
  contrôle » asks for a justification, under « Rappel », when no validated event explains one.
- Run `migrate`: it adds the item « Trop-perçu » (`TRP`). The first closing afterwards settles every difference since
  the first month with saved figures: read « Calcul » and « État de contrôle » with care (`Q62` to confirm with the
  ARPTC).
- Loans and advances (roadmap 6.15): « Paie › Prêts et avances » holds what the ARPTC lent. Once the superior has
  validated it, the pay withholds the instalment each month until it is repaid. The payslip prints what is left.
- The instalments come last and never bring the net pay below zero: what a pay cannot bear is withheld after the last
  month. Rémunération can suspend a loan, record an early repayment or stop it, each change being validated.
- Run `migrate`, then sign in again for the new rights. It adds the item « Remboursement d'avance »: an advance
  recorded in the new tab must not be typed in « Éléments du mois » too. `create_demo_prets` loads examples. No limit
  is set on the amounts yet (`Q63` to confirm with the ARPTC).
<!-- commits: 175063f 9c94d44 7adad95 67957cf 1d81daf 9b021fd 8f471db ef96afc dd07f3e 23abc36 69fbe9f e4d91af d497b9a 0070520 980508a 887adbe f257d8d 721428e 252370b 5f5e70d 6d894a4 35f4e5b ea725d3 82ee47c b182847 8f40277 4618e4f db09929 38aeafd 35f3012 13e6885 2548184 3c750a6 a3fd65f abb091f ee5c949 -->

## 2026-12-15

- Pay scales: each pay item that takes values gets dated versions — an amount per grade, a rate,
  the IPR brackets or the family allowance amounts — shown in a new « Paie › Barèmes » tab, where
  Rémunération adds a version from an effective date or corrects one, and the Direction RH reads
  them (roadmap 6.2). Run `migrate`: it creates CNSS 5 %, union dues 2 % and family allowances
  20/30 USD from 1 January 2015.
- `create_demo_baremes` loads fictional grade amounts and the example IPR brackets.
- Pay period: « Paie › Périodes », now the first tab of Paie. Rémunération opens the months in
  order, starts the work once the month before is closed, and submits the closing; its chef
  validates it and the Direction RH approves it. A closed month never changes nor reopens (roadmap
  6.3). Run `migrate`.
- `create_demo_periodes` loads two closed months and one in progress; run `create_demo_agents`
  first, which links the demo accounts of Rémunération to agents.
- « Mes saisies »: a rejected monthly statement is no longer tagged « Incomplet ».
- Base salary and prestation: « Paie › Calcul » shows, for an open month, each agent's days due on
  26, base salary, transport and deduction for unjustified absence, split by days when the agent
  is hired, leaves, is suspended or changes grade. Computed live, not stored (roadmap 6.4). Run
  `migrate`: the transport item gets its role.
- `create_demo_calcul` loads three agents for it; run `create_demo_baremes` and
  `create_demo_periodes` too.
- Seniority bonus: « Paie › Calcul » adds each month the grade's amount per year × the completed
  years on the 1st, by days due, and the gross total so far (roadmap 6.5). Rémunération must enter
  the seniority scale first: without it, agents with a completed year are « À compléter ».
- `create_demo_calcul` adds a fourth agent, whose anniversary falls in the current month.
- Housing and transport: « Paie › Calcul » adds the housing of the grade, by days due, and no longer
  pays the transport for days of sickness and maternity (roadmap 6.6). Run `migrate`: the housing
  item gets its role. An agent whose grade has no housing amount is « À compléter ».
- Family allowances: « Paie › Calcul » adds an amount per dependent child and one for the wife to the
  gross total, counted on the 1st of the month and paid by days due (roadmap 6.7).
- School bonus: Rémunération marks the month that pays it, one per calendar year, in « Paie ›
  Périodes »; it is paid per child by grade, six children at most (roadmap 6.7). Run `migrate`, and
  enter its scale first: without it, agents with a child are « À compléter » that month.
- `create_demo_calcul` adds a fifth agent, with seven children.
- Deductions and net pay (roadmap 6.8): « Calcul » takes the CNSS, the IPR and the union dues from the
  base salary really paid, and shows the net pay and the employer share; the catch-up comes with 6.10.
- CNSS numbers, entered by Rémunération in Django admin. New migration: run `migrate`; an agent
  without a number pays no CNSS.
- Variable items (roadmap 6.9): pay takes absences and overtime from the month's validated « Relevé pour
  la paie ». Until then « Calcul » says the figures are provisional, and the month cannot be closed.
- « Calcul » pays overtime (base salary / 26 / 8, plus the band's rate) and interims (the agent's own grade),
  and withholds the deduction decided by a sanction, without showing the sanction to Rémunération.
- Run `migrate`: it adds the parameter « Heures de travail d'un jour de paie » (8) and the pay item `DEC`.
  Enter the interim scale and the overtime rates, or the agents concerned are « À compléter ».
- Corrections of earlier months are shown, not paid yet (6.14). Open questions Q52 to Q55 added.
- `create_demo_calcul` adds a sixth agent, with overtime, an interim and a deduction by decision.
<!-- commits: 7560b83 187102e 0611ff8 401843c f9f97d4 148495f 056e4cf 33cc39b 8364502 b8a42c2 db3b1fd 2568736 a1857cc 2a9e539 596def3 064481d b8e92e2 9956da6 3fffd40 0cef1b1 f9d0034 32b231c 9f297e8 5289372 e52aedd a57d940 ee45e9f 7e1e142 a43be04 6c9c3e7 75c79af 8199f42 ce81f4d c7ffb34 1d764e3 e76741a c5bf953 3e0bbc3 69b3a22 053869f -->

## 2026-12-14

- Constitution: the pay rules settled with Rémunération (prestation over 26 days, IPR brackets,
  union dues, CNSS, family allowances, school bonus, loans, payslips by email) and new exit reasons.
- Roadmap: consultants register (5.10), new exit reasons (3.9), bank loan deductions (6.19) and
  payslips by email (6.20); open questions Q40 to Q43 added.
- Role matrix (`docs/matrice-roles.md` and its PDF): which modules and features each profile reads
  or edits. The stakeholder PDFs and the scripts that build them and the test guides are now in git.
- Exit reasons (roadmap 3.9): each reason says whether it applies to agents, interns or
  consultants, at least one; « S'applique à » column and switches in Référentiels › Sorties et
  suspensions. An agent's exit only takes the agents' reasons. Run `migrate`: existing reasons
  apply to agents.
- `create_demo_sorties` adds licenciement, révocation, inaptitude, the two contract ruptures, the
  end of an internship and of a consultancy.
- Roadmap: the consultants register (5.10) moves to a backlog section after Milestone 9, ARPTC
  rarely hiring consultants; Milestone 5 is complete.
- Pay items: a new Paie module whose « Rubriques » tab lists the items a payslip can hold, in
  payslip order, with French and English labels, nature, calculation mode with its base or role,
  taxable and contributable tags; the ARPTC's sixteen items are created by a migration, and
  Rémunération edits them while the Direction RH reads them (roadmap 6.1).
<!-- commits: 1cf6bde 83ed5eb e5bdd90 608c892 f89537d 2b9e481 b572446 2e98228 dde2fb3 d38a85b cc34e4b 0e594ec c2cc60d cb3bb8e -->

## 2026-12-08

- Monthly attendance report (roadmap 5.7): « Présences » in the menu shows each month's expected,
  present and absent days by agent and by service, Monday to Friday without holidays, with the
  absenteeism rate. Always live, with an Excel file and an A4 landscape printout.
- Absence types have a « Compte dans l'absentéisme » setting, ticked at first for maladie, absence
  autorisée and absence injustifiée, and editable at any time. Run `migrate`.
- Interns (roadmap 5.8): « Stagiaires » in the menu, a register apart from the agents', with each
  internship, extension and early end validated by the superior, and optional encrypted documents.
- « Fin de stage » alerts 30 and 7 days before the end, and a numbered internship certificate printed
  on A4. Alerts and the daily email can now be about an intern.
- « Primes du mois » lists the month's internship allowances, with an Excel file. « Engager » opens the
  hiring form with the intern's identity filled in and links both files.
- `create_demo_stagiaires` joins the demo data. Run `migrate`.
- Day labourers (roadmap 5.9, last of Milestone 5): « Journaliers » in the menu, a register apart from
  the agents', with each engagement's service, task and daily rate validated by the superior.
- « Jours prestés » is a monthly grid of the days worked. Its statement for pay is validated, then
  frozen; a day changed later comes as a correction in the next one. Excel file included.
- « Engager » also hires a day labourer without retyping their identity.
- `create_demo_journaliers` joins the demo data. Run `migrate`.
<!-- commits: 9d551fb 8bb4247 b4e9e50 6e952fc 3e177e4 507c8e3 836d85c 71426b8 09fa6a3 0618dcf 5f47e90 c812a04 e76e7ed 016dba9 347b991 ab2055b 8233ece 300ce68 434f7fd -->

## 2026-12-07

- Public holidays: a dated « Jours fériés » tab in Référentiels, every year or one year only,
  seeded with the eleven DRC holidays (6 April and 2 August from 2023) and edited by the reference
  editors. Two new parameters, « Jours de congé acquis par mois de service » (1) and « Années
  d'ancienneté pour un jour de congé en plus » (5), seeded from 2015. Run `migrate`.
- Annual leave (roadmap 5.3): leave counts working days, Monday to Friday, holidays left out; an
  agent earns one day per month of service plus one a year per five years of seniority; untaken
  days carry one year, then are lost. An opening balance (« Solde initial ») goes through the
  validation circuit and replaces the carry of its year. API at `/api/agents/<id>/conges/`.
- A leave beyond the balance on its first day goes on to the Direction RH at submission, whatever
  the absence circuit says; the Validations page shows « Au-delà du solde : N jours. ».
- The fiche has a « Congé annuel » card (year picker, each term of the balance, the year's leave,
  the opening balance), and the absence dialog shows a leave's working days, the balance after it
  and the warning beyond it.
- « Planning des congés » in the menu: a month of annual leave by service, validated and pending
  leave, weekends and holidays shaded. `create_demo_conges` loads demo balances and leave (added
  to the demo loop in `docs/deployment.md`); user guide sections on all of it.
- Maternity leave (roadmap 5.4): for female agents, SyRH sets the last day three months after the
  first; optional expected and actual birth dates, hidden from profiles that may not read them, in
  the audit log too. Absence types carry a « nature » (ordinaire, maladie, maternité). Run
  `migrate`.
- Sick leave adds up over 12 rolling months, shown in the absence dialog and on the fiche; past
  six months, the leave goes on to the Direction RH with its reason.
- « Maladie et maternité » in the menu, for Administration du personnel, Rémunération and the
  Direction RH: each month's validated leave with its days and effect on pay.
- Three alerts: sick leave limit near, return from maternity leave, repeated sick leave (a new
  parameter, 3 in 12 months). `create_demo_maladies` joins the demo loop in `docs/deployment.md`.
- Days of absence for pay (roadmap 5.5): the days that change each agent's pay, counted Monday to
  Saturday from the validated absences, holidays left out, 26 for a full month (a new parameter,
  « Jours de paie d'un mois complet »). Run `migrate`.
- A monthly absence statement: submitted by Administration du personnel, validated by the superior,
  then frozen; later changes come as plus or minus days in the next statement.
- « Absences pour la paie » replaces « Maladie et maternité » in the menu. Its « Saisie du mois »
  grid records the absences of a whole service in clicks. `create_demo_releves` joins the demo loop.
- Overtime (roadmap 5.6): « Heures supplémentaires » in the menu records the same work for several
  agents at once, with the signed prior authorisation; SyRH splits the hours between working day,
  night, weekly rest and public holiday. A card on the fiche corrects or cancels. Run `migrate`.
- Référentiels has a « Heures supplémentaires » tab for each band's dated rate (none seeded), and
  parameters for the night (19 h to 5 h) and a monthly ceiling (empty at first); past the ceiling,
  an entry goes on to the Direction RH.
- « Absences pour la paie » becomes « Relevé pour la paie »: the monthly statement now freezes the
  overtime too, with later changes corrected in the next one. `create_demo_heures_sup` joins the
  demo loop.
<!-- commits: 6ccd541 46498f7 eb7e049 9a09515 ab182fa 028e1d8 c912399 91964f1 4d04493 2186b94 0e6c17c e558d53 25ff990 c96b135 69bf628 7742f27 1155a8b f0cbb77 4e1c1eb 00338e2 7dc45d4 a57fc4e ae5fdb4 8e27a5f d6bdba7 05989c0 -->

## 2026-12-06

- Absence types (roadmap 5.1, opening Milestone 5): a dated reference table of the kinds of leave
  and absence, each with its effect on pay (rémunérée, transport non versé, retenue sur salaire,
  non rémunérée), an optional required piece, a maximum duration in days or months, whether it
  counts against annual leave and whether it goes through validation. Its rules are fixed once a
  type is used. API at `/api/referentiels/types-absence/`, edited by the reference editors.
- Migrations `referentiels.0023` and `0024` load the seven `ADM-02` types (congé annuel, congé de
  circonstance, maladie, maternité, mission, absence autorisée, absence injustifiée), open from
  the day of the migration: run `migrate`. Maladie and maternité get the certificat médical and
  mission the ordre de mission when those document types exist; otherwise set them on the tab.
- Référentiels has a new « Absences » tab: the list at a chosen date, with pay effect tags,
  search, and add, correct, replace and close for the editors. `create_demo_pieces` adds the
  ordre de mission and links the pieces. User guide section « Absences ».
- Absences (roadmap 5.2): Administration du personnel records an agent's absences on the fiche,
  with the type's piece chosen among the agent's documents or uploaded from the form. Dates stay
  within a contract, before any exit and outside a suspension, without overlap and within the
  type's maximum. An absence goes through the validation circuit, or is validated at once for a
  type « Sans validation »; once validated it can be shortened (« Retour anticipé ») or cancelled
  with a reason, and stays in the timeline and the audit log. API at `/api/agents/<id>/absences/`
  and `/api/agents/absences/`.
- A new « Absences » page lists every absence, filtered by agent, type, service, period and
  status, for every agent reader; a row opens the fiche at its absences.
- Migrations `agents.0022`, `referentiels.0025`, `0026` and `validations.0018`, `0019`: run
  `migrate`. Absences validate without Direction RH approval, and « Maladie » becomes « Retenue
  sur salaire » when it is still unused. `create_demo_absences` loads one absence per status
  (added to the demo loop in `docs/deployment.md`). In the demo, Administration du personnel now
  reads the certificat médical. User guide sections on recording an absence and on the page.
<!-- commits: 4cfd85b 94dd212 a3ee3ea 62f50e4 624fdbe 36f975a 651e44f fcbd147 f242a02 32a5b5a a446774 67010e6 4de3fcd d63b1f5 0f34a2e -->

## 2026-12-04

- Notifications (roadmap 4.4, closing Milestone 4): alerts are now « vues » per user. The bell in
  the top bar shows the unseen count (« 9+ » past nine) and opens the ten latest open alerts; a
  click marks one seen and opens the Alertes page, « Tout marquer comme vu » marks them all.
- The Alertes page tags unseen alerts « Nouvelle » with « Marquer comme vue »; the dashboard card
  « Mes alertes » (unseen count, five soonest) replaces « Enfants atteignant 25 ans », whose
  endpoint `/api/agents/echeances-enfants/` is removed.
- Daily email digest: after a successful morning run, each recipient with an address gets one
  French email listing the alerts that run opened for them, grouped by type; sent once per run,
  failures kept on the run, `manage.py envoyer_resume` to retry. Opt-out on a new « Mes
  préférences » page from the account menu (`PATCH /api/auth/preferences/`).
- Settings: `EMAIL_URL` (SMTP), `DEFAULT_FROM_EMAIL` and `SYRH_URL` in `.env`; without
  `EMAIL_URL` emails print in the worker's log. See `docs/deployment.md` « Email ». Migrations
  `accounts.0005`, `alertes.0002` and `alertes.0003`: run `migrate`. Demo accounts get
  `<name>@syrh.example` addresses; user guide sections with screenshots.
- Roadmap 4.3 ticked: the child reaching 25 shipped with the alert engine (4.1).
<!-- commits: 29fad7f c871ccb 6458538 e123830 0ee8cf9 8073c6b 16cad5c 2ad9fc2 edcf1f8 93f7cf0 a4ab0d9 -->

## 2026-12-03

- Retirement forecast (roadmap 3.7): a new **Retraites** page, open to every agent reader, lists
  the agents in service by the year of their last day in service (the day before 65 years of age
  or 30 years of career, whichever comes first), overdue agents first.
- The forecast marks agents due within 3, 6 or 12 months, notes a stopped career or incomplete
  data, filters by horizon (1 to 15 years), unit and reason, and exports to Excel.
- The agent's summary shows **Retraite prévue le …** with its reason and mark.
- Demo: three agents' birth dates now follow today's date, so the forecast always shows an agent
  due within 3 months, one within 12 and one overdue; user guide section with screenshots.
- Sanctions and distinctions (roadmap 3.8, closing Milestone 3): Gestion de carrière records an
  agent's sanctions and distinctions on their decision from a new **Sanctions et distinctions**
  list of the Carrière card; a sanction is validated by the superior then approved by the
  Direction RH, a distinction stops at the superior.
- The type sets the fields: a retenue's percentage and months, a mise à pied's last day (it
  changes no status), a prime's amount in francs; pay will read the deduction and the amount of
  validated entries (Milestone 6). Types are kept in a new Référentiels tab.
- Sanctions are confidential: only the Carrière profiles, the Direction RH and the Auditeur read
  them (list, timeline, event pieces); other agent readers see the distinctions only.
- Migrations `referentiels.0016`, `agents.0021`, `validations.0016` and `validations.0017`: run
  `migrate`. `create_demo_agents` now loads the demo types and adds a validated blâme, a retenue
  awaiting approval and a distinction; user guide sections with screenshots.
- Alert engine (roadmap 4.1, opening Milestone 4): a daily run turns upcoming deadlines into
  stored alerts, one per lead time reached; alerts go past due, and resolve when their deadline
  goes away. Each run is journalled with its counts or its error; two runs never overlap.
- Background jobs: Django Tasks queued in PostgreSQL (`django-tasks-db`), run by `db_worker`.
  New systemd units `syrh-worker.service` and `syrh-alertes.timer` (daily at 06:00), installed
  by `deploy/update.sh`; commands `planifier_alertes` (queue) and `calculer_alertes` (run now).
- First alert kind: a child reaching 25, 90 and 30 days ahead, for Administration du personnel,
  its chef de service and the Direction RH. Alert types, their lead times and recipient profiles
  are edited in a new **Alertes** tab of Référentiels, which also shows the last run.
- A read-only **Alertes** page, in the menu for recipients only: open alerts soonest first,
  past due and resolved on demand, and the last run's state.
- New dependency and migrations `referentiels.0017`, `referentiels.0018` and `alertes.0001`:
  run `uv sync`, then `migrate`. `create_demo_agents` adds a second child near 25 and computes
  the alerts; user guide section with screenshots.
- Career alerts (roadmap 4.2): five more alert types for Gestion de carrière, its chef de
  service and the Direction RH: end of probation (30, 15 days), end of a CDD or stage (90, 30;
  none when a validated contract follows the next day), retirement (365, 180, 90 days, from the
  forecast), end of a suspension (30, 15; a renewal moves it, the reprise settles it) and end of
  an interim (30, 7). Validated entries only; an exit on or before the due date settles it.
- The « Alertes » page names what each alert is about (the contract, the suspension, the
  interim with its dates, or the retirement's reason). Migrations `referentiels.0019` to
  `referentiels.0022`: run `migrate`.
- Demo: a 16th agent, a recent hire on probation; Kabeya's CDD, Mbuyi's interim and Ngalula's
  suspension now end soon after the first run, so each career alert shows; user guide table of
  the alert types with a new screenshot.
<!-- commits: b1a1164 053f444 4bed091 73795bf 08be7d5 41b43e1 b0b23dd fa17e65 e876762 58cf071 1c20954 4de8f1b 9672ff3 c956847 7ecb46c 51e668d 5639901 15edfb8 1704a86 946c06d 8404151 d8e9432 ea8d9ca c85f28b 27b8cd6 2938b47 42b9d48 dd64a67 846839b c7f4104 6e5a72a 9d2d60a f3f06a7 fe66c91 -->

## 2026-12-02

- Suspensions (roadmap 3.4): Gestion de carrière records a mise en disponibilité or a
  détachement from the new **Positions** list of the Carrière card, on its decision, within the
  type's longest period; **Renouveler** adds a period up to the type's limit (one for a mise en
  disponibilité), and **Reprise de service** ends the suspension, early or late.
- While a validated suspension lasts, the agent is **En disponibilité** or **Détaché** (summary,
  agent list filter), flagged "Reprise attendue" past the planned end; they neither validate nor
  submit, their post counts as vacant, and pay and medical care will give them nothing.
- Each suspension type now has a **Nature** (mise en disponibilité or détachement), set on the
  existing types by migration. Migrations `referentiels.0015`, `agents.0019`,
  `validations.0012` and `validations.0013`: run `migrate`. `create_demo_agents` adds two demo
  suspensions when `create_demo_sorties` has run.
- Seniority (roadmap 3.5): a validated suspension whose type does not count toward seniority
  (the mise en disponibilité) now stops it until the reprise; the agent summary shows the days not
  counted and the next annuité, or « Annuité suspendue ». The same count will give the 30 years of
  career.
- An HR test guide for Milestones 1 and 2, in French, built by `docs/build_guide_rh.py` into the
  ignored `docs/test-guide/` (it prints the demo password).
- Exit (roadmap 3.6): Gestion de carrière records an agent's exit from the **Sortie** block of the
  Carrière card (reason, last day in service, decision); the superior validates it and the
  Direction RH approves it. From the next day the agent is **Sorti**, leaves the default agent
  list, nothing can be entered after that day, they no longer validate or hold a post, and their
  SyRH account can no longer sign in. A death lists the ayants droit.
- The dependants on a past day no longer include a child born, or a wife married, after it.
- Migrations `agents.0020`, `validations.0014` and `validations.0015`: run `migrate`.
  `create_demo_agents` adds a retired demo agent when `create_demo_sorties` has run.
<!-- commits: 16ed2aa f4d2df2 6efdc6a c0cd5f1 d3ddd3c 0d42884 8c1a994 8f29336 694f161 487f3ed 102e4ba 2ed3680 d7f6e32 4fba8b9 d197168 8095510 2a301b7 d3fad08 15fabbe 52cc75c -->

## 2026-12-01

- Promotions and échelon advancements (roadmap 3.1): Gestion de carrière records them from the
  new **Carrière** card on the agent summary, with the decision reference and date (required for
  a promotion). Only higher classifications are offered, one change at a time, and the old grade
  stays in force until the change is validated; a promotion also needs the Direction RH's approval.
- The timeline shows each promotion's decision, and moving to the new grid of the same grade now
  counts as an advancement, not a promotion.
- Migration `agents.0016` adds the decision fields: run `migrate`. Run `create_demo_users` before
  `create_demo_agents` to get the demo promotion that awaits approval.
- Transfers and function changes (roadmap 3.2): Gestion de carrière records them from the
  **Postes** list of the Carrière card, always with their decision, and the superior validates
  them. A unit has one chef de bureau, chef de service or directeur at a time, at hiring too: SyRH
  names the current holder. Once validated, entries waiting for an outgoing chef go to the new one.
- The career dialogs now show a general refusal (such as "same post") next to field errors.
- Migration `agents.0017` adds the decision to assignments: run `migrate`.
- Interim assignments (roadmap 3.3): Gestion de carrière records, from the **Intérims** list of the
  Carrière card, an agent holding a chef de bureau, chef de service or directeur post for a
  period, on its decision. SyRH names the holder replaced (or a vacant post), refuses overlaps
  and the agent's own post, and the summary shows the interim in force today.
- While a validated interim is in force, the interim holder validates the entries that would go to
  the replaced holder, Direction RH approvals included, and hands them back after the last day.
- Migrations `agents.0018`, `validations.0010` and `validations.0011` add interims and their
  approval rule (off): run `migrate`. `create_demo_agents` adds two demo interims.
<!-- commits: 813c886 dafa85c 1bd8e67 98cdf23 3ebac45 1c083f7 9585f4c 595b278 1810ee2 f3e7ad4 45b3eb7 5911a07 dd11cc3 55c1aee 79e0ab1 5dea811 6175df6 f9e240b e573ba2 fdf0141 49c3027 f289328 c6848d6 -->

## 2026-11-29

- Data import (roadmap 2.15): the Direction RH loads existing agents, their contracts,
  assignments, classifications, wives and children from an Excel template downloaded from SyRH
  (**Agents → Importer des dossiers**). **Vérifier** lists every error by sheet, row and column
  without saving; **Importer** saves everything or nothing. Imported rows count as validated;
  each import is journaled and the same file is refused twice. Milestone 2 is complete.
- New backend dependency `openpyxl`: run `uv sync`, then `migrate`. The server needs the new
  120-second timeout in `deploy/` (gunicorn and nginx), installed by `update.sh`.
<!-- commits: f99dabd 82b380c 4cb917a 48c0a04 2583200 61f2d11 2500703 aa66382 -->

## 2026-11-27

- ARPTC answers: the validation hierarchy follows the author's function (directeur, chef de
  service, chef de bureau, attaché de bureau), only Direction RH staff use SyRH for now, and a
  département is a direction.
- Validation workflow (roadmap 2.11): every hiring, renewal, mutation, promotion and échelon
  advancement is a draft, submitted to the author's superior, validated or rejected with a reason,
  and approved by the directeur when its type requires it (a setting in Référentiels → Circuits de
  validation).
- Only validated entries are in force: a new hire shows « Engagement à valider » until then.
  Missing pieces block submission, and a submitted entry and its pieces are frozen.
- New **Validations** page (À valider, Mes saisies, Suivi for the Direction RH) with a count in
  the menu; the agent summary shows each event's status and a **Soumettre** button.
- Functions get a hierarchical level and user accounts a link to their agent, set by the
  administrator in `/admin/`. Run `migrate`; for the demo, rerun `create_demo_users` and
  `create_demo_agents` (new account `demo.chef-bureau-carriere`).
- User guide: new Validations section and screenshots; hiring screenshots retaken.
- Wife (roadmap 2.12): Administration du personnel records an agent's wife from a new
  **Dépendants** card on the summary; refused for a female agent, one per agent. She is a
  Mariage event needing the marriage certificate, and a dependant once validated. Run `migrate`;
  for the demo, rerun `create_demo_agents` and `create_demo_users`.
- Children (roadmap 2.13): Administration du personnel records each child of a male or female
  agent, with no maximum, from the **Dépendants** card, which lists them with their age. A child
  is recorded once across agents and refused past the age limit; it is a Naissance event needing
  the birth certificate, and a dependant once validated. Run `migrate`; for the demo, rerun
  `create_demo_agents`.
- End of dependant status (roadmap 2.14): **Fin de qualité** on a validated wife or child records
  a death, a divorce or a child's marriage, with the piece of its cause, under the validation
  workflow. A child stops counting at 25 with no entry; the dashboard lists children reaching 25
  within 90 days; an agent can remarry once the previous wife's end is validated. The agent
  detail now returns `conjoints` (every wife). Run `migrate`; for the demo, rerun
  `create_demo_agents`.
<!-- commits: 5782506 f2dee38 ca7fe96 0a9f210 91bab2a 90f6e6d 26d83a7 488beab c07da49 88e2799 6eceb64 35371be 4ca99a2 c2be15a 3280bd3 1077930 28d6014 67e3dcc 56ba500 7156929 2d27278 204347e de8f51b bdc2b53 fd7239c 23f4862 bb7d246 4721a86 0e7baa8 cb4c029 -->

## 2026-11-26

- ARPTC answers recorded: 21 open questions settled and 5 partly answered, with the organigramme
  under Q27; the cahier des charges, `missions.md` and the roadmap now follow the settled rules.
- The hiring form proposes matricules as `AR/0013/26` (Q5), continuing the earlier
  `ARPTC/<n>/<year>` sequence.
- Contact details are read and corrected by the Direction RH only (Q35): Gestion de carrière still
  enters them at hiring; other profiles no longer get them in the agent detail or the audit log.
  Run `migrate` so the group setup removes the old rights.
<!-- commits: 4c644b7 a70c2d1 6492efe -->

## 2026-11-23

- Agent summary page (roadmap 2.10): `/agents/<id>` shows the agent's header (status, age,
  seniority, hiring date), current post, identity, contact details and a dated timeline.
- Age and seniority are computed by the server (`durees.py`) and returned by the agent detail,
  with the contract in force; each event of the events endpoint now carries what it recorded.
- The bank account card shows to Rémunération and Direction RH only; others never request it.
- Agents list rows now open the summary; it links to the agent's Pièces page and back.
- "Imprimer" prints the summary on A4 without menu or buttons; any page now prints in the
  light theme, even from the dark one.
- User guide: "The agent's summary (Fiche de l'agent)" with two screenshots.
<!-- commits: fdb3226 eaa42e1 dd9600b 2fb76db 23f5900 7ac815a 8a4d4e5 6c47bf3 -->

## 2026-11-22

- Bank account (roadmap 2.5): Rémunération and its chef add and correct accounts on a "Comptes
  bancaires" admin page and now view agents read-only, to pick one. Never deleted.
- `/api/agents/<id>/comptes-bancaires/` returns an agent's accounts and the one in force today,
  for Rémunération, its chef and Direction RH only; the agent list and detail carry no account.
  Run `migrate`; `create_demo_agents` now also loads the demo banks and gives agents accounts.
- Document storage (roadmap 2.6): agents' scanned documents (PDF, JPEG, PNG) are stored
  encrypted with Fernet and served only through authenticated endpoints, never by URL.
- New "Pièces des agents" page: pick an agent, then open, download, add (with progress) and
  retire their documents. Gestion de carrière and Administration du personnel add and retire.
- Uploads are checked on their content, against the new size parameter (10 Mo in the demo) and
  for duplicates; a wrong upload is retired with a reason, never deleted.
- Document types can be confidential, read only by chosen profiles (demo: medical certificate
  for Social, identity document for the career and staff services); others never see them.
- **Action needed:** set `SYRH_DOCUMENT_KEYS` in `backend/.env` (see `.env.example`); SyRH
  refuses to start without it. Keep the key safe: losing it loses every document. Run `migrate`;
  the test server also needs the new nginx limit and document directory (`docs/deployment.md`).
- User guide section with screenshots; open questions Q37 (confidential types) and Q38 (virus
  scanning).
- Documents on events (roadmap 2.7): an agent's documents can be attached to their events;
  one document can justify several events, a wrong link is removed but kept in the history.
- Contracts, assignments and classifications are events, their kind worked out from the history:
  Engagement, the new Renouvellement de contrat, Mutation, Promotion and the new Avancement
  d'échelon. Each lists the pieces required on its own date and says Complet or what is missing.
- "Pièces des agents" gains an "Événements et pièces exigées" section to attach an existing or a
  new document, and remove links. Confidential pieces count for all but only their readers see
  them. Run `migrate`; open question Q39 (renewal and échelon pieces).
- Agent list (roadmap 2.8): the Agents menu now opens a searchable list — matricule or name
  (case and accents ignored), service with its sub-units, grade, function, status — at a chosen
  date, 25 agents a page, filters kept in the address. A row opens the agent's documents.
- An agent's status is computed from the contracts: En activité, À venir, Sans contrat en cours,
  Sans contrat. The top-bar search opens the list; the Pièces picker searches as you type.
- `/api/agents/` is now paginated and filterable (breaking for any other caller). Run `migrate`
  (installs PostgreSQL `unaccent`); `create_load_agents` generates thousands of test agents.
- Agent creation form (roadmap 2.9): Gestion de carrière hires an agent from "Nouvel agent" on
  the list — identity, optional contact details, first contract, assignment and classification —
  saved all at once or not at all, every refusal shown under its field.
- The form proposes the next matricule (ARPTC/<n>/<year>, editable), warns about an agent with
  the same name and birth date, then opens the new agent's Pièces page on the hiring pieces.
- `POST /api/agents/` now hires (agents themselves stay read-only); nested API errors reach the
  screen as `section.field`.
<!-- commits: b53a19c ecef031 b3296b9 26b0823 dbca804 df86d0e 1b09f83 7a5db67 00b4be2 0775e62 d576192 5a743a3 89905ff 8258e2d e7dd806 09f803c 0427e87 d320dfc d773237 1cad5b4 c28c869 267db12 b8f15f7 3b4f811 bfdf633 863f44c 507c39b 1b45e8c 215b51e ce3bb36 61da7ca 5fa455e 2416ec5 7358de5 fa7cd57 200c792 62b118e 5a3d3bb 16ce196 3f2c6b2 8bcc1ce f46aa14 -->

## 2026-11-21

- Agent identity (roadmap 2.1), opening Milestone 2: a new `agents` app with the agent record's
  identity (matricule, nom, postnom, prénom, sexe, date and place of birth, nationality). The
  matricule is typed by HR, stored in capitals, unique without regard to case and fixed once
  saved; an agent is never deleted, so a matricule is never reused. PostgreSQL triggers refuse a
  matricule change or a delete even in raw SQL.
- Gestion de carrière and its chef add and change agents in Django admin; every profile opening
  Agents reads them from the read-only `/api/agents/`. No screen yet (phases 2.8 to 2.10). Run
  `migrate`; `create_demo_agents` loads twelve fictional agents. The matricule format is still
  open question `Q5`.
- Contact details (roadmap 2.2): each agent can have one contact record with address, commune,
  town, phones, email and one emergency contact, corrected in place (the audit log keeps the old
  values). The database checks the phone format and that the emergency name and phone go
  together. Edited in a "Coordonnées" block on the agent's admin page by the same editors;
  returned in `/api/agents/<id>/`, `null` when missing. Run `migrate`; `create_demo_agents` now
  fills in contact details. Who else edits or reads them is open question `Q35`.
- Contract (roadmap 2.3): an agent's successive contracts (a CDD, its renewals, then a CDI),
  never overlapping. The end and probation dates are last days as printed on the contract; the
  contract type decides whether an end date is required and whether probation is allowed, and
  must be open on the start date. The hiring date is the start of the first contract. Edited in
  a "Contrats" table on the agent's admin page; returned with the hiring date in
  `/api/agents/<id>/`. Run `migrate`; `create_demo_agents` now loads the demo contract types and
  sixteen contracts. Probation length and renewal limits wait for `Q30`.
- Position history (roadmap 2.4): each agent's dated assignments (organisation unit and
  function) and classifications (échelon, its grade read through it), only the effective date
  stored, so rows never overlap. One row per agent and date; the unit, function or échelon must
  be open on that date and the date inside one of the agent's contracts. Never deleted.
- Gestion de carrière and its chef edit both in two inlines on the agent's admin page (save a
  contract before the rows that rest on it). `/api/agents/<id>/` returns both histories; the list
  and detail return the assignment and classification in force today. Run `migrate`;
  `create_demo_agents` now also loads the demo reference data and gives the agents careers.
- Bank account (roadmap 2.5) started: each agent's dated bank accounts (bank, number, effective
  date), audited under `paie`. PostgreSQL checks the number format and refuses one bank and number
  for two agents. The real per-bank format is new open question `Q36`.
<!-- commits: ccffe18 c234b08 31b2cf6 b57fa90 cf18f24 4b84057 7a61c30 2d6dc5f 328b67e 387cebe 3ae19b1 c956db9 381cf24 27a1d98 040c2b0 afba65b 548a102 1f87983 2116a08 bedd292 abc10ae a5c9d81 6fac6fc fb84c37 ee28680 1382425 79a9603 343c10c c8eda85 d4c23f5 203d1b3 1dea3a4 1e5740c -->

## 2026-11-20

- General parameters (roadmap 1.8): the child age limit, the maximum number of children covered,
  the retirement age and the career length, as dated values of a fixed list of keys, each with a
  unit and bounds checked by the database; later phases read them with `Parametre.valeur_au()`.
  Same editors as the other reference data in Django admin; a new read-only "Paramètres" tab,
  described in the user guide. Run `migrate`; `create_demo_parametres` loads 25, 65 and 30 and a
  fictional maximum of children. The real values are open question `Q34`.
- Reference data screens (roadmap 1.9): editors now add, correct, replace from a date and close
  rows in SyRH itself, on the Fonctions, Types de contrat, Sorties et suspensions, Banques and
  Paramètres tabs; other users see no edit action. The write API reuses the model rules (same
  French messages as Django admin) and the existing permissions; nothing is deleted. The other
  reference tables follow in a new phase 1.10. For walkthroughs that save rows,
  `.claude/launch.json` has scratch servers on ports 8001 and 5174.
- Tree reference data screens (roadmap 1.10), closing Milestone 1: sites, the organisation, the
  classification, document types and required documents are now edited in SyRH too, with "add
  under this row" actions in the trees and a new "Types de pièce" table. Replacing a direction,
  catégorie, grade or document type at a date carries everything open under it over to the new
  row in one step, after a preview of the rows that follow; closing a parent with open children
  stays refused. Django admin remains as a fallback.
- Test server on the local network: gunicorn behind nginx on port 8080, over plain HTTP
  (`DJANGO_SECURE_COOKIES` keeps cookies usable without HTTPS). `deploy/update.sh` pulls a
  branch, migrates, builds and restarts; Django's deploy check is reported but does not block.
  `docs/deployment.md` records the one-time setup.
- `docs/build_test_guide.py` builds a PDF for stakeholders: the test server's address, the demo
  accounts and a checklist of every feature so far. It contains the demo password, so the PDF is
  git-ignored.
<!-- commits: 11ea6fa c754996 fd0bef7 e440d45 c5d0c4d ce6e21c d5f68c9 9a86341 2bbab6b 43b8abd 71d0617 4852398 33c6f03 021cc46 f44e3f1 b5aa5f2 ba76474 6297472 8b3adb6 60a849e 67c4b73 beb125e 37ce718 5ca4d4f ce37bf9 c65d5ad b4faa51 5277edb -->

## 2026-11-19

- Fonctions (roadmap 1.3): job functions as dated reference data, each with a code, a name and
  a nature (Responsabilité or Exécution); a rename closes the old fonction and opens a successor.
  Edited in Django admin by the same profiles as the organisation and the classification; a new
  read-only "Fonctions" tab on Référentiels lists them at any date. Run `migrate`;
  `create_demo_fonctions` loads a demo list. The real list is open question `Q29`.
- A closing date before the opening date no longer crashes Django admin on units, catégories,
  grades and échelons: the form shows the message next to "Date de fermeture".
- Contract types (roadmap 1.4): CDI, CDD, stage, journalier as dated reference data, each with
  two rules for the contract phase, "Durée déterminée" (end date required) and "Période
  d'essai" (probation allowed). Same editors in Django admin; a new read-only "Types de contrat"
  tab. Run `migrate`; `create_demo_types_contrat` loads demo types. The real list is open
  question `Q30`.
- Document types (roadmap 1.5): the kinds of supporting document, and for each of fourteen event
  kinds (hiring, promotion, marriage, birth, ...) the documents it requires, mandatory or
  optional, dated like the other reference data. Same editors in Django admin; a new read-only
  "Pièces justificatives" tab lists each event with its documents. Run `migrate`;
  `create_demo_pieces` loads demo data. The real list is open question `Q31`.
- The user guide covers the Fonctions, Types de contrat and Pièces justificatives tabs; its
  screenshots were retaken.
- Exit and suspension reasons (roadmap 1.6): exit reasons (each with its required document and
  "Retraite" or "Décès" flags) and suspension positions (required document, "compte dans
  l'ancienneté", maximum length and renewals), dated like the other reference data. Same editors
  in Django admin; a new read-only "Sorties et suspensions" tab, described in the user guide. Run
  `migrate`; `create_demo_sorties` loads demo data. The real lists are open question `Q32`.
- Banks (roadmap 1.7): dated list of banks with a code, a name and an optional SWIFT/BIC checked
  for shape; edited in Django admin by Rémunération, its Chef de service and the administrator
  (not Gestion de carrière); a new read-only "Banques" tab, described in the user guide. Run
  `migrate`, then re-run `create_demo_users` so the Rémunération accounts get staff status;
  `create_demo_banques` loads fictional banks. The real list is open question `Q33`.
<!-- commits: f3da417 f0aacb2 785feed 870644e c2c5bfb 26d8ba0 573c301 e5031ce 3554bcb 8d0d343 cfe667d ad9b38e 5576e63 8fbb1d5 9d1b91f cd8291e ce97a1b 78890f5 08f3067 6648383 5066896 c20767f 0a25d29 acb197e b9e14c4 fe1373e be30eff ac34cf4 5d9d613 516590d 4dbe7c9 fb9a9e6 bc5ef56 cd721d9 4741666 5cfaf32 5d2af74 -->

## 2026-11-18

- Organisation (roadmap 1.1): sites and a dated tree of directions, départements, services and
  bureaux. A restructuring closes units and opens new ones, so the tree can be read at any date.
  Administrateur système and Gestion de carrière edit it in Django admin (their accounts need
  "Statut équipe"); everyone with Référentiels sees it on the new read-only Référentiels screen.
  Run `migrate` (installs the `btree_gist` extension); `create_demo_organisation` loads demo
  data in development. The real organigramme is open question `Q27`.
- Classification (roadmap 1.2): catégories, grades and échelons as dated, ranked reference data,
  with a reform done by closing a grade and opening its successor. The same profiles edit it in
  Django admin; a new read-only "Classification" tab shows the grid as a tree at any date. Run
  `migrate`; `create_demo_classification` loads a demo grid. The real grid is open question `Q28`.
  On phones, the Référentiels toolbar buttons now wrap instead of overflowing the card.
- User guide for end users in `docs/user-guide.md`, with screenshots of each screen, plus a
  self-contained `docs/user-guide.html` to email or print. Retake the screenshots with
  `docs/capture_screenshots.py` and rebuild the HTML with `docs/build_user_guide.py`.
<!-- commits: bcbedcb 1bba339 04cd9da e52a536 dd57ad6 02fe759 29f0647 92abaf4 85f9906 5fd4253 6e72f82 91eb029 -->

## 2026-11-17

- Frontend reorganised by feature: each business area (`auth`, `dashboard`, `systeme`, ...) has
  its own folder with its screens, state, API calls and routes; common code lives in `shared/`.
- This changelog, kept up to date with the `/changelog` skill before each merge.
- Roles: thirteen profile groups, one access permission per module, a side menu that shows only
  the modules a user may open, and an "Accès refusé" page for the others (roadmap 0.4).
  Salaries are visible to Rémunération and Direction RH only; care details to Social and
  Direction RH only.
- `create_demo_users` creates one demo account per profile for development. Superusers are for
  installation only: create named accounts in the right groups instead.
- Open questions on approval circuits (`Q20` to `Q26` in `docs/questions-ouvertes.md`), with a
  proposed circuit for 13 HR processes; to settle with the stakeholders before roadmap 2.11.
- Base models: every business model will inherit `BaseModel`, which records when each row was
  created and last changed, and by whom (roadmap 0.5). New endpoints use `AuthorMixin` and
  `BaseModelSerializer`, new admin classes `BaseModelAdmin`.
- Audit log: every write to a business table, and every change to users, groups and
  permissions, records its author, time and old and new values; the database refuses to change
  an entry (roadmap 0.6). New "Journal d'audit" screen for Auditeur, Direction RH and
  Administrateur système, each seeing only the modules they may open. Run `migrate`. New
  business models must declare `module`; `QuerySet.update()` and `delete()` now raise on them
  (use `update_audited()`).
<!-- commits: 962c423 2ab2964 a2634c4 12c13de 1968090 3f13781 4f4fa9d e7af37a 88de707 -->

## 2026-11-16

- Project scaffold: Django and Django REST Framework backend on PostgreSQL, Vue 3 single-page
  frontend, health check endpoint (roadmap 0.1).
- Project constitution in `specs/`: mission, tech stack and roadmap.
- Design system with light and dark themes on PrimeVue 4, application shell with side menu and
  top bar, demo dashboard and design guide (roadmap 0.3).
- Login: session authentication with CSRF, login page, protected routes with redirect back after
  sign-in, user menu and password change (roadmap 0.2). Create the first account with
  `createsuperuser`.
<!-- commits: a968d7c b75c0bb 1bfc962 98bf4e1 a80c8b4 -->
