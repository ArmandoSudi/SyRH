# Notifications — plan

Task groups for roadmap phase 4.4, in this order:

1. seen per user;
2. the bell;
3. the « Alertes » page and the dashboard card;
4. preferences;
5. the email digest;
6. SMTP settings and deployment;
7. demo data, user guide and walkthrough;
8. wrap-up and the Milestone 4 pull request.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own. Reuse `alertes.acces.types_recus`, the alerts
serializer and registry labels, the worker and the `calculer_alertes` task.

## 1. Seen per user

1. `alertes.Vue(alerte, utilisateur, vue_le)` (D1), unique per alert and user, never deleted.
2. API: `nouvelle` (bool) on each alert of `/api/alertes/`; `POST /api/alertes/{id}/vue/` and
   `POST /api/alertes/tout-vu/` (D2, D4); `GET /api/alertes/compte/` → unseen open count (D3).
3. Tests: own alerts only, idempotent marks, the count, fixed query counts.

## 2. The bell

1. `AppShell.vue`: the badge and the panel (D5), shown to users who receive alerts; a Pinia
   store for the count, refreshed on navigation and every five minutes.
2. Specs: badge hidden at zero and for non-recipients, « 9+ », panel content, mark seen, mark
   all.

## 3. The « Alertes » page and the dashboard card

1. « Nouvelle » tag, « Marquer comme vue », « Tout marquer comme vu » on the page (D6); the bell
   count follows.
2. Dashboard card « Mes alertes » (D7); remove `EcheancesEnfantsCard` and
   `/api/agents/echeances-enfants/`, and `echeances_enfants` if unused.
3. Tests and specs.

## 4. Preferences

1. `accounts.User.resume_quotidien` (bool, default true) or a `Preferences` row; exposed on
   `/api/auth/me/` and changed by `PATCH /api/auth/preferences/` (D10).
2. « Mes préférences » page and its user menu entry.
3. Tests and specs.

## 5. The email digest

1. `alertes.EnvoiResume(execution, utilisateur, envoye_le)` (D11); `erreurs_envoi` on
   `ExecutionAlertes`.
2. `alertes.resume.envoyer(execution)`: the run's opened alerts by type, the recipients by group,
   one message per user with an address and the setting on (D8, D9, D10), French text and HTML
   templates (D12), sent through `django.core.mail` with the default mailer.
3. Called by the `calculer_alertes` task after a successful run, outside the run's transaction;
   a command `envoyer_resume [--execution]` to retry.
4. Tests (validation M1 to M4).

## 6. SMTP settings and deployment

1. `MAILERS` and `DEFAULT_FROM_EMAIL` from the environment, console backend by default (D13);
   `SYRH_URL` setting; `.env.example` updated.
2. `docs/deployment.md`: the email settings, how to test a send, troubleshooting rows.

## 7. Demo data, user guide and walkthrough

1. Demo accounts get example emails on the reserved `.example` domain, so the digest shows in
   the worker's console output.
2. User guide: the bell, « vue », the dashboard card, preferences, the daily email; screenshots.
3. Walkthrough on the scratch servers (validation section 4).

## 8. Wrap-up and the Milestone 4 pull request

1. Findings recorded in `requirements.md`; tick 4.4 in `specs/roadmap.md`; tech stack.
2. Run the changelog skill. Merging into `main` stays the user's call.
3. After the local merge, one pull request for Milestone 4, as the merge rule says.
