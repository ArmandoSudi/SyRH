# Test server

The test server lets stakeholders try SyRH before each milestone ships. It pulls the code from
GitHub by hand for now; a CI/CD pipeline will later run the same update script.

| | |
| --- | --- |
| Machine | Ubuntu 26.04 on the local network, `192.168.1.67` |
| Address | <http://192.168.1.67:8080> (port 80 belongs to the GLPI container already on the machine) |
| Code | `/srv/syrh`, a clone of `https://github.com/ArmandoSudi/SyRH.git` (public, so no key), owned by `armando` |
| Backend | gunicorn on `127.0.0.1:8001`, systemd unit `syrh` ([`deploy/syrh.service`](../deploy/syrh.service)); a 120 s timeout, in gunicorn and nginx, for the data import of about 500 agents |
| Worker | `db_worker` from django-tasks-db, systemd unit `syrh-worker` ([`deploy/syrh-worker.service`](../deploy/syrh-worker.service)): runs the tasks queued in PostgreSQL |
| Daily alerts | systemd timer `syrh-alertes.timer` at 06:00 Kinshasa time, starting `syrh-alertes.service`, which queues the alert computation for the worker ([`deploy/syrh-alertes.timer`](../deploy/syrh-alertes.timer)) |
| Frontend | the built Vue app (`frontend/dist`), served by nginx with `/api`, `/admin` and `/static` ([`deploy/nginx-syrh.conf`](../deploy/nginx-syrh.conf)) |
| Database | PostgreSQL 18, database and role `syrh`, local only |
| Secrets | `/srv/syrh/backend/.env` and `~/syrh-secrets.env`, both readable by `armando` only, never committed |

## Update the server

Push the branch to GitHub, then on the server:

```bash
/srv/syrh/deploy/update.sh main
```

The script resets `/srv/syrh` to `origin/<branch>`, installs the backend dependencies, migrates,
collects the static files, builds the frontend, reinstalls the systemd units (backend, worker,
daily alerts timer) and the nginx site, and restarts them. It stops at the first error. Django's `check --deploy` only prints a note:
it reports the missing HTTPS, expected on this server for now, and the console email backend until `EMAIL_URL` is set (see « Email »). A branch other than `main` can be shown to the
stakeholders the same way.

## What was installed once

These steps were done by hand the first time; they don't need repeating for an update.

1. **System packages**: `nodejs`, `npm`, `postgresql`, `nginx`, `git`, `build-essential`,
   `pipx`, then `pipx install uv` for `armando`.
