"""The payslips of an approved month by email (payslips by email D6 to D17; validation K4 to K9,
A5 to A9)."""

import io
import socket
from datetime import date
from io import StringIO
from unittest import mock

from django.core import mail
from django.core.management import CommandError, call_command
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from pypdf import PdfReader

from apps.agents.models import Coordonnees, Sortie
from apps.audit.models import EntreeAudit
from apps.core import messagerie
from apps.core.models import ParametresMessagerie
from apps.core.smtp_essai import ServeurEssai
from apps.referentiels.models import MotifSortie

from . import envois, impression
from .models import EnvoiBulletin, IssueEnvoi, LotEnvoi, StatutLot
from .test_bulletins import BulletinsBase
from .test_periodes import message
from .test_prestation import D2015
from .testing import pages

SYRH = {
    "default": {
        "BACKEND": "apps.core.messagerie.Backend",
        "OPTIONS": {"repli": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}},
    }
}
SECRET = "mot-de-passe-du-serveur"
URL = "/api/paie/periodes/{}/envois/"


@override_settings(MAILERS=SYRH, DEFAULT_FROM_EMAIL="SyRH <syrh@localhost>")
class EnvoisBase(BulletinsBase):
    """November approved, five payslips: A and B have an address, C none, D died, E left."""

    def setUp(self):
        super().setUp()
        self.a, self.b, self.c, self.d, self.e = (self.engager() for _ in range(5))
        for agent, nom in ((self.a, "a"), (self.b, "b"), (self.d, "d"), (self.e, "e")):
            self.adresse(agent, f"{nom}@arptc.example")
        self.approuver(self.soumettre())
        self.periode = self.lire()
        motif = MotifSortie.objects.create(
            code="TDCD", nom="Décès", deces=True, type_document=self.dec, date_ouverture=D2015
        )
        Sortie.objects.create(agent=self.d, motif=motif, date_sortie=date(2026, 12, 3))
        self.sortir(self.e, date(2026, 12, 5))

    def lire(self):
        return type(self.periode).objects.get(pk=self.periode.pk)

    def adresse(self, agent, courriel):
        Coordonnees.objects.update_or_create(
            agent=agent,
            defaults={"adresse": "Av. 1", "ville": "Kinshasa", "telephone": "0810000000",
                      "courriel": courriel},
        )  # fmt: skip

    def envoyer(self, auteur=None):
        with self.captureOnCommitCallbacks(execute=True):
            return envois.lancer(self.lire(), auteur or self.agent_rem)

    def issues(self) -> dict:
        """The outcomes of the five; the staff of the fixture has no address."""
        cinq = [x.pk for x in (self.a, self.b, self.c, self.d, self.e)]
        envois_ = EnvoiBulletin.objects.select_related("bulletin")
        return {e.bulletin.agent_id: e.issue for e in envois_.filter(bulletin__agent__in=cinq)}

    def autres(self) -> int:
        """The payslips of the fixture's staff, without an address."""
        return self.periode.cloture.bulletins.count() - 5

    def serveur_enregistre(self, serveur):
        ParametresMessagerie.objects.create(
            pk=1, hote="127.0.0.1", port=serveur.port, securite="aucune",
            utilisateur="paie", mot_de_passe_chiffre=messagerie.chiffrer(SECRET),
            expediteur_adresse="paie@arptc.example", expediteur_nom="ARPTC Paie",
        )  # fmt: skip


