# Tech stack

What SyRH is built with, and why. Change this file in the same commit as any change of stack.

SyRH is developed in-house by the ARPTC and hosted on ARPTC servers (`NF-04`). It is a web
application reached from a browser on every ARPTC site, with no installation on the workstation
(`NF-10`, `NF-11`).

It is a **single-page application** built with Vue.js, so that it feels native to the user:
the page loads once, navigation between screens is instant, and only data travels to and from
the server.

## Overview

| Layer | Choice | Status |
| --- | --- | --- |
| Database | PostgreSQL 17 | In place |
| Backend language | Python 3.12+ | In place |
| Backend framework | Django 6.1 | In place |
| API | Django REST Framework 3.18 | In place |
| Database driver | psycopg 3 | In place |
| Configuration | django-environ, `.env` file | In place |
| Python tooling | uv (dependencies), Ruff (lint and format) | In place |
| Frontend architecture | Single-page application (SPA) | In place |
| Frontend framework | Vue 3 with `<script setup>` and TypeScript | In place |
| Build tool | Vite 8 | In place |
| Routing and state | Vue Router 5, Pinia 4 | In place |
| UI components | PrimeVue 4 (MIT), PrimeIcons, French locale via primelocale | In place |
| Design system | Custom tokens and PrimeVue preset, light and dark themes; see [`design.md`](design.md) | In place |
| Font | Plus Jakarta Sans, self-hosted | In place |
| Charts | Apache ECharts with `vue-echarts` | To add in the dashboard phase |
| Frontend tooling | ESLint, Oxlint, Prettier, vue-tsc | In place |
| Tests | Django test runner (backend), Vitest + Vue Test Utils (frontend) | In place |
| Authentication | Django session cookie + CSRF | In place |
| Audit log | Custom, in `apps.audit`; append-only table guarded by a PostgreSQL trigger | In place |
| Document encryption | `cryptography` (Fernet), in a custom Django storage | In place |
| Background tasks | Django's Tasks framework, queued in PostgreSQL by `django-tasks-db` and run by its `db_worker` (systemd unit `syrh-worker`); a systemd timer queues the daily alert run (roadmap 4.1) | In place |
| Email | Django 6.1 `MAILERS` with one backend of SyRH's own, `apps.core.messagerie.Backend`: the account saved in « Messagerie » (password encrypted with `SYRH_DOCUMENT_KEYS`), else `EMAIL_URL` and `DEFAULT_FROM_EMAIL`, else the console (roadmap 4.4, 6.20) | In place; ARPTC's SMTP server not configured yet (`Q66`). The payslips go through the worker, one connection per sending |
| Excel files | `openpyxl`, reading and writing `.xlsx` (data import, roadmap 2.15; retirement forecast export, 3.7) | In place |
| PDF files | `reportlab` (BSD), pure Python, with its own copies of the SyRH font (payslip, roadmap 6.11); `pypdf` reads them back in the tests | In place |
| Version control | Git | In place |

## Repository layout

```
backend/            Django project
  config/           settings, root URLs, WSGI/ASGI
  apps/             one Django app per business domain
    accounts/       custom User model
    core/           shared base models, health check
    audit/          audit log: entries, capture service, read-only API
    referentiels/   reference data: sites, units, classification, fonctions, contract and
                    document types, exit reasons, suspension types, banks and general
                    parameters; every table is written through the API (edition.py), parents carrying
                    their children over when replaced at a date
    agents/         the agent record: identity with a matricule unique and never reused
                    (database triggers refuse changing it and deleting an agent), contact
                    details (one row per agent, corrected in place; read and corrected by the
                    Direction RH only, on their own admin page, absent from the agent detail
                    for everyone else), successive contracts
                    (never overlapping; they give the hiring date), assignments (unit and
                    function) and classifications (échelon), dated by their start only;
                    bank accounts (also start-dated, audited under `paie` and read only by
                    the pay profiles, through their own endpoint); scanned documents
                    (encrypted files, confidential types read by their groups only, retired
                    but never deleted), uploaded through their own endpoints; links
                    between documents and events (`PieceJointe`, generic key, removed but
                    never deleted) and the events protocol (`evenements.py`: contracts,
                    assignments, classifications with their computed kind) with each
                    event's required pieces (`pieces.py`); the agent search
                    (`recherche.py`: text, unit with its sub-units, grade, function and a
                    status computed from the contracts, at a date, paginated); hiring
                    (`engagement.py`: POST /api/agents/ creates identity, contact details,
                    first contract, assignment and classification all or nothing, plus the
                    matricule suggestion and duplicate check); age and seniority
                    (`durees.py`: computed from the birth and hiring dates, never stored,
                    returned by the agent detail; seniority net of the suspensions whose
                    type does not count, with its reference date and next annuité, and
                    `carriere_au()`, the same measure for the 30-year career, roadmap 3.5); interims (`Interim`, posts held for a
                    period, roadmap 3.3); suspensions and reprises (`Suspension`,
                    `Reprise`, roadmap 3.4); the exit (`Sortie`, roadmap 3.6); agents
                    themselves read-only
    alertes/        the alert engine (roadmap 4.1): the registry of deadline calculators
                    (`registre.py`), stored alerts and the run journal (`Alerte`,
                    `ExecutionAlertes`, written by the engine only, never deleted), the engine
                    (`moteur.py`), its task (`tasks.py`) and commands (`planifier_alertes`
                    queues it, `calculer_alertes` runs it now), and the alerts API;
                    notifications (4.4): `Vue` (seen per user), the daily digest
                    (`resume.py`, `EnvoiResume`, command `envoyer_resume`)
frontend/           Vue application, organised by feature (see "Frontend folder layout")
docs/               stakeholder input (French)
specs/              this constitution
```

## Backend

- **Django + DRF.** Django gives us the ORM, migrations, admin, auth and permissions that an HR
  back office needs. DRF exposes the JSON API consumed by the Vue app.
- **One app per domain**, under `backend/apps/`: `accounts`, `core`, `audit`, `referentiels`,
  `agents`, `validations`, `alertes`, `paie`, `social`, then `carriere`, `personnel`, `formation` as the roadmap
  reaches them.
  An app owns its tables; other apps reference them by foreign key and never duplicate them.