2. **Database**: role `syrh` with a generated password, database `syrh` owned by it, and the
   `btree_gist` extension (the reference tables' exclusion constraints need it).
3. **Code**: `/srv/syrh` created, owned by `armando`, and the repository cloned into it over
   HTTPS. If the repository becomes private, add a read-only deploy key under Settings → Deploy
   keys and switch `origin` to the SSH address.
4. **Access**: the developer's machine signs in to `armando` with an SSH key, and `armando` has
   sudo without a password (`/etc/sudoers.d/armando-setup`), which `update.sh` needs.
5. **Configuration**: `/srv/syrh/backend/.env`:

   ```ini
   DJANGO_SECRET_KEY=<generated>
   DJANGO_DEBUG=False
   DJANGO_ALLOWED_HOSTS=192.168.1.67,localhost
   DJANGO_SECURE_COOKIES=False
   SYRH_DOUBLE_AUTHENTIFICATION=False
   DATABASE_URL=postgres://syrh:<generated>@localhost:5432/syrh
   SYRH_DOCUMENT_KEYS=<generated Fernet key>
   SYRH_DOCUMENT_ROOT=/var/lib/syrh/documents
   ```

   `DJANGO_SECURE_COOKIES=False` because the server has no HTTPS yet: without it the browser
   would never send the session cookie back, and sign-in would fail. Remove it once the server
   has a certificate.
   `SYRH_DOUBLE_AUTHENTIFICATION=False` because the stakeholders share the demo accounts, and a code belongs to one
   phone (roadmap 9.4). **Add it before the first update that includes 9.4**, or the sensitive demo accounts ask for a
   phone. In production, leave it out.
   **Scanned documents** (roadmap 2.6, done before the first update that includes it): SyRH
   refuses to start without `SYRH_DOCUMENT_KEYS` (system check `core.E002`), so add it before
   running `update.sh`. Generate the key and create the directory once:

   ```bash
   cd /srv/syrh/backend
   uv run --no-sync python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   sudo install -d -o armando -g armando -m 700 /var/lib/syrh/documents
   ```

   Every document is encrypted with this key: **losing it loses every document**. Keep a copy
   in `~/syrh-secrets.env` and one off the machine, apart from the backups of the database and
   of `/var/lib/syrh/documents` (the two are only useful together). To change the key, put the
   new one first and keep the old one after it, comma-separated: old files still open, new ones
   use the new key. Uploads are capped at 50 Mo by nginx (`client_max_body_size`) and by
   Django. No virus scan runs on uploads (`Q38`); only PDF, JPEG and PNG, recognised from their
   content, are accepted.
6. **Firewall**: `ufw allow 8080/tcp`.
7. **First deployment**: `deploy/update.sh main`.
8. **Demo data**: the demo accounts and reference data, so stakeholders have something to try.
   The `create_demo_*` commands refuse to run without `DEBUG`, so they are run once with it
   forced on for that command only:

   ```bash
   cd /srv/syrh/backend
   . ~/syrh-secrets.env
   export DJANGO_DEBUG=True
   uv run --no-sync python manage.py create_demo_users --password "$DEMO"
   for c in organisation classification fonctions types_contrat pieces sorties banques parametres agents absences conges maladies releves heures_sup stagiaires journaliers baremes calcul periodes elements virements prets decomptes; do
     uv run --no-sync python manage.py create_demo_$c
   done
   ```

   The demo accounts' password is `DEMO` in `~/syrh-secrets.env` on the server. It is the same
   as in the developer's local `demo-users.md`, so that list works on the test server too, with
   <http://192.168.1.67:8080> in place of `localhost:5173`.

## Sign-in

| Setting | What |
| --- | --- |
| `SYRH_DOUBLE_AUTHENTIFICATION` | The code of a phone for Paie, Social, Système and Django admin. On unless `DEBUG`. |
| `SYRH_INACTIVITE` | Minutes without activity before signing out: 30. |

The clock of the server must be right, or no code is: `timedatectl` says « System clock synchronized: yes ».

The administrator resets the phone of the others in Django admin. For their own:

```bash
cd /srv/syrh/backend && uv run --no-sync python manage.py reinitialiser_double_authentification <identifiant>
```

## Daily alerts

Every morning at 06:00 the timer queues the alert computation; the worker runs it within a few
seconds (roadmap 4.1). The « Alertes » page shows « Dernier calcul le … » with its outcome, in
red when it failed; the Administrateur système reads the error there.

```bash
systemctl list-timers syrh-alertes.timer   # next and last start
sudo journalctl -u syrh-alertes -n 20      # the queuing
sudo journalctl -u syrh-worker -n 50       # the computation, task by task
```

To compute a day again by hand, through the worker or directly (a run never duplicates an
alert, so it is safe to repeat):

```bash
cd /srv/syrh/backend
uv run --no-sync python manage.py planifier_alertes --jour 2026-12-03
uv run --no-sync python manage.py calculer_alertes --jour 2026-12-03
```

The worker keeps the result of every task in the `django_tasks_db_dbtaskresult` table; prune
the old ones from time to time with `manage.py prune_db_task_results`.

## Going live with the pay

The first months of pay run beside the official payroll (roadmap 6.18). Nothing is set on the server: the switch
is a decision taken in SyRH, not a deployment.

1. Rémunération opens the first month in « Paie › Périodes », then starts « Paie › Double paie » **before that
   month is closed**. A month closed without it is paid by SyRH, for good.
2. While it lasts, SyRH refuses the transfer orders and the payslips by email of those months.
3. After two months in a row are closed, compared and explained, Rémunération submits the switch and the Direction RH
   approves it. SyRH pays the next month, and the official payroll must stop. The approval cannot be undone: back
   up the database first.

`create_demo_double` loads a demo run on a development database without `create_demo_periodes`;
`ecrire_paie_officielle_demo 2026-12 officiel.xlsx` writes a filled file to import. Both refuse to run when
`DEBUG` is off.

## Email

After a successful morning run, the worker sends each recipient of the new alerts one email (the
daily digest, roadmap 4.4). A user gets it when their account is active, has an email address
(set by the Administrateur système in Django admin) and « Recevoir le résumé quotidien par
courriel » is on in « Mes préférences » (the default).

The payslips of an approved month go the same way (roadmap 6.20), through the worker, one PDF to
each agent's address.

**The mail account is set in SyRH**: « Messagerie », for the Administrateur système, holds the
server, the account, its password (stored encrypted with `SYRH_DOCUMENT_KEYS`) and the sender,
with a test message. Once saved there, those settings are used and the ones below are not; no
restart is needed. « Revenir aux réglages du serveur » goes back to them. Losing
`SYRH_DOCUMENT_KEYS` loses the password: type it again in « Messagerie ».

Until then, three settings in `backend/.env`, then `sudo systemctl restart syrh syrh-worker`:

| Setting | What |
| --- | --- |
| `EMAIL_URL` | The mail server: `smtp+tls://user:password@host:587` (STARTTLS) or `smtp+ssl://user:password@host:465` (SSL). URL-encode the special characters of the user and password (`@` as `%40`). Without it, emails are printed in the worker's log instead of sent: the current state of the test server. |
| `DEFAULT_FROM_EMAIL` | The sender, for example `SyRH <syrh@arptc.gouv.cd>`. The mail server must accept it. |
| `SYRH_URL` | The address users open SyRH at, for the link in the email, for example `http://192.168.1.67:8080`. |

To test a send, then to look at the digests of the last run:

```bash
cd /srv/syrh/backend
uv run --no-sync python manage.py sendtestemail you@example.org
sudo journalctl -u syrh-worker -n 100   # the digests, when EMAIL_URL is unset
```

Each run records who was sent its digest, so sending again never sends twice. When the mail
server was down or refused an address, the run keeps the errors of the last try (Django admin,
« Calculs des alertes », « Erreurs d'envoi du résumé »); fix the cause, then send the missing
ones:

```bash
uv run --no-sync python manage.py envoyer_resume              # the last successful run
uv run --no-sync python manage.py envoyer_resume --execution 12
```

## Troubleshooting

| Symptom | Look at |
| --- | --- |
| 502 Bad Gateway | `sudo systemctl status syrh` and `sudo journalctl -u syrh -n 50` |
| Page not found or old screens | Did `update.sh` finish? `ls /srv/syrh/frontend/dist` |
| Sign-in loops back to the login page | `DJANGO_SECURE_COOKIES=False` missing from `.env` while the site is served over HTTP |
| 400 Bad Request | The address used is not in `DJANGO_ALLOWED_HOSTS` |
| nginx errors | `sudo nginx -t` and `sudo tail /var/log/nginx/error.log` |
| « Dernier calcul » is not today | `systemctl list-timers syrh-alertes.timer`, then `sudo systemctl status syrh-worker` and `sudo journalctl -u syrh-worker -n 50` |
| No daily email | The user's address, active account and « Mes préférences »; any new alert that morning? « Messagerie » or `EMAIL_URL` set? « Envoyer l'essai » in « Messagerie »; The errors on the run in Django admin; `manage.py sendtestemail`; then `manage.py envoyer_resume` |
| Payslips not sent | The worker running (`systemctl status syrh-worker`)? « Bulletins par courriel » in the month's detail gives each agent's outcome and the server's answer; « Envoyer l'essai » in « Messagerie »; then « Renvoyer ce qui reste ». A sending stuck for two hours is closed as interrupted by the next one |
| Email sent but the link is wrong | `SYRH_URL` in `.env` |
| « Dernier calcul … échoué » | The error on the « Alertes » page (as administrator) or `sudo journalctl -u syrh-worker`; fix, then `manage.py calculer_alertes` |