class CasTests(EnvoisBase):
    def test_k4_a5_le_mois_envoye(self):
        lot = self.envoyer()
        self.assertEqual(
            sorted(m.to[0] for m in mail.outbox),
            ["a@arptc.example", "b@arptc.example", "e@arptc.example"],
        )
        a, b, c, d, e = (x.pk for x in (self.a, self.b, self.c, self.d, self.e))
        self.assertEqual(
            self.issues(),
            {a: "envoye", b: "envoye", c: "sans_adresse", d: "decede", e: "envoye"},
        )
        lot.refresh_from_db()
        self.assertEqual(
            (lot.statut, lot.envoyes, lot.sans_adresse, lot.decedes, lot.echecs),
            (StatutLot.TERMINE, 3, 1 + self.autres(), 1, 0),
        )
        courriel = next(m for m in mail.outbox if m.to == ["a@arptc.example"])
        self.assertEqual(courriel.subject, "Bulletin de paie — novembre 2026")
        self.assertIn(self.bulletin(self.a).nom, courriel.body)
        self.assertNotRegex(courriel.body, r"\d+,\d\d|USD")  # no amount (D7)
        ((nom, contenu, genre),) = courriel.attachments
        attendu = impression.imprimer(self.periode, self.a.pk)
        self.assertEqual((nom, genre), (attendu.nom, "application/pdf"))
        self.assertEqual(pages(contenu), pages(attendu.contenu))
        self.assertEqual(len(PdfReader(io.BytesIO(contenu)).pages), 1)

    def test_k5_rien_deux_fois(self):
        self.envoyer()
        avant = self.issues()
        self.envoyer()
        self.assertEqual(len(mail.outbox), 3)
        self.assertEqual(self.issues(), avant)

    def test_k6_une_adresse_ajoutee(self):
        self.envoyer()
        self.adresse(self.c, "c@arptc.example")
        mail.outbox.clear()
        lot = self.envoyer()
        self.assertEqual([m.to for m in mail.outbox], [["c@arptc.example"]])
        self.assertEqual(self.issues()[self.c.pk], IssueEnvoi.ENVOYE)
        lot.refresh_from_db()
        self.assertEqual((lot.envoyes, lot.decedes), (1, 1))
        self.assertEqual(EnvoiBulletin.objects.get(bulletin__agent=self.c).tentatives, 2)

    def test_tout_est_deja_envoye(self):
        self.envoyer()
        for envoi in EnvoiBulletin.objects.exclude(issue=IssueEnvoi.ENVOYE):
            envoi.issue = IssueEnvoi.ENVOYE
            envoi.save()
        self.assertEqual(
            message(lambda: envois.lancer(self.lire(), self.agent_rem)), envois.RIEN_A_ENVOYER
        )

    def test_k7_un_destinataire_refuse(self):
        with ServeurEssai("paie", SECRET, refuses={"b@arptc.example"}) as serveur:
            self.serveur_enregistre(serveur)
            self.envoyer()
            self.assertEqual(
                sorted(r.destinataires[0] for r in serveur.recus),
                ["a@arptc.example", "e@arptc.example"],
            )
            self.assertEqual(serveur.recus[0].message["From"], "ARPTC Paie <paie@arptc.example>")
            envoi = EnvoiBulletin.objects.get(bulletin__agent=self.b)
            self.assertEqual(envoi.issue, IssueEnvoi.ECHEC)
            self.assertIn("destinataire", envoi.erreur)
            serveur.etat.refuses.clear()
            self.envoyer()
            self.assertEqual(serveur.recus[-1].destinataires, ["b@arptc.example"])
            self.assertEqual(len(serveur.recus), 3)
        self.assertEqual(self.issues()[self.b.pk], IssueEnvoi.ENVOYE)

    def test_k8_serveur_injoignable(self):
        with ServeurEssai("paie", SECRET) as serveur:
            port = serveur.port
        ParametresMessagerie.objects.create(
            pk=1, hote="127.0.0.1", port=port, securite="aucune",
            expediteur_adresse="paie@arptc.example",
        )  # fmt: skip
        lot = self.envoyer()
        envoyes = EnvoiBulletin.objects.filter(issue=IssueEnvoi.ECHEC)
        self.assertEqual(envoyes.count(), 3)
        self.assertTrue(all("injoignable" in e.erreur for e in envoyes))
        lot.refresh_from_db()
        self.assertEqual((lot.statut, lot.echecs, lot.envoyes), (StatutLot.TERMINE, 3, 0))
        with ServeurEssai("paie", SECRET, port=port) as serveur:
            ParametresMessagerie.objects.filter(pk=1).first().delete()
            self.serveur_enregistre(serveur)
            self.envoyer()
            self.assertEqual(len(serveur.recus), 3)

    def test_k8_mauvais_mot_de_passe(self):
        with ServeurEssai("paie", "autre") as serveur:
            self.serveur_enregistre(serveur)
            self.envoyer()
        erreurs = set(
            EnvoiBulletin.objects.filter(issue=IssueEnvoi.ECHEC).values_list("erreur", flat=True)
        )
        self.assertEqual(len(erreurs), 1)
        (erreur,) = erreurs
        self.assertIn("refuse le compte", erreur)
        self.assertNotIn(SECRET, erreur)

    def test_k9_un_mois_non_approuve(self):
        cloture = self.soumettre(self.demarrer(date(2026, 12, 1)))
        self.assertEqual(
            message(lambda: envois.lancer(cloture.periode, self.agent_rem)), envois.PAS_APPROUVE
        )
        self.assertFalse(LotEnvoi.objects.filter(periode=cloture.periode).exists())

    def test_a6_jamais_deux_fois_en_meme_temps(self):
        lot = LotEnvoi.objects.create(periode=self.periode)
        self.assertEqual(
            message(lambda: envois.lancer(self.lire(), self.agent_rem)), envois.DEJA_EN_COURS
        )
        # A sending left « en attente » for hours was cut short: it blocks nothing.
        LotEnvoi.objects.filter(pk=lot.pk).update_audited(None, statut=StatutLot.EN_COURS)
        with connection.cursor() as cursor:
            cursor.execute("UPDATE paie_lotenvoi SET date_creation = now() - interval '3 hours'")
        self.envoyer()
        lot.refresh_from_db()
        self.assertEqual((lot.statut, lot.erreur), (StatutLot.TERMINE, envois.INTERROMPU))
        self.assertEqual(len(mail.outbox), 3)

    def test_a6_lance_une_tache_au_commit(self):
        with self.captureOnCommitCallbacks(execute=False) as rappels:
            lot = envois.lancer(self.lire(), self.agent_rem)
        self.assertEqual(len(rappels), 1)
        self.assertEqual(lot.statut, StatutLot.EN_ATTENTE)
        self.assertEqual(mail.outbox, [])

    def test_a8_le_journal_d_audit(self):
        self.envoyer()
        entrees = EntreeAudit.objects.filter(module="paie", table__model="lotenvoi")
        self.assertGreaterEqual(entrees.count(), 2)
        derniere = {c["champ"]: c["apres"] for c in entrees.order_by("pk").last().changements}
        self.assertEqual(derniere["envoyes"], 3)
        self.assertFalse(EntreeAudit.objects.filter(table__model="envoibulletin").exists())