- **Pay** (`apps/paie`, roadmap 6.1): `RubriquePaie`, a dated list like the reference data,
  audited under `paie`. Its `mode_calcul` is a fixed list, not a formula; the engine finds an
  item it computes by its `role` (one open item per role, an exclusion constraint), never by its
  code. The API reuses the reference lists' edition (`EditionMixin`; `ModelPermission` reads the
  view's `MODULE`), and the frontend their edit dialog (`Edition.app`, `Champ.si`).
  Pay scales (roadmap 6.2): `Bareme`, a version of an item's values from `date_effet` until the
  next one, with `MontantGrade` and `TrancheIPR` lines; `RubriquePaie.genre_bareme` says which
  kind an item takes. `apps/paie/baremes.py` saves a version with its lines at once
  (`enregistrer()`) and is what the pay engine reads (`valeur_au(rubrique, jour, grade)`).
  Pay periods (roadmap 6.3): `PeriodePaie`, one per month, stores only the start of the work; it
  is closed when the operation of its current `CloturePaie` is validated, and then refuses any
  save. Whatever writes to a month calls `apps/paie/periodes.py` `verifier_modifiable(periode)`
  first, in the same transaction: it takes the period's lock and refuses a month not started,
  submitted or closed.
  Base salary (roadmap 6.4): `apps/paie/prestation.py` `calculer(mois, agents=None)` gives each
  agent's periods, days due, base salary, transport and absence deduction, or the reasons why it
  cannot; it stores nothing. Amounts are `Decimal`, multiplied before they are divided and rounded
  to the cent once per period (`arrondi()`). `apps/agents/service.py` `JoursDeService` says who is
  in service each day in a fixed number of queries; the attendance report reads it too.
  Seniority bonus (roadmap 6.5): the same function adds it from `anciennete_au()` on the first of
  the month, and gives the gross total so far; load the agents with `durees.avec_anciennete()`.
  Housing and transport (roadmap 6.6): `SANS_TRANSPORT` in `prestation.py` lists the effects on pay
  that withhold the transport; the answer to `Q8` changes it there.
  Family allowances and school bonus (roadmap 6.7): the same function counts the dependants once, on
  the first of the month; load the agents with `durees.avec_famille()`. `VersementScolarite` marks the
  month that carries the year's school bonus, set and taken off by `periodes.verser_scolarite()` and
  `retirer_scolarite()`.
  Deductions and net pay (roadmap 6.8): `cotisations.py` reads once the items, rates and brackets of
  the first of the month; the IPR and the CNSS are found by their role, the rest by their mode
  « Taux × base ». `agents.AffiliationCNSS` holds the agent's number; none on the 1st is a pending
  affiliation, whose CNSS is zero.
  Variable items (roadmap 6.9): `variables.py` `Variables(mois, agents)` gives the month's absences and
  overtime, from its validated statement (`agents.releves.valides()`) or, until then, from today's
  validated records; pay reads them nowhere else. `heures.py` prices the overtime, `carriere.py` the
  interims and the deductions decided by a sanction; the pay API never gives the sanction itself.
  `periodes.verifier_cloture()` refuses the closing of a month whose statement is not validated.
  Typed items (roadmap 6.21): an item without a role is found by its mode and its nature.
  `SaisiePaie` holds what is typed for an agent and a month, written only through `saisies.py`;
  `elements.py` gives the lines per grade and the entries, `cotisations.py` every rate. A new kind of gain
  goes before the gains that are a rate of the gross total.
  Payroll run (roadmap 6.10): `bulletins.py` saves the month in bulk when its closing is submitted: a
  `BulletinPaie` per agent (who they were, the totals, the detail of « Calcul » as JSON, for the display
  only) and its `LigneBulletin` rows. Both refuse any save. The later phases (payslip, control report, bank
  file, declarations) read these rows, never the JSON nor `calculer()`, and only those of a closing whose
  `fait_foi` is true: submitted or validated. `reponses.py` builds the answers of « Calcul », live or to
  save. `rattrapage.py` finds the pending CNSS of closed months; `LigneBulletin.mois` is the month a line
  catches up. `baremes.correction_refusee()` locks a scale version that a saved month used. A large field
  that the audit log must not copy goes in the model's `HORS_AUDIT`.
  Payslip (roadmap 6.11): `impression.py` turns the saved rows of a closing into plain values and
  `bulletin_pdf.py` draws them with ReportLab; the second reads no database, so the specimen of the
  header shares it, and the emails of 6.20 will. A PDF is made at each request, never stored. The font,
  the colours, the logo and `reponse_pdf()`, shared by every PDF, are in `apps/core/pdf.py`. `en_tetes.py` writes the dated versions of the header
  (`EnTeteBulletin`) and locks those a closed month prints. `CloturePaie.jours_mois` keeps the days of a
  month of pay, for the daily rates. In the frontend, `fetchFichier()` and `telecharger()` of `http.ts`
  ask for a file made on demand and hand it to the browser.
  Control report (roadmap 6.12): `controle.lire()` gives the report of a month: the one saved in
  `CloturePaie.controle`, else computed. `bulletins.construire()` builds the payslips of the month in
  progress without saving them, so `ecarts.py` compares the same rows on both sides. It reads the causes
  from the month's detail, `evenements.py` from the files, `tarifs.py` from the scales. A late change is
  explained only by a row validated through the circuit. **A phase that adds something to the pay adds its
  cause to `CauseEcart` and to `ecarts.py`**; forgotten, it shows as « Sans cause trouvée » and stops the
  closing. `justifications.py` writes why an anomaly is accepted; `periodes.controler()` refuses the
  closing without it.
  Parallel run (roadmap 6.18): `double_paie.plage()` gives the months the official payroll pays, from
  `DoublePaie.premier_mois` to the approved `BasculePaie`. **Anything that pays or tells an agent they are paid asks
  `double_paie.refus_de_payer()` first**, as the transfers and the emails do; what a closed month of the run would
  catch up later is named by `rappels.double_paie()`, never paid. `double_fichier.py` writes and reads the Excel
  template, `double_comparaison.py` compares, `double_bascule.py` holds the switch.
  Bank transfer (roadmap 6.13): an account is written by `apps/agents/comptes.py` only, which submits it;
  `Agent.compte_bancaire_au()` reads the validated ones, and a validated row refuses any change.
  `virements.lire(cloture)` says who is paid, who can be and who is left out, from the saved payslips;
  `creer()` freezes an `OrdreVirement` with its `LigneVirement` rows, under the lock of the month. **What an
  agent was paid is their active lines** (`retour_le` empty): a later phase that corrects a closed month
  starts from there.
  Retroactive adjustments (roadmap 6.14): `calcul_mois.PaieDuMois` is the month and what it settles of the
  closed ones. `rappels.py` computes a closed month again (`calculer(..., affilies=...)`, with the statements
  validated since) and compares it with what was paid: its payslip and the `RappelPaie` rows since, whose
  `detail` says how the month was last computed. An adjustment is the `LigneBulletin` rows with a `rappel`,
  the only ones that may be negative with the « Trop-perçu » postponed. `touches.py` limits the work to the
  agents whose files changed: **a phase that computes the pay from a new table adds it there**, and the test
  `test_nobody_is_missed` covers it. **A phase that changes how a month is computed must keep the former rule
  for the closed months**, or everyone gets an adjustment.
  Loans and advances (roadmap 6.15): a `Pret` and its `ChangementPret` (suspension, repayment, end) each have
  their `Operation` and never change once validated. **What is left is never stored**: `prets.comptes()` takes it
  from the `LigneBulletin` rows with a `pret`, of the closings submitted or validated, less the repayments.
  `Prets.retenir()` withholds last, after the adjustments, within the net pay. `prets.verrouiller()` keeps an
  entry, a change and a closing apart. A closed month computed again ignores the loans.
  Final settlement (roadmap 6.16): a `DecompteFinal` and its `LigneDecompte`, through the circuit. `reglement.py`
  gives those a month pays: only the first month not closed, the exit being of that month or before. An agent with no
  day in service is then on the month with zero lines (`prestation.sans_service()`). `BulletinPaie.decompte` says
  what was paid, never the décompte itself, and `LigneBulletin.decompte` marks its lines, which a closed month
  computed again ignores.
  Registers and returns (roadmap 6.17): `etats.py` reads the saved payslips of a month once (`Paye`) and describes a
  document as tables of typed columns and rows; `declarations.py` does it for the four bodies, from
  `RubriquePaie.organisme`; `documents.py` lists the seven. The API, the PDF and the Excel file (`etats_fichiers.py`)
  render the same description, so they cannot differ. Nothing is computed again.
  Bank loans (roadmap 6.19): a third `NaturePret`, `pret_bancaire`, with its bank, cause, reference and letter on
  `Pret` (a check constraint keeps them to that kind). It reuses everything of 6.15: the circuit, the changes, what
  is left and `Prets.retenir()`, whose order by nature puts it last. The letter is stored encrypted like the agents'
  documents and served by `CourrierView`. `etats.retenues_bancaires()` gives a bank's statement from the saved
  payslips; `documents.dresser()` takes the bank for the documents with `par_banque`.
