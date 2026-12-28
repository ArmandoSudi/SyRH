# Restoring SyRH

What to do when the server, its database or its documents are lost. The aim is `NF-07`: one day of data lost at most, back in
less than eight hours. The backups themselves are set up in [`deployment.md`](deployment.md#backups).

**This replaces the data of SyRH.** The Direction RH decides it, never one person alone.

## What you need

| | Where |
| --- | --- |
| The last backup: `base/syrh-<date>.dump.gpg` and `documents/` | `/var/backups/syrh`, or its copy on the other site |
| The passphrase of the backups | Kept off the server, with the document keys |
| `SYRH_DOCUMENT_KEYS` | The same: without it, no document opens |
| A server | The same one, or a new one prepared as in `deployment.md` |

## 1. Stop SyRH

Nobody must write during the restoration.

```bash
sudo systemctl stop syrh syrh-worker syrh-alertes.timer syrh-sauvegarde.timer
```

## 2. Bring the backup back

Only if this server lost it. From the other site, into the backup folder:

```bash
rsync -a syrh@<other site>:/srv/sauvegardes/syrh/ /var/backups/syrh/
```

Write the passphrase in the file named by `SYRH_SAUVEGARDE_PHRASE`, and `SYRH_DOCUMENT_KEYS` in `backend/.env`.

## 3. Restore the database

In a new database: the damaged one stays, should anything be wanted from it.

```bash
createdb -h localhost -U syrh -T template0 syrh_restauree
```

```bash
gpg --batch --pinentry-mode loopback --passphrase-file /etc/syrh/sauvegarde.phrase --decrypt "$(ls /var/backups/syrh/base/*.dump.gpg | tail -1)" | pg_restore -h localhost -U syrh --no-owner --no-privileges --exit-on-error -d syrh_restauree
```

To go back to an earlier day, give that file instead of the last one.

## 4. Put the documents back

They never change once written, so copying them over what is there loses nothing.

```bash
rsync -a /var/backups/syrh/documents/ /var/lib/syrh/documents/
```

## 5. Point SyRH at it

In `backend/.env`, end `DATABASE_URL` with `/syrh_restauree`. Then bring the database to the version of the code, and start:

```bash
cd /srv/syrh/backend && uv run --no-sync python manage.py migrate
```

```bash
sudo systemctl start syrh syrh-worker syrh-alertes.timer syrh-sauvegarde.timer
```

## 6. Check before opening it to everyone

- « Système » names the restored database.
- The last entries of « Journal d'audit » are of the evening of the backup.
- An agent's file shows the right figures, and a scanned document opens.
- « Paie › Périodes » shows the last closed month. A month closed after the backup must be closed again, and compared with the
  payslips already sent.

Tell the users the day and time SyRH went back to: what they entered since must be entered again. Then make a backup:
`python manage.py sauvegarder`.

## The quarterly test

`essayer_restauration` does steps 3 and 4 by itself in a database of its own, checks, and removes it. Once a year, do the whole
page by hand on another machine, from the copy of the other site, and write down how long it took.