class RapportTests(EnvoisBase):
    def test_a7_les_issues_sans_adresse(self):
        client = self.api(self.compte("Rémunération"))
        avant = client.get(URL.format(self.periode.pk)).json()
        n = self.autres()
        self.assertEqual(avant["previsions"], {"partiront": 3, "sans_adresse": 1 + n, "decedes": 1})
        self.assertEqual(avant["totaux"]["a_envoyer"], 5 + n)
        with self.captureOnCommitCallbacks(execute=True):
            reponse = client.post(URL.format(self.periode.pk))
        self.assertEqual(reponse.status_code, 202)
        corps = client.get(URL.format(self.periode.pk)).json()
        self.assertEqual(
            corps["totaux"],
            {"a_envoyer": 0, "envoye": 3, "sans_adresse": 1 + n, "decede": 1, "echec": 0},
        )
        self.assertEqual(corps["lot"]["envoyes"], 3)
        self.assertFalse(corps["en_cours"])
        self.assertEqual(
            {li["issue_libelle"] for li in corps["agents"]}, {"Envoyé", "Sans adresse", "Décédé"}
        )
        lecteurs = [client] + [
            self.api(self.compte(g)) for g in ("Chef de service — Rémunération", "Direction RH")
        ]
        for lecteur in lecteurs:
            self.assertNotIn(b"@arptc.example", lecteur.get(URL.format(self.periode.pk)).content)

    def test_un_mois_non_approuve(self):
        cloture = self.soumettre(self.demarrer(date(2026, 12, 1)))
        corps = self.api(self.compte("Rémunération")).get(URL.format(cloture.periode_id)).json()
        self.assertEqual(corps, {"envoyable": False, "blocage": envois.PAS_APPROUVE})

    def test_acces(self):
        url = URL.format(self.periode.pk)
        for groupe, lire, envoyer in (
            ("Rémunération", 200, 202),
            ("Chef de service — Rémunération", 200, 202),
            ("Direction RH", 200, 403),
            ("Auditeur", 403, 403),
            ("Administrateur système", 403, 403),
        ):
            client = self.api(self.compte(groupe))
            with self.subTest(groupe):
                self.assertEqual(client.get(url).status_code, lire)
                with self.captureOnCommitCallbacks(execute=True):
                    self.assertEqual(client.post(url).status_code, envoyer)
        self.assertIn(self.api().get(url).status_code, (401, 403))

    def test_a9_le_meme_nombre_de_requetes(self):
        def mesurer():
            mail.outbox.clear()
            with CaptureQueriesContext(connection) as rapport:
                envois.rapport(self.lire())
            with CaptureQueriesContext(connection) as envoi:
                self.envoyer()
            return len(rapport), len(envoi), len(mail.outbox)

        mesurer()  # the caches warm up
        for agent in (self.a, self.b):
            EnvoiBulletin.objects.get(bulletin__agent=agent).delete()
        deux = mesurer()
        EnvoiBulletin.objects.get(bulletin__agent=self.a).delete()
        un = mesurer()
        self.assertEqual((deux[2], un[2]), (2, 1))
        self.assertEqual(deux[:2], un[:2])