- **Social** (`apps/social`, roadmap 7.1): `Prestataire`, one row per provider for good, corrected in place, so that
  price lists, vouchers and invoices can point to it; `Convention`, its dated agreements, the end being the last day
  covered. `Prestataire.convention_au(jour)` says whether a provider is under agreement on a day: **the vouchers ask
  it, nothing else decides**. The screens are in `features/social`, one tab per list.
- **Price lists** (`apps/social/tarifs.py`, roadmap 7.2): `GrilleTarifaire`, a version of a provider's whole list from a
  date, and `Tarif`, its acts. **`prix_au(prestataire, code, jour)` and `grille_au()` are the only two that give a
  price**; the invoice control reads them. An import writes one audit entry, its version's, through `bulk_create`.
- **Care vouchers** (`apps/social/bons.py`, roadmap 7.3): `BonDeSoins`, numbered `BS/26/00001` by year under an advisory
  lock, keeps the names it was issued with. `refus()` says why a person or a provider is refused on a day, with the
  rules of the agent's record and of the agreement, and none of its own; the form, the issue and the validation ask it.
  `emettre()`, `saisir_urgence()` and `corriger_urgence()` are the only writers. An emergency is entered after the care
  and goes through the validation circuit (`TypeOperation.BON_URGENCE`), whose operation belongs to the Social module:
  who does not open it finds no trace, except the superior who must decide.
  **`BonDeSoins.objects.emis()` is the only reading of the vouchers that count**: printing, expiry and the invoice
  control start from it.
- **Voucher printing** (roadmap 7.4): `bons.imprimer()` writes an `ImpressionBon`, then gives the page that
  `bon_pdf.py` draws from plain values; from the second print it is a duplicate. `BonDeSoins.code` proves that a paper is
  genuine: drawn at random, on the paper only, **in no answer of the API and in no audit entry** (`HORS_AUDIT`).
  `verifier_code()` finds the voucher of a code. The tests draw the page with `pypdfium2` and read its QR code with
  `zxing-cpp`, both development dependencies.
- **Voucher lifecycle** (roadmap 7.5): **`BonDeSoins.objects.avec_statut(jour)` is the only reading of where a voucher
  stands**, computed from its dates and from `UtilisationBon` and `AnnulationBon`, never stored. `utiliser()`,
  `retirer_utilisation()` and `annuler()` are the only writers. `a_revoir()` asks `refus()` again for the open
  vouchers: a right that ended since cancels nothing by itself. The alert `BON_EXPIRE` carries the number only.
- **Provider invoices** (roadmap 7.6): **`apps/social/factures.py` is the only writer**, under a lock on the invoice.
  Lines keep what the provider wrote, errors included, and are withdrawn (`retiree`), never deleted. An import writes one
  audit entry, the invoice's: it bypasses `BaseQuerySet.update()` on purpose, in `importer()` only.
- **Invoice control** (roadmap 7.7): **`controle.controler(facture)` is the only reading of what an invoice gets wrong**,
  computed at each call in a fixed number of queries, never stored. `LecteurDePrix` reads the prices of a whole invoice
  as `prix_au()` does for one act. A voucher is « Facturé » as long as a line in use of its provider carries its number.
- **Circuit of an invoice** (roadmap 7.8): `factures.soumettre()` keeps on each line the amount admitted (`retenu`) and
  the reasons (`constats`), and `controler()` reads those while the invoice is submitted or validated. **Only a validated
  invoice's `retenu` is an expense**; `LigneQuerySet.facturees()` says which lines take their voucher.
- **Medical expense** (roadmap 7.9): `consommation.consommation(demande)` is its only reading, from the validated invoices,
  by the month of the invoice. USD and CDF stay apart.
- **Exclusions and agent share** (roadmap 7.10): `bons.refus_beneficiaire()` asks `exclusions.refus()`, so load agents with
  `bons.charger()`. `quotes_parts.dues()` is the share not yet taken; `apps/paie` shows it without the care behind it.
