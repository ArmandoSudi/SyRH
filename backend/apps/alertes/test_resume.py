"""The daily email digest. See specs/2026-12-04-notifications (D8 to D14; validation M1 to M4)."""

from datetime import date, timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core import mail
from django.core.mail.backends.locmem import EmailBackend
from django.core.management import call_command
from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext

from apps.agents.models import Enfant, Sortie
from apps.agents.test_conjoint import agent
from apps.agents.test_enfant import enfant
from apps.referentiels.models import MotifSortie, TypeDocument

from . import moteur, registre
from .models import Alerte, EnvoiResume, EtatExecution, ExecutionAlertes
from .resume import envoyer, preparer
from .tasks import calculer_alertes
from .test_api import TODAY, Base, ne_pour

User = get_user_model()


class Capricieux(EmailBackend):
    """Refuses the addresses that contain « refuse », like a server rejecting a mailbox."""

    def send_messages(self, messages):
        for message in messages:
            if any("refuse" in to for to in message.to):
                raise OSError("Boîte inconnue")
        return super().send_messages(messages)


class Injoignable(EmailBackend):
    def open(self):
        raise OSError("Connexion refusée")


def destinataires() -> dict[str, mail.EmailMessage]:
    return {message.to[0]: message for message in mail.outbox}


class ResumeBase(Base):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.calcul = ExecutionAlertes.objects.get()
        for user in (cls.personnel, cls.direction, cls.remuneration, cls.auditeur, cls.admin):
            user.email = f"{user.username}@arptc.example"
            user.save(update_fields=["email"])

    def setUp(self):
        self.calcul.refresh_from_db()


class DestinatairesTests(ResumeBase):
    """M1: the right recipients, only their types, nothing without a reason to send."""

    def test_each_recipient_gets_the_alerts_of_their_types(self):
        self.assertEqual(envoyer(self.calcul), {"resumes_envoyes": 3, "erreurs_envoi": 0})
        sent = destinataires()
        self.assertEqual(
            set(sent),
            {"personnel@arptc.example", "direction@arptc.example", "remuneration@arptc.example"},
        )
        self.assertIn("Enfant : Paul", sent["personnel@arptc.example"].body)
        self.assertNotIn("Autre échéance", sent["personnel@arptc.example"].body)
        self.assertIn("Autre échéance", sent["remuneration@arptc.example"].body)
        self.assertNotIn("Enfant", sent["remuneration@arptc.example"].body)

    def test_no_email_without_address_inactive_or_opted_out(self):
        User.objects.filter(pk=self.personnel.pk).update(email="")
        User.objects.filter(pk=self.direction.pk).update(is_active=False)
        User.objects.filter(pk=self.remuneration.pk).update(resume_quotidien=False)
        self.assertEqual(envoyer(self.calcul)["resumes_envoyes"], 0)
        self.assertEqual(mail.outbox, [])

    def test_no_email_for_an_exited_agent_s_account(self):
        dec = TypeDocument.objects.create(code="DEC", nom="Décision", date_ouverture=date(2000, 1,
                                          1))  # fmt: skip
        motif = MotifSortie.objects.create(code="DEM", nom="Démission", type_document=dec,
                                           date_ouverture=date(2000, 1, 1))  # fmt: skip
        parti = agent("A/9")
        Sortie._base_manager.bulk_create(
            [Sortie(agent=parti, motif=motif, date_sortie=TODAY - timedelta(days=1))]
        )
        User.objects.filter(pk=self.personnel.pk).update(agent=parti)
        envoyer(self.calcul)
        self.assertNotIn("personnel@arptc.example", destinataires())

    def test_a_superuser_gets_every_type(self):
        User.objects.filter(pk=self.auditeur.pk).update(is_superuser=True)
        envoyer(self.calcul)
        body = destinataires()["auditeur@arptc.example"].body
        self.assertIn("Enfant : Paul", body)
        self.assertIn("Autre échéance", body)

    def test_nothing_when_the_run_opened_nothing(self):
        run = moteur.calculer(TODAY)
        self.assertEqual(run.totaux["ouvertes"], 0)
        self.assertEqual(envoyer(run)["resumes_envoyes"], 0)
        self.assertEqual(mail.outbox, [])

    def test_nothing_after_a_failed_or_skipped_run(self):
        for etat in (EtatExecution.ECHOUEE, EtatExecution.IGNOREE, EtatExecution.EN_COURS):
            self.calcul.etat = etat
            self.assertEqual(preparer(self.calcul), [])
        self.assertEqual(mail.outbox, [])

    def test_the_task_sends_after_a_successful_run(self):
        Enfant._base_manager.bulk_create(
            [enfant(self.parent, prenom="Nouveau", date_naissance=ne_pour(10))]
        )
        result = calculer_alertes.enqueue().return_value
        self.assertEqual(result["resumes_envoyes"], 2)
        self.assertEqual(
            set(destinataires()), {"personnel@arptc.example", "direction@arptc.example"}
        )
        self.assertIn("Enfant : Nouveau", mail.outbox[0].body)
        self.assertNotIn("Enfant : Paul", mail.outbox[0].body)

    def test_the_task_sends_nothing_after_a_failed_run(self):
        def panne(contexte):
            raise RuntimeError("panne")

        Enfant._base_manager.bulk_create(
            [enfant(self.parent, prenom="Nouveau", date_naissance=ne_pour(10))]
        )
        with registre.temporaire("TEST", panne):
            result = calculer_alertes.enqueue()
        self.assertEqual(result.status.name, "FAILED")
        self.assertEqual(mail.outbox, [])


