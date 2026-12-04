# Notifications — requirements

Roadmap phase **4.4 Notifications**: the alerts of 4.1 and 4.2 reach their recipients, in the
application (a bell with what is new, « vue » per user) and by a daily email digest (`TRA-04`).
Last phase of Milestone 4 (Alerts).

Branch: `feature/notifications`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**: `TRA-04`: notify in the application and by email the deadlines (end of
  probation, end of contract, end of internship, annuité, retirement, a child's age limit, end
  of interim, expired voucher).
- **`missions.md`**: principle 9 (least privilege); success criterion « upcoming deadlines are
  flagged before they happen, not discovered after ».
- **Already in place**:
  - stored alerts (`alertes.Alerte`), one per type, object, due date and lead time, opened,
    past due or resolved by the daily run; read by the users of the type's recipient groups
    (`alertes.acces.types_recus`), on the « Alertes » page (4.1);
  - six alert types: the child reaching 25 (4.1) and five career kinds (4.2);
  - the worker (`db_worker`, systemd unit `syrh-worker`) runs the `calculer_alertes` task queued
    every morning at 06:00 by `syrh-alertes.timer`;
  - email: Django 6.1 `MAILERS` set to the console backend; no SMTP server is configured on the
    test server (`docs/deployment.md`);
  - the account's `email` (`accounts.User`), set by the administrator;
  - a « Notifications » bell button in the header (`AppShell.vue`), with no behaviour yet;
  - the dashboard card « Enfants atteignant 25 ans » (`EcheancesEnfantsCard.vue`), computed
    live, set aside in 4.1 to be revisited here;
  - the user menu (`UserMenu.vue`): « Changer le mot de passe », « Se déconnecter »; no account
    page.
- **Phase 4.3** was ticked: the child reaching 25 shipped with the engine in 4.1.

## Scope

### In scope

1. **« Vue » per user** on alerts, explicit.
2. **The bell**: a badge with the count of unseen open alerts and a panel with the latest.
3. **The « Alertes » page**: unseen alerts highlighted, marked seen one by one or all at once.
4. **The daily email digest** after the morning run, with a per-user opt-out.
5. **A dashboard card « Mes alertes »** replacing « Enfants atteignant 25 ans ».
6. **SMTP settings** from the environment; deployment notes.
7. **User guide, deployment, roadmap, tech stack, changelog; the Milestone 4 pull request.**

### Out of scope

| Item | Where it goes |
| --- | --- |
| « Traitée » (handled), shared by the recipients | Not done **(asked)** |
| One email per alert | Not done: a daily digest **(asked)** |
| Emails to the agent's contact address | Not done: the account's email **(asked)** |
| Live push (websocket) | Not needed: the bell refreshes on navigation and every few minutes |
| The annuité and expired voucher deadlines | Later phases, with their own alert kinds |
| Configuring ARPTC's SMTP server | When its details are known: the settings are ready |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-04.

### Seen per user

- **D1 — A notification is an alert as one user sees it.** **(asked)** No new message rows: a
  user's notifications are the alerts of the types they receive. A new table
  `alertes.Vue(alerte, utilisateur, vue_le)`, unique per alert and user, records what each user
  has seen; rows are never deleted.
- **D2 — Seen explicitly.** **(asked)** An alert becomes seen for a user when they click it in the
  panel or on the page, or with « Tout marquer comme vu », which marks every alert they receive,
  open or closed. Opening the page marks nothing.
- **D3 — What counts as new.** The bell's badge counts the user's **open** alerts not seen yet
  (`ouverte`, no `Vue` for them); a past due or resolved alert no longer counts, seen or not.
- **D4 — Only one's own.** A user marks only alerts of the types they receive; another alert is
  answered `404`. Seen marks are not audited (personal reading state, like the session).

### The bell, the page and the dashboard

- **D5 — The bell.** **(asked)** A badge with the number of unseen open alerts (« 9+ » past nine),
  hidden at zero and for users who receive no alert. A click opens a panel with the ten latest
  open alerts, unseen first, each with its type, agent, object and due date; a click on one marks
  it seen and opens the « Alertes » page; « Tout marquer comme vu » and « Voir toutes les
  alertes ». The count refreshes on each navigation and every five minutes.
- **D6 — The « Alertes » page.** Unseen alerts are highlighted with a « Nouvelle » tag and a
  « Marquer comme vue » action; a « Tout marquer comme vu » button above the list.