- **Formation** (`apps/formation`, roadmap 8.1): the catalogue (`Formation`, `Organisme`), one row for good, taken out with
  `actif`. Later lists offer only the active rows, plus the one already chosen.
- **Training sessions** (roadmap 8.2): `formation/sessions.py` is the only writer of `Session` and `Inscription`. An enrolment
  has one operation (`inscription_formation`), so its status is the operation's. `ACTIVES` and `VALIDEES` say which take a
  place and which count; use them rather than a new filter. `Session.cout_usd` is the cost for the budget.
- **Training results** (roadmap 8.3): `formation/resultats.py` is the only writer of the attendance, result and certificate of
  an `Inscription`. Read the hours followed from `Inscription.heures`, never from the field. A certificate is an agent's
  `Document`, of a type required for the event « Formation »; `documents.deposer_une_fois` stores a file once.
- **Training and absences** (roadmap 8.4): `agents/formations.py` gives the days of training to absences, pay and attendance.
  The app Formation registers its source there at start, so that `agents` never imports it. Count unpaid days with
  `jours_paie.periodes_paie`, which leaves out the training, not with `absences_paie`.
- **Training plan** (roadmap 8.5): `formation/plans.py` writes the versions of a year's plan; `plans.en_vigueur(annee)` is the
  one to read. `approbation_inscription` sends an enrolment outside it to the Direction RH.
- **Training statistics** (roadmap 8.6): `formation/statistiques.py` stores nothing. `Situations` gives an agent's service and
  category on a day; `core/classeurs.ecrire_ligne` writes a row of an Excel file, each value in the format of its type.
- **Issued documents** (`apps/editions`, roadmap 9.1): `champs.CHAMPS` is the closed list of the fields a template may hold; a
  new one shows a piece of the record to every editor of templates, so no pay, sanction, care or contact detail.
  `services.py` is the only writer of `DocumentEdite`, whose text is kept.
- **List builder** (`apps/listes`, roadmap 9.2): `sources.py` declares the columns, `moteur.py` checks a definition against its
  reader's rights, reads it and writes the files. A new column is one line; it is open to all who open Agents unless it names a
  permission. `Fiche` reads an agent on a day, without a query per agent.
- **Dashboard** (`apps/pilotage`, roadmap 9.3): stores nothing, one endpoint and one right per block; each figure comes from the
  module that owns it. `shared/ui/BarresListe` and `ColonnesMois` draw them, in one hue.
- **Sign-in security** (`accounts/securite.py`, `accounts/middleware.py`, roadmap 9.4): TOTP with the standard library, the secret
  encrypted with the document keys; the lock counts an attempt before checking it; Django admin has no sign-in of its own.
  `SYRH_DOUBLE_AUTHENTIFICATION` (off with `DEBUG`) and `SYRH_INACTIVITE` set it.
- **Backups** (`core/sauvegarde.py`, roadmap 9.5): `pg_dump`, GnuPG and rsync, run by systemd timers; their state is a file beside
  the backups, not in the database they save. `docs/restauration.md` is the way back.
- **Production** (roadmap 9.6, prepared): nginx with HTTPS and a content policy (`deploy/nginx-syrh-production.conf`), so no inline
  script in the page; `SYRH_ENVIRONNEMENT` labels test and training; `manage.py verifier_production` says what is missing;
  the steps are in `docs/production.md`.
- **Manuals**: one per profile, in French, in `docs/manuels` (Markdown, and the PDF to hand out, by `docs/build_manuels.py`). A label in
  bold is the text of the screen: change both together. `docs/user-guide.md` is the full reference, in English.
- **Forms and lists of the frontend**: `shared/forms` holds `useEnvoi` and the scoped `form.css` and `listes.css`.
- **Reading an Excel file filled by a user**: `apps/core/classeurs.py` holds the limits, the header, the cells and the
  errors by row and column. The price lists and the parallel run use it; a new import should too.
- **Custom user model** `accounts.User`, referenced through `settings.AUTH_USER_MODEL` or
  `get_user_model()`. `User.agent` links an account to the agent it stands for; the validation
  circuit reads the user's post through it.
- **Validation workflow** (`apps/validations`, roadmap 2.11): an `Operation` (kind, agent,
  status, author) moves from `brouillon` to `soumise`, `a_approuver` when its kind needs the
  Direction RH's approval (`RegleApprobation`), then `validee`, or `rejetee` with a reason; every
  step is an immutable `Decision`. `circuit.validateurs(user, jour)` finds the author's superiors:
  going up from the author's unit, the nearest holders of a higher `Fonction.niveau_hierarchique`
  (directeur 4, chef de service 3, chef de bureau 2, attaché de bureau 1), computed when read.
  `services.soumettre / valider / rejeter` lock the operation and refuse in French; the app that
  owns an operation's rows registers its checks in `services.verifications` (the agents app checks
  the pieces).
- **In force means validated.** `Contrat`, `Affectation` and `Classement` carry an optional
  `operation`; a row counts only when it has none (entered before the workflow) or its operation
  is validated (`agents.models.VALIDEE`, `validee(row)`, `Agent.validees()`). Every "in force"
  reader uses it: `contrat_au`, `affectation_au`, `classement_au`, `statut_au`, `with_statut`,
  `date_engagement`, seniority, the list filters. Pending rows still take part in the overlap
  rules, and are frozen while their operation is submitted. A new kind of operation adds its
  rows' `operation` field, its filter and its checks.