@override_settings(MAILERS=SYRH, DEBUG=True)
class DemoTests(TestCase):
    """Plan 4.1."""

    def lancer(self, commande="create_demo_envois", **options) -> str:
        out = StringIO()
        call_command(commande, stdout=out, **options)
        return out.getvalue()

    def test_loaded_once(self):
        # A free port: the demo's own may be taken by serveur_smtp_essai.
        with socket.socket() as libre:
            libre.bind(("127.0.0.1", 0))
            port = libre.getsockname()[1]
        patch = mock.patch("apps.paie.management.commands.create_demo_envois.DEMO_PORT", port)
        patch.start()
        self.addCleanup(patch.stop)
        with override_settings(DEBUG=False), self.assertRaises(CommandError):
            self.lancer()
        with self.assertRaisesMessage(CommandError, "Lancez d'abord"):
            self.lancer()
        self.lancer("create_demo_users", password="demo-test")
        self.lancer("create_demo_agents")
        self.lancer("create_demo_periodes")
        sortie = self.lancer()
        self.assertIn("1 paramètres de messagerie", sortie)
        self.assertRegex(sortie, r"[1-9]\d* bulletins envoyés, 1 échec, \d+ sans adresse")
        p = ParametresMessagerie.objects.get()
        self.assertEqual((p.hote, p.port), ("127.0.0.1", port))
        self.assertEqual(EnvoiBulletin.objects.filter(issue=IssueEnvoi.ECHEC).count(), 1)
        traces = EntreeAudit.objects.count()
        self.assertIn("0 paramètres de messagerie, aucun envoi", self.lancer())
        self.assertEqual(EntreeAudit.objects.count(), traces)