class UneFoisTests(ResumeBase):
    """M2: sent once; a retry skips those sent; a failed send is kept on the run."""

    def test_a_second_send_sends_nothing(self):
        envoyer(self.calcul)
        mail.outbox.clear()
        self.assertEqual(envoyer(self.calcul)["resumes_envoyes"], 0)
        self.assertEqual(mail.outbox, [])
        self.assertEqual(EnvoiResume.objects.filter(execution=self.calcul).count(), 3)

    @override_settings(MAILERS={"default": {"BACKEND": "apps.alertes.test_resume.Capricieux"}})
    def test_a_failed_send_is_recorded_and_the_others_go(self):
        User.objects.filter(pk=self.direction.pk).update(email="refuse@arptc.example")
        alertes = Alerte.objects.count()
        with self.assertLogs("apps.alertes.resume", "ERROR"):
            bilan = envoyer(self.calcul)
        self.assertEqual(bilan, {"resumes_envoyes": 2, "erreurs_envoi": 1})
        self.calcul.refresh_from_db()
        self.assertEqual(self.calcul.erreurs_envoi, ["direction : Boîte inconnue"])
        self.assertEqual(Alerte.objects.count(), alertes)
        self.assertEqual(self.calcul.etat, EtatExecution.REUSSIE)

        User.objects.filter(pk=self.direction.pk).update(email="direction@arptc.example")
        mail.outbox.clear()
        self.assertEqual(envoyer(self.calcul), {"resumes_envoyes": 1, "erreurs_envoi": 0})
        self.assertEqual(list(destinataires()), ["direction@arptc.example"])
        self.calcul.refresh_from_db()
        self.assertEqual(self.calcul.erreurs_envoi, [])

    @override_settings(MAILERS={"default": {"BACKEND": "apps.alertes.test_resume.Injoignable"}})
    def test_an_unreachable_server_is_recorded_without_raising(self):
        with self.assertLogs("apps.alertes.resume", "ERROR"):
            bilan = envoyer(self.calcul)
        self.assertEqual(bilan, {"resumes_envoyes": 0, "erreurs_envoi": 1})
        self.calcul.refresh_from_db()
        self.assertEqual(self.calcul.erreurs_envoi, ["Envoi impossible : Connexion refusée"])
        self.assertFalse(EnvoiResume.objects.exists())

    def test_the_retry_command(self):
        out = StringIO()
        call_command("envoyer_resume", stdout=out)
        self.assertIn("3 résumé(s) envoyé(s), 0 erreur(s)", out.getvalue())
        out = StringIO()
        call_command("envoyer_resume", execution=self.calcul.pk, stdout=out)
        self.assertIn("0 résumé(s) envoyé(s)", out.getvalue())
        with self.assertRaisesMessage(Exception, "Aucun calcul réussi n° 999999."):
            call_command("envoyer_resume", execution=999999)


class ContenuTests(ResumeBase):
    """M3: French subject and body, grouped by type, the link from SYRH_URL, text and HTML."""

    @override_settings(SYRH_URL="https://syrh.arptc.example/")
    def test_french_content_grouped_by_type(self):
        self.personnel.groups.add(Group.objects.get(name="Rémunération"))
        envoyer(self.calcul)
        message = destinataires()["personnel@arptc.example"]
        self.assertEqual(message.subject, f"SyRH — 4 nouvelle(s) alerte(s) du {TODAY:%d/%m/%Y}")
        body = message.body
        self.assertIn("Bonjour personnel,", body)
        self.assertLess(body.index("Autre échéance (1)"), body.index("Enfant atteignant"))
        self.assertIn("limite d'âge (3)", body)
        paul = TODAY + timedelta(days=20)
        self.assertIn(
            f"- Échéance le {paul:%d/%m/%Y} (dans 20 jours, alerte à 30 j) : A/1 Agent — "
            "Enfant : Paul",
            body,
        )
        self.assertIn("Toutes vos alertes : https://syrh.arptc.example/alertes", body)
        self.assertIn("Mes préférences", body)
        html, kind = message.alternatives[0]
        self.assertEqual(kind, "text/html")
        self.assertIn('<a href="https://syrh.arptc.example/alertes">', html)
        self.assertIn("Enfant : Paul", html)
        self.assertIn("alerte à 30 j", html)

    def test_lead_time_words(self):
        from .resume import en_mots

        self.assertEqual([en_mots(0), en_mots(1), en_mots(5)],
                         ["aujourd'hui", "demain", "dans 5 jours"])  # fmt: skip


class CoutTests(ResumeBase):
    """M4: building the digests costs the same for 10 and 200 recipients."""

    def recipients(self, n: int, start: int):
        groupe = Group.objects.get(name="Direction RH")
        users = User.objects.bulk_create(
            [User(username=f"u{i}", email=f"u{i}@arptc.example") for i in range(start, start + n)]
        )
        User.groups.through.objects.bulk_create(
            [User.groups.through(user=u, group=groupe) for u in users]
        )

    def count(self) -> int:
        with CaptureQueriesContext(connection) as context:
            resumes = preparer(self.calcul)
        self.assertTrue(resumes)
        return len(context.captured_queries)

    def test_fixed_query_count(self):
        self.recipients(10, 0)
        self.count()  # fills the content types' cache
        ten = self.count()
        self.recipients(190, 10)
        self.assertEqual(self.count(), ten)
        self.assertEqual(len(preparer(self.calcul)), 203)