- **Dependants are event records under the workflow** (roadmap 2.12): `agents.Conjoint` is an
  event model (`MODELES_EVENEMENT`, a Mariage dated on the marriage) with its own `operation`;
  children (2.13) follow the same pattern as `agents.Enfant` (a Naissance dated on the birth), and
  `agents.FinDependance` (2.14) ends either one (death, divorce, a child's marriage). All three
  are written through one `DependantViewSet` (`apps/agents/dependant_views.py`).
- **Dependants in force** (roadmap 2.14): `Agent.conjoint_a_charge(jour)` and
  `Agent.enfants_a_charge(jour)` are the one reading later milestones use: validated, without a
  validated end on or before the day, and for a child under `age_limite_enfant` on that day (the
  25-year end needs no entry). `apps/agents/dependants.py` lists the children reaching the limit
  soon.
- **Data import** (roadmap 2.15): `apps/agents/importation/` holds the template's columns
  (`colonnes.py`), its generation (`modele.py`), the reading of a filled one (`lecture.py`) and
  `importer()` (`import_.py`), which runs every row through its model's `full_clean()` and
  `save()` in one transaction, rolled back for a dry run or on any error. Imported rows have no
  operation: they count as validated. `agents.ImportDossiers` journals each import.
- **Promotions and advancements** (roadmap 3.1): a grade or échelon change is an
  `agents.Classement` row, with its decision (`reference_decision`, `date_decision`, both or
  neither, a check constraint). Its kind stays computed from the previous row: a promotion when
  the grade code differs (a grade replaced at a date keeps its code, so its new grid is an
  advancement), an advancement otherwise. A row entered through the workflow (`circuit`, set by
  the API and the admin) must rank higher than the previous one (`rang_echelon`: catégorie rank,
  grade rank, échelon number), come after the agent's latest row, wait while another change is
  in progress, and carry its decision when it is a promotion; scripts, imports and the hiring are
  not checked. Its operation's type follows its kind (`ajuster_type`). Entered through
  `/api/agents/<id>/classements/` (`classement_views.py`), which lists the history with each
  row's previous classification.
- **Transfers and function changes** (roadmap 3.2): the same pattern on `agents.Affectation`,
  one Mutation type whether the unit, the function or both change; the decision is always
  required. The rules shared by both histories live in `ChangementCarriere` (`apps/agents/
  models.py`): `autres()`, `precedent()`, the decision check, after the latest row, one change in
  progress; attaching a saved row to its operation (`save(update_fields=["operation"])`) skips
  them. A post of chef de bureau or higher has one holder per unit (`Affectation.titulaire()`),
  checked on every workflow entry, hiring included. Entered through
  `/api/agents/<id>/affectations/`; both career endpoints live in `carriere_views.py`.
- **Interim assignments** (roadmap 3.3): `agents.Interim` holds a post of responsibility (chef de
  bureau or higher) for a dated period on a decision, while the agent keeps their own
  assignment. `date_fin` is the last day, included (`daterange(..., '[]')`, as for contracts);
  two exclusion constraints keep one interim per post and per agent at a time, rejected rows
  included. The replaced holder is computed from the post's holder on the first day
  (`titulaire_du_poste()`, shared with the 3.2 holder rule) and stored while the interim can
  change. The decision check shared with promotions and transfers is `AvecDecision`. An interim
  opens an Intérim operation (`TypeOperation.INTERIM`, approval off); `Interim.objects
  .en_vigueur(jour)` is the one "in force" reader (validated, first to last day). Entered
  through `/api/agents/<id>/interims/` (list as holder and as replaced holder, create, correct,
  and `titulaire/` to preview the replaced holder); the agent detail returns `interim_actuel`.
- **Suspensions** (roadmap 3.4): `referentiels.TypeSuspension.evenement` says whether a type
  is a mise en disponibilité or a détachement (fixed once used). `agents.Suspension` is a dated
  period (last day included, one agent's periods never overlap) within its type's maximum
  length; a renewal names the period it renews (`renouvelle`, one-to-one) up to the type's
  limit. `agents.Reprise` ends the latest period of a chain; a new chain waits for it. Each opens
  an operation of its kind (Mise en disponibilité, Détachement, Reprise de service; approval
  off). The one reading is `Agent.suspension_au(jour)` (cached per instance) and, in SQL,
  `AgentQuerySet.with_suspension()` / `suspendus()`: the latest validated period started on or
  before the day, unless a validated reprise of it falls on or before it. It gives the
  Détaché / En disponibilité statuses (ahead of En activité), `Agent.beneficie_au(jour)` for
  pay and social care, and removes a suspended agent from the circuit and from
  `titulaire_du_poste()`. Entered through `/api/agents/<id>/suspensions/` (chains with their
  periods, reprise and state) and `/api/agents/<id>/reprises/`.
- **Exit** (roadmap 3.6): `agents.Sortie`, one per agent, records the reason
  (`referentiels.MotifSortie`, its document the required piece; only a reason whose `agents`
  flag is on, roadmap 3.9, the `stagiaires` and `consultants` flags waiting for the registers
  that read them), the last day in service
  (included) and the decision; it opens a Sortie operation the superior validates and the
  directeur approves (rule on). From the day after a validated exit the agent is « Sorti »
  (`Agent.sortie_au`, `AgentQuerySet.sortis()`); `hors_service()` (suspended or exited) keeps
  them out of the circuit and of `titulaire_du_poste()`; `beneficie_au()` is False and seniority
  stops. `check_apres_sortie()` refuses every event dated after a pending or validated exit. The
  session authentication and the login refuse an exited agent's account
  (`apps/accounts/authentication.py`). Entered through `/api/agents/<id>/sortie/`, which lists
  the ayants droit for a death.
- **Retirement forecast** (roadmap 3.7): `durees.retraite_prevue(agent, jour, seuils)` gives the
  last day in service (the day before the 65th birthday or the 30-year career anniversary, from
  `carriere_au`'s reference date, the earlier one, the age on a tie), its reason and the 3/6/12
  month or overdue mark; `Seuils.au(jour)` reads `AGE_RETRAITE` and `DUREE_CARRIERE` once. Age
  only while the career is stopped or without a contract in force. `agents/retraites.py` builds
  the forecast by year from `agents_en_service()` (exited agents left out, everything
  prefetched, the exit selected so `Agent.sortie_au` needs no query) and its `.xlsx`; served at
  `/api/agents/retraites/` and `retraites/export/` to every agent reader; the agent detail
  returns `retraite_prevue`.
- **Sanctions and distinctions** (roadmap 3.8): `referentiels.TypeSanction` (`retenue`, `datee`)
  and `TypeDistinction` (`montant`), dated with their required document; `RegleFixeMixin` freezes
  those flags once a type is used. `agents.Sanction` and `agents.Distinction` share the abstract
  `DecisionAgent` (type open on the date of effect, under contract, `check_apres_sortie`, decision
  on or before the date of effect, the type's fields required and others refused). Each opens an
  operation of its kind (Sanction approval on, Distinction off). `Sanction.retenue_au(jour)` and
  `fin_retenue()` give the deduction of validated rows for pay (Milestone 6). Reading sanctions
  needs `agents.view_sanction`, given to the Carrière profiles, the Direction RH and, through
  `roles.READ_PERMISSIONS` (no staff flag), the Auditeur; `pieces.voit_evenement()` drops them
  from the timeline and refuses their pieces for other readers. Entered through
  `/api/agents/<id>/sanctions/` and `/distinctions/`.
- **The circuit reads interims**: in `circuit._titulaires()`, a validated interim in force holds
  its function's level in its unit for the day and the assignment holder at that level steps
  aside, for validations and approvals alike; the author's own level stays their assignment's.
- **Alert engine** (roadmap 4.1): `referentiels.TypeAlerte` holds each kind of alert's lead
  times (days, largest first), active flag and recipient groups; its rows come with the
  migration of the phase that registers their calculator (`alertes.registre.enregistrer(code,
  libelle=, groupes=, objets=)`: a function `Contexte -> Echeance(agent_id, objet, date)`, a label
  function given the row and the due date, the default recipient groups, linked after `migrate`
  by `alertes.defauts`, and the queryset that loads the rows for the page's `GenericPrefetch`),
  and are only corrected through `/api/referentiels/types-alerte/`, never created. `alertes.moteur.calculer(jour)`
  runs in one transaction under a PostgreSQL advisory lock (a concurrent run records itself
  `ignoree`): it opens one `Alerte` per deadline and lead time reached (unique among non-resolved
  rows), marks past due those whose day has passed and resolves those whose deadline vanished,
  moved or whose type is inactive; a second run the same day changes nothing, and the query count
  depends on the number of types only. The journal row (`ExecutionAlertes`) is written outside the
  transaction, so a failed run keeps its error. Alerts are derived data, not audited row by row.
  The kinds live in `apps/agents/alertes.py`: `ENFANT_LIMITE_AGE` (4.1, built on
  `dependants.enfants_atteignant`, which includes the birthday itself), and the career kinds of
  4.2, `FIN_PERIODE_ESSAI`, `FIN_CONTRAT`, `RETRAITE` (from `durees.retraite_prevue`),
  `FIN_SUSPENSION` and `FIN_INTERIM`, which read validated rows only and leave out an agent whose
  exit is validated on or before the deadline. The worker runs the
  `calculer_alertes` task queued every day at 06:00 by `syrh-alertes.timer`; tests run tasks at
  once (`ImmediateBackend`). `/api/alertes/` serves a user the alerts of the types their groups
  receive (`acces.types_recus`); `/api/auth/me/` says `recoit_alertes`, which the frontend reads as
  the pseudo-permission `alertes.recevoir`; the last run is read by recipients and Référentiels
  readers, its error by administrators only.
- **Notifications** (roadmap 4.4): a user's notifications are the alerts of the types they
  receive, with `alertes.Vue(alerte, utilisateur)` recording what each one has seen (never
  deleted, not audited); `/api/alertes/` says `nouvelle`, `compte/` gives the unseen open count,
  `recentes/` the bell's ten, `{id}/vue/` and `tout-vu/` mark. The frontend's `useAlertesStore`
  shares the count between the bell, the page and the dashboard card, refreshed on navigation
  and every five minutes (no websocket). After a successful run the `calculer_alertes` task calls
  `alertes.resume.envoyer`, outside the run's transaction: one email per active user with an
  address and `User.resume_quotidien` on, the alerts that run opened for their types, French
  text and HTML templates, built in a fixed number of queries; each send is recorded
  (`EnvoiResume`, unique per run and user) so a retry never sends twice, and failures are kept on
  the run (`erreurs_envoi`). `SYRH_URL` builds the link.
- **Django admin** is a tool for administrators and for early data entry of reference tables. It
  is not the HR user interface. Admin classes of business models use
  `apps.core.admin.BaseModelAdmin`, which records the admin user as author and shows the dates
  and authors read-only.

## Database

PostgreSQL is the only supported database, in development, test and production. We use its
features freely rather than writing for the lowest common denominator.

- **Every business model inherits `apps.core.models.BaseModel`**, which adds `date_creation`,
  `date_modification`, `cree_par` and `modifie_par`. The authors are filled explicitly, never by
  middleware or signals: by `AuthorMixin` in the API, `BaseModelAdmin` in Django admin, and by
  hand (or left empty) in scripts and imports, which pass `auteur=` to `delete()`.
- **Every write to a business table is audited** (`TRA-10`). `BaseModel.save()` and `delete()`
  write an `audit.EntreeAudit` in the same transaction: author, time, action, the row's label and
  the old and new value of each changed field. The same user that fills `cree_par` /
  `modifie_par` is the entry's author. On `BaseModel` tables, `QuerySet.update()` and
  `QuerySet.delete()` raise `UnauditedWriteError`: use `update_audited(auteur, **values)` or work
  row by row. `bulk_create()` and `bulk_update()` bypass `save()`; their callers write entries
  with `apps.audit.service.record()`.
- **Each business model declares its module**, a class attribute such as
  `module = "referentiels"` (a key of `apps/accounts/roles.py`). A reader of the audit log sees
  an entry only if they open its module; a system check (`core.E001`) refuses a model without
  one. Account administration (users, groups, permissions) is audited too, under the scope
  `comptes`, from the user and group admins, the own-password endpoint and the group setup.
  A model may write its entries under a narrower scope (`audit_module`): contact details use
  `coordonnees`, seen only by holders of `agents.view_coordonnees`.
- **Group setup** (`sync_groups()`, after every migrate) adds each profile's permissions and
  keeps those granted by hand; it removes only the rights listed in `REVOKED_PERMISSIONS`
  (`apps/accounts/roles.py`), such as Gestion de carrière reading contact details.
- **The audit log cannot be modified**: a trigger refuses `UPDATE` and `DELETE` on
  `audit_entreeaudit`, and nothing is purged. Passwords are logged as masked changes, never
  hashed values.
- **Integrity lives in the database**: foreign keys with explicit `on_delete`, `NOT NULL`,
  `UniqueConstraint`, `CheckConstraint`, and exclusion constraints for non-overlapping date
  ranges where history must not overlap.
  - **Exclusion constraints** (`django.contrib.postgres`) compare a key with `=` and a
    `daterange(debut, fin, '[)')` with `&&`; the `btree_gist` extension, installed by the first
    `referentiels` migration, lets the key share the GiST index. An end date is the first day
    the row no longer applies, so a successor can start on that same day. **Exception:**
    contracts (`agents.Contrat`) store the last day printed on the signed contract, compared
    with `daterange(date_debut, date_fin, '[]')`, so a successor starts the next day.
  - **Start-only histories**: where each new row replaces the previous one (assignments
    and classifications in `agents`), only `date_effet` is stored, unique per agent; a row
    applies until the agent's next row. No end date, so no gap and no overlap by construction.
  - **Rules that read other rows** (a parent's level, a parent's dates) live in one model method
    called from both `clean()` (forms, admin) and `save()` (scripts), with French messages per
    field.
- **Deletion**: business rows are never hard-deleted. Use `on_delete=PROTECT` by default and a
  status or end date to retire a row. Business models set
  `default_permissions = NO_DELETE` (from `apps.core.models`), so no delete permission exists.
- **History**: evolving facts are rows with `date_effet` (and an end date where relevant), not
  columns overwritten in place.
- **Extensions**: `btree_gist` (exclusion constraints) and `unaccent` (searching names
  without their accents, `__unaccent__icontains`), each installed by a migration.
- **Money**: `DecimalField`, never floats. All amounts are in USD.
- **Primary keys**: `BigAutoField`. The agent's matricule is a unique business key, not the
  primary key.
- **Migrations** are committed, reviewed, and never edited once merged.
- **Naming**: tables, columns and domain terms in French, matching the cahier des charges
  (`agent`, `grade`, `date_engagement`). Code structure and comments in English.

## API

- JSON over HTTP under `/api/`.
- **Locked by default**: every endpoint requires an authenticated session. A view opts out
  explicitly (`/api/health/`, `/api/auth/csrf/` and `/api/auth/login/` do today).
- **Authentication**: Django session cookie with CSRF protection. No tokens stored in the
  browser. The frontend and API are served from the same origin, so no CORS setup is needed.
  The endpoints live under `/api/auth/` (`csrf`, `login`, `logout`, `me`, `password`).
- **401 or 403**: an anonymous request gets `401` ("sign in again"), an authenticated request
  without the right gets `403` ("not allowed"). This comes from
  `apps.accounts.authentication.SessionAuthentication`; do not swap it for DRF's stock class.
- **Messages are in French**, whatever language the browser asks for: there is no
  `LocaleMiddleware`.
- **Authorisation**: role-based, built on Django groups and permissions, enforced in the API and
  mirrored (never replaced) in the UI.
  - **Profiles are groups.** The groups, the modules and which group opens which module are
    declared once in `apps/accounts/roles.py`. After every `migrate`, missing groups and
    permissions are added; nothing an administrator granted in Django admin is removed.
  - **One access permission per module** (`accounts.access_paie`, ...). A module endpoint uses
    `permission_classes = [HasModuleAccess("paie")]` from `apps/accounts/permissions.py`, which
    answers `403` without the permission. Finer permissions (per table, sensitive data) are
    added to the groups by the phase that creates each module's tables, in `EXTRA_PERMISSIONS`
    of `roles.py`. The group setup runs once per `migrate`, after every app's permissions
    exist.
  - **Superusers are for installation only**: they hold every permission, pay included.
- **Business endpoints** are viewsets with `apps.core.mixins.AuthorMixin`, which stamps the
  signed-in user as author, and serializers extending `apps.core.serializers.BaseModelSerializer`,
  which keeps the dates and authors read-only (authors are returned as user ids).
- Validation errors are returned per field so forms can display them next to the input.

## Frontend

- **Single-page application.** Django never renders HR screens; it serves JSON, and Vue renders
  everything in the browser. This is what makes the app feel native:
  - **Client-side routing** with Vue Router in history mode: moving between screens never
    reloads the page, and every screen has its own URL that can be bookmarked or shared.
  - **No full-page form posts**: forms submit through the API and the screen updates in place,
    with field-level errors.
  - **Immediate feedback**: every action shows a loading state, then a success or error
    message; nothing leaves the user waiting on a blank page.
  - **Lazy-loaded routes**: each module's screens are loaded on first visit, so the first load
    stays fast as the application grows.
  - **State survives navigation**: filters, search terms and the current user are kept in
    Pinia while the user moves around.
  - In production the server returns `index.html` for any non-API path, so a refresh or a
    deep link lands on the right screen.
- **Feature-based folders**: code is grouped by business feature, not by technical type. See
  [Frontend folder layout](#frontend-folder-layout) below.
- **Vue 3 Composition API** with `<script setup lang="ts">`. No Options API.
- **PrimeVue 4** for tables, forms, date pickers, dialogs and file upload, with the French
  locale. Do not mix in a second component library.
  - **Stay on version 4.** PrimeVue 5 moved to the commercial PrimeUI licence, whose free tier
    is limited to organisations with fewer than 10 employees; the ARPTC does not qualify.
    Version 4 is MIT-licensed. The version is pinned exactly in `package.json`; do not upgrade
    to 5 without buying licences.
- **Design system**: colours, type, shape and components are defined in
  [`design.md`](design.md). Components read CSS tokens (`--sy-*`) and never hard-code a colour.
  Light and dark themes are both supported; every screen is checked in both.
- **Charts: Apache ECharts** (Apache-2.0) through the `vue-echarts` wrapper (MIT). Chosen
  because rounded bars, rounded donut segments and hatch patterns ("decal") are built in, which
  matches the design system, and because it covers every chart the dashboard and reports need.
  - Import only the chart types and components a screen uses, never the whole library, and keep
    charts in lazy-loaded routes.
  - ECharts draws on a canvas and cannot read CSS variables. Chart colours come from one shared
    helper that reads the `--sy-*` tokens and redraws when the theme changes; no chart
    hard-codes a colour.
  - Wrap charts in components under `src/shared/ui/` so screens never configure ECharts
    directly. The small CSS and SVG charts already there stay until a screen needs axes,
    tooltips or time series.
- **Pinia** for state shared across pages (current user, permissions, reference data). Local
  component state stays local.
- **API access** only through the typed functions in each feature's `api/` folder; components
  do not call `fetch` directly. Those functions all go through `request()` in
  `src/shared/utils/http.ts`, which sends the CSRF token, raises a typed `ApiError` with
  per-field messages, and reports a lost session.
- **Vite dev proxy** forwards `/api`, `/admin` and `/static` to Django, so development matches
  the single-origin production setup. It keeps the browser's `Host` header (object form in
  `vite.config.ts`); Django's CSRF origin check depends on it.
- **Routes declare their permission** in `meta.permission`, taken from
  `src/shared/utils/modules.ts`, the same map the side menu uses. Without it, the shell shows
  "Accès refusé" in place of the page and keeps the URL; the menu hides the entry.
- **Routes are protected by default.** The router guard sends anonymous visitors to
  `/connexion`; a route opts out with `meta.public`. This is a convenience, not a security
  boundary: the API enforces access.
- Interface text in French.

### Frontend folder layout

Code is grouped by **feature**: everything one business area needs (screens, components, state,
API calls) lives in one folder. Code used by several features lives in `shared/`. A feature
folder can be read, changed or removed without searching the whole tree.

```
frontend/src/
├── features/
│   ├── auth/                    # sign-in, sign-out, current user, own password
│   │   ├── api/                 # auth.ts: login(), logout(), fetchMe(), changePassword()
│   │   ├── components/          # UserMenu.vue
│   │   ├── composables/         # useX.ts: reusable logic with no state shared across pages
│   │   ├── stores/              # auth.ts: Pinia store for the current user
│   │   ├── views/               # LoginView.vue, PasswordView.vue
│   │   └── routes.ts            # this feature's routes, lazy-loaded
│   ├── dashboard/
│   ├── systeme/                 # system status (health check)
│   ├── audit/                   # audit log screen (read-only)
│   ├── referentiels/            # reference data: organisation, sites, classification, fonctions, contract types, documents, exits and suspensions, banks, general parameters (editable by their editors)
│   ├── design/                  # design guide page
│   ├── agents/                  # agent list, Pièces des agents (documents, events); then one folder per module:
│   └── ...                      # carriere, personnel, paie, social, formation
├── shared/
│   ├── ui/                      # generic components: StatCard, DonutChart, ThemeToggle, ...
│   ├── layouts/                 # AppShell.vue: side menu and top bar
│   ├── theme/                   # tokens.css, main.css, preset.ts, store.ts (light/dark)
│   └── utils/                   # http.ts (request(), ApiError), dates.ts, formatters
├── router/                      # index.ts assembles the features' routes; guards.ts;
│                                # PlaceholderView.vue for modules not built yet
├── App.vue                      # root component
└── main.ts                      # application entry point
```

Rules:

- **Feature names follow the backend.** A feature folder matches the Django app or module it
  talks to (`agents`, `carriere`, `paie`, ...), so the same word finds the code on both sides.
  `auth` matches `apps.accounts`.
- **A feature only has the subfolders it needs.** The full set is `api/`, `components/`,
  `composables/`, `stores/` and `views/`, plus a `routes.ts`.
- **`views/` holds routed pages; `components/` holds the pieces they are built from.** A
  component used by one feature stays in that feature, even if it looks generic. It moves to
  `shared/ui/` when a second feature needs it.
- **Imports go one way**: `features/` may import from `shared/`. `shared/` never imports from
  `features/`. The `auth` store is the one exception, read by `shared/layouts/` and
  `router/` because every screen depends on the current user.
- **Features import one another sparingly**, and only through stores, composables or `api/`
  functions, never another feature's components or views. If two features need the same
  component, it belongs in `shared/ui/`.
- **Routes are declared by their feature.** Each `routes.ts` exports its routes with lazy
  `() => import(...)` components; `router/index.ts` only assembles them and installs the guards.
- **Tests sit next to the code** in a `__tests__/` folder (`features/auth/stores/__tests__/`).
- **Import with the `@/` alias** (`@/shared/ui/StatCard.vue`, `@/features/auth/stores/auth`),
  never with long relative paths across folders.

## Files and documents

Scanned supporting documents (PDF, JPEG and PNG) are stored on the server filesystem through
Django's storage API, outside the web root, and served only through authenticated views. The
database keeps the metadata (`agents.Document`) and, from roadmap 2.7, the link to the event
the document justifies.

- **Encrypted at rest** (`NF-03`): `apps.core.storage.EncryptedFileSystemStorage` encrypts every
  file with Fernet (`cryptography`) before it reaches the disk and decrypts it in memory to serve
  it. The keys are `SYRH_DOCUMENT_KEYS` (comma-separated: the first encrypts, all decrypt, for
  rotation); system check `core.E002` refuses to start without a valid one. Files live under
  `SYRH_DOCUMENT_ROOT` (default `backend/var/documents/`, ignored by git), with a random name.
  There is no `MEDIA_URL`.
- **Every upload goes through `apps.agents.documents.create_document()`**: the format is read
  from the file's first bytes, the size checked against the general parameter
  `taille_max_piece`, the original name cleaned. Requests are capped at 50 Mo.
- **Served** with the stored type, `Content-Disposition` (inline or attachment),
  `X-Content-Type-Options: nosniff` and `Cache-Control: private, no-store`.
- **Documents on events**: `agents.PieceJointe` attaches a document to any event model of
  `MODELES_EVENEMENT` (generic key). An event's required pieces are the `PieceRequise` rows of its
  kind open on its date, matched by type code; `apps.agents.pieces.pieces_manquantes(event)` is
  the check the validation workflow calls. A new event model implements the protocol of
  `apps/agents/evenements.py` (`evenement`, `date_evenement`) and joins `evenements_de()`.
- **Confidential document types** (`TypeDocument.confidentiel`) are read only by the groups set
  on the type; their documents are absent from every list for anyone else.
- Uploads with progress go through `upload()` in `src/shared/utils/http.ts`, which keeps the CSRF
  and `ApiError` behaviour of `request()`.

## Security

- Secrets come from the environment; `.env` is never committed.
- `DEBUG` is off unless explicitly enabled.
- HTTPS in production (`NF-03`).
- Passwords are validated by Django's password validators.
- Sensitive data (pay, medical, identity documents) is restricted by role at the API level.
- Every write is recorded in the audit log (`TRA-10`).

## Quality gates

A change is ready to merge when all of these pass:

| Check | Command |
| --- | --- |
| Backend tests | `cd backend && uv run python manage.py test` |
| Backend lint and format | `cd backend && uv run ruff check . && uv run ruff format --check .` |
| No missing migration | `cd backend && uv run python manage.py makemigrations --check` |
| Frontend tests | `cd frontend && npx vitest run` |
| Frontend lint | `cd frontend && npm run lint` |
| Frontend type-check and build | `cd frontend && npm run build` |

Every model rule (constraint, computed value, state transition) has a backend test. Tests run
against PostgreSQL.

## Decisions not yet taken

Decide these when the roadmap reaches them, then record the choice above.

| Topic | Needed for |
| --- | --- |
| Time-clock integration (direct interface or file import) | Attendance phase; see `Q14` |