- **D7 — The dashboard card « Mes alertes ».** **(asked)** For users who receive alerts, the card
  shows the count of unseen open alerts and the five soonest open ones, with a link to the page.
  The card « Enfants atteignant 25 ans » and its endpoint `/api/agents/echeances-enfants/` are
  removed; `dependants.echeances_enfants` goes if nothing else uses it.

### The email digest

- **D8 — A daily digest.** **(asked)** After a successful run, the task sends each user one email
  listing the alerts **opened by that run** for the types they receive. No email when none
  opened, when the run failed or was skipped.
- **D9 — The address.** **(asked)** The account's `email`; an active user without one gets
  nothing. Inactive accounts get nothing.
- **D10 — Opt-out.** **(asked)** A per-user setting « Recevoir le résumé quotidien par courriel »,
  on by default, in a new « Mes préférences » page from the user menu.
- **D11 — Sent once.** Each run records who was sent its digest (`EnvoiResume(execution,
  utilisateur, envoye_le)`, unique per run and user); a second run the same day opens nothing,
  so sends nothing, and a retry of the sending step skips those already sent. A failed send is
  recorded on the run (`erreurs_envoi`), does not undo the alerts and leaves the others sent.
- **D12 — Content.** In French: subject « SyRH — N nouvelle(s) alerte(s) du jj/mm/aaaa »; plain
  text and HTML, one line per alert (due date, type, agent matricule and name, object label, lead
  time), grouped by type, and a link to the « Alertes » page built from a new setting
  `SYRH_URL`. No other personal data than what the « Alertes » page shows.
- **D13 — SMTP from the environment.** `MAILERS["default"]` reads an `EMAIL_URL`-style set of
  environment variables (host, port, user, password, TLS) and `DEFAULT_FROM_EMAIL`; without them
  the console backend stays. Secrets stay in `.env`, never in the repository.
- **D14 — Fixed cost.** Building the digests reads the run's alerts, the recipient groups and the
  users in a fixed number of queries, whatever the number of recipients.

## Findings

Recorded during implementation (2026-12-04).

- **The bell is for recipients only.** Non-recipients see no bell at all, rather than an empty
  one: the badge has nothing to count for them and the « Alertes » page refuses them (D5).
- **A superuser receives every type**, as `types_recus` already said: the digest includes them
  when they have an address.
- **An exited agent's account gets no digest**, like it cannot sign in (exit D11): the recipients
  query leaves out users whose agent has a validated exit before today, on top of inactive
  accounts (D9).
- **Only alerts still open are listed.** A retry days later leaves out an alert of that run
  resolved since, so the email never announces a deadline already gone.
- **One deadline found inside two lead times gives two lines.** A deadline 12 days ahead opens
  its 90-day and 30-day alerts the same morning; the digest lists both, as the page does. Kept:
  both rows exist, and merging them would make the email and the page disagree.
- **Never raises.** `envoyer` records any failure on the run (one bad address, or the server
  unreachable) and returns: the run stays « Réussi » and the alerts are saved; the errors kept are
  those of the last try, readable in Django admin.
- **The child card's endpoint went with it.** `/api/agents/echeances-enfants/`,
  `dependants.echeances_enfants`, its tests and screenshot 58 are removed (D7); the dashboard
  card is « Mes alertes », shown on `RECOIT_ALERTES` instead of the Agents module.
- **SSL scheme.** `django-environ` reads `smtps://` as STARTTLS; implicit SSL on 465 is
  `smtp+ssl://`, as `.env.example` and `deployment.md` say.
- **Walkthrough fixes.** At phone width the panel hung off the left of the screen (the bell is
  not at the edge): it now spans the screen; the lime « Tout marquer comme vu » link was hard to
  read on white; the preferences switch was squashed by its label. Fixed and checked.
- **Existing: the demonstration dashboard overflows at 375 px.** Its sample sections are 330 px
  wide inside a 278 px column, before and after this phase; left for the dashboard phase that
  replaces them.
- **Demo accounts have `<name>@syrh.example` addresses**, so the digest shows in the worker's
  console; the walkthrough sent three digests for a contract moved 12 days ahead (Gestion de
  carrière, its chef de service and chef de bureau), none to the opted-out Direction RH account,
  and nothing on a second run.
