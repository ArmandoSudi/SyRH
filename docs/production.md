# Going live

How SyRH is installed for real, on a server of the ARPTC, and how it changes version afterwards. The test server and the daily
running are in [`deployment.md`](deployment.md); the way back from a disaster in [`restauration.md`](restauration.md).

## The three environments

| | Test | Training | Production |
| --- | --- | --- | --- |
| For | The stakeholders, before each version | The users, during the training | The real work |
| Data | Demonstration | Demonstration, remade before each session | Real, never copied elsewhere |
| `SYRH_ENVIRONNEMENT` | `test` | `formation` | `production` |
| Version | `main` | The tag of production | A tag |

Test and training say so in an orange band on every page. Each has its own server, or at least its own database, documents and keys.
**A copy of the real data never goes to the test or the training**: it holds salaries and medical care.

## 1. The server

For 500 agents, 30 users and ten years (`NF-09`), to be confirmed by the IT team (`Q84`):

| | Proposed |
| --- | --- |
| Machine | 4 processors, 16 GB of memory, on the servers of the ARPTC |
| Disks | 200 GB for the system, the database and the documents; another disk of 500 GB for the backups |
| System | Ubuntu Server LTS, updated, its clock synchronised |
| Network | A name such as `syrh.<domain of the ARPTC>`, reached from every site; ports 80 and 443 only |
| Power and care | An uninterruptible supply; someone named to look after it |

## 2. The installation

As in [`deployment.md`](deployment.md#what-was-installed-once), steps 1 to 4, with an account `syrh` instead of a person's. Then:

1. **The certificate**, for the name of the server, from the authority the ARPTC uses. In `/etc/ssl/syrh`: `fullchain.pem`, and
   `privkey.pem` readable by root only. Note the day it ends.
2. **The backups**: the folder, the passphrase and the copy, as in [`deployment.md`](deployment.md#backups).
3. **The settings**, in `/srv/syrh/backend/.env`, readable by `syrh` only. New keys, never those of the test server:

   ```ini
   DJANGO_SECRET_KEY=<generated>
   DJANGO_DEBUG=False
   DJANGO_ALLOWED_HOSTS=<name of the server>,localhost
   DATABASE_URL=postgres://syrh:<generated>@localhost:5432/syrh
   SYRH_ENVIRONNEMENT=production
   SYRH_NGINX=nginx-syrh-production.conf
   SYRH_URL=https://<name of the server>
   SYRH_DOCUMENT_KEYS=<generated>
   SYRH_DOCUMENT_ROOT=/var/lib/syrh/documents
   SYRH_SAUVEGARDE_DOSSIER=/var/backups/syrh
   SYRH_SAUVEGARDE_PHRASE=/etc/syrh/sauvegarde.phrase
   SYRH_SAUVEGARDE_DISTANTE=syrh@<other site>:/srv/sauvegardes/syrh
   ```

   No `DJANGO_SECURE_COOKIES` nor `SYRH_DOUBLE_AUTHENTIFICATION`: their default is the safe one.
4. **The first start**: the line `SYRH_SAUVEGARDE_DOSSIER` is added after it, since there is nothing to back up yet.

   ```bash
   /srv/syrh/deploy/update.sh <tag>
   ```

5. **The first account**, which sets up its phone at its first sign-in:

   ```bash
   cd /srv/syrh/backend && uv run --no-sync python manage.py createsuperuser
   ```

   With it, in Django admin, create two accounts « Administrateur système » in the name of real people. Once both have signed in,
   disable the first.

## 3. The data

In this order, each service checking its own before the next step (`REP-05`). The rules, types of alert and models of documents come
with SyRH.

| # | What | Where | Checked by |
| --- | --- | --- | --- |
| 1 | Organisation, sites, classification, functions, types, parameters, public holidays | Référentiels | Gestion de carrière, Direction RH |
| 2 | Pay items, scales, banks | Paie | Rémunération |
| 3 | Providers, agreements, price lists | Social | Social |
| 4 | Agents, dependants, career | Agents › Importer les dossiers existants | Gestion de carrière |
| 5 | Leave balances, absences in progress | Agents | Administration du personnel |
| 6 | Bank accounts, CNSS numbers, loans in progress | Agents, Paie | Rémunération |
| 7 | The accounts of the users, each linked to their agent and profile | Django admin | Each chef de service |

No `create_demo_*` command: they refuse to run without `DEBUG`, and it stays off.

## 4. Before opening

```bash
cd /srv/syrh/backend && uv run --no-sync python manage.py verifier_production
```

It lists what is missing, and must say « SyRH est prêt ». Then, by hand:

- [ ] The questions marked « À régler avant la mise en service » of `questions-ouvertes.md` are answered.
- [ ] A restore test has passed from the copy of the other site.
- [ ] The passphrase and the document keys are in a safe place, off the server, known to two people.
- [ ] Each service has signed for its data.
- [ ] Each user has been trained, and has signed in once.
- [ ] SyRH opens in less than three seconds from the farthest site.
- [ ] The Direction RH has signed the start.

**The pay does not start that day**: it runs beside the official one first, as said in
[`deployment.md`](deployment.md#going-live-with-the-pay).

## 5. Changing version

Outside working hours, and **never between the opening of a pay month and its closing** (`NF-06`).

1. The version ran on the test server, and its tag is on the repository.
2. Tell the users the day before.
3. `/srv/syrh/deploy/update.sh <tag>`: it backs up first, and stops there if the backup fails.
4. Sign in, open an agent, a document, the last pay month. Read « Système ».

**To go back**: `update.sh <previous tag>` if the new version brought no migration. If it did, also restore the backup it made, by
[`restauration.md`](restauration.md): what was entered since is lost, so decide within the hour.

## 6. Keeping it running

| When | What |
| --- | --- |
| Each morning | The email of the backups, if any |
| Each month | Security updates of Ubuntu; the space left on the disks (`df -h`) |
| Each quarter | The result of the restore test, in « Système »; the accounts of those who left |
| Each year | The certificate; a restoration by hand; the public holidays and the parameters |

The audit log is never emptied (`NF-05`: ten years at least), nor are the files of those who left (`NF-13`).
