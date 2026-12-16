"""Bank accounts through the circuit (bank transfer D1 to D7, specs/2026-12-16-bank-transfer)."""

from datetime import date, timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, connection, transaction
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.accounts.roles import GROUPS
from apps.agents import comptes
from apps.agents.models import (
    COMPTE_FIGE,
    EN_VALIDATION_MSG,
    NUMERO_HELP,
    NUMERO_PRIS,
    Agent,
    CompteBancaire,
)
from apps.audit.models import EntreeAudit
from apps.referentiels.models import Banque
from apps.validations import services
from apps.validations.models import Operation
from apps.validations.models import StatutOperation as S

from .test_bulletins import BulletinsBase
from .test_prestation import D2015

MOTIF = "Le numéro ne correspond pas au relevé d'identité."
EFFET = date(2026, 1, 1)
URL = "/api/paie/comptes/"


class ComptesBase(BulletinsBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.bcf = Banque.objects.create(code="BCF", nom="Banque du Fleuve", date_ouverture=D2015)
        cls.bik = Banque.objects.create(code="BIK", nom="Banque de Kinshasa", date_ouverture=D2015)

    def saisir(self, agent, numero="00100 0000001", banque=None, jour=EFFET, auteur=None):
        valeurs = {"banque": banque or self.bcf, "numero": numero, "date_effet": jour}
        return comptes.saisir(agent, valeurs, auteur or self.agent_rem)

    def valide(self, agent, numero="00100 0000001", banque=None, jour=EFFET):
        compte = self.saisir(agent, numero, banque, jour)
        services.valider(compte.operation, self.chef_rem)
        return CompteBancaire.objects.get(pk=compte.pk)

    def rejete(self, agent, *args, **extra):
        compte = self.saisir(agent, *args, **extra)
        services.rejeter(compte.operation, self.chef_rem, MOTIF)
        return CompteBancaire.objects.get(pk=compte.pk)

    @staticmethod
    def actuel(agent, jour=None):
        return Agent.objects.get(pk=agent.pk).compte_bancaire_au(jour or timezone.localdate())


class CircuitTests(ComptesBase):
    def test_b2_counts_once_validated_by_someone_else(self):
        agent = self.engager()
        compte = self.saisir(agent)
        self.assertEqual(compte.operation.statut, S.SOUMISE)
        self.assertFalse(compte.operation.approbation_requise)
        self.assertIsNone(self.actuel(agent))
        with self.assertRaises(PermissionDenied):
            services.valider(compte.operation, self.agent_rem)
        services.valider(compte.operation, self.chef_rem)
        self.assertEqual(self.actuel(agent), compte)

    def test_b2_the_chef_s_own_entry_goes_to_the_directeur(self):
        agent = self.engager()
        compte = self.saisir(agent, auteur=self.chef_rem)
        with self.assertRaises(PermissionDenied):
            services.valider(compte.operation, self.agent_rem)
        services.valider(compte.operation, self.directeur)
        self.assertEqual(self.actuel(agent), compte)

    def test_b3_a_waiting_then_a_validated_account_takes_no_change(self):
        compte = self.saisir(self.engager())
        compte.numero = "00100 0000009"
        with self.assertRaisesMessage(ValidationError, EN_VALIDATION_MSG):
            compte.save()
        services.valider(compte.operation, self.chef_rem)
        compte = CompteBancaire.objects.get(pk=compte.pk)
        compte.numero = "00100 0000009"
        with self.assertRaisesMessage(ValidationError, COMPTE_FIGE):
            compte.save()
        for faire in (lambda: comptes.corriger(compte, {}, self.agent_rem),
                      lambda: comptes.retirer(compte, self.agent_rem)):  # fmt: skip
            with self.assertRaisesMessage(ValidationError, comptes.PAS_REJETE):
                faire()

    def test_b4_a_rejected_entry_is_corrected_and_submitted_again(self):
        agent = self.engager()
        compte = self.rejete(agent)
        corrige = comptes.corriger(compte, {"numero": "00100 0000002"}, self.agent_rem)
        self.assertEqual((corrige.numero, corrige.operation.statut), ("00100 0000002", S.SOUMISE))
        services.valider(corrige.operation, self.chef_rem)
        self.assertEqual(self.actuel(agent).numero, "00100 0000002")

    def test_b4_who_corrects_cannot_validate(self):
        compte = self.rejete(self.engager())
        corrige = comptes.corriger(compte, {"numero": "00100 0000002"}, self.chef_rem)
        self.assertEqual(Operation.objects.get(pk=corrige.operation_id).auteur, self.chef_rem)
        with self.assertRaises(PermissionDenied):
            services.valider(corrige.operation, self.chef_rem)
        services.valider(corrige.operation, self.directeur)

    def test_b4_a_withdrawn_entry_frees_its_number_and_its_date(self):
        ann, ben = self.engager(), self.engager()
        compte = self.rejete(ann)
        with self.assertRaisesMessage(ValidationError, NUMERO_PRIS):
            self.saisir(ben)
        comptes.retirer(compte, self.agent_rem)
        self.valide(ben)
        self.saisir(ann, "00100 0000002")  # the same date
        self.assertIsNone(self.actuel(ann))
        with self.assertRaisesMessage(ValidationError, comptes.PAS_REJETE):
            comptes.retirer(CompteBancaire.objects.get(pk=compte.pk), self.agent_rem)
        with self.assertRaisesMessage(ValidationError, "retirée"):
            services.soumettre(compte.operation, self.agent_rem)

    def test_b5_one_open_entry_per_agent(self):
        agent = self.engager()
        compte = self.saisir(agent)
        with self.assertRaisesMessage(ValidationError, comptes.SAISIE_OUVERTE[True]):
            self.saisir(agent, "00100 0000002", jour=date(2026, 2, 1))
        services.rejeter(compte.operation, self.chef_rem, MOTIF)
        with self.assertRaisesMessage(ValidationError, comptes.SAISIE_OUVERTE[False]):
            self.saisir(agent, "00100 0000002", jour=date(2026, 2, 1))
        self.assertEqual(Operation.objects.filter(agent=agent).count(), 1)

    def test_a_refused_entry_leaves_no_operation(self):
        agent = self.engager()
        with self.assertRaises(ValidationError):
            self.saisir(agent, "12")
        self.assertFalse(Operation.objects.filter(agent=agent).exists())

    def test_the_database_keeps_one_active_row_per_date(self):
        compte = self.valide(self.engager())
        with self.assertRaises(IntegrityError), transaction.atomic():
            CompteBancaire._base_manager.bulk_create([CompteBancaire(
                agent=compte.agent, banque=self.bik, numero="77777", date_effet=compte.date_effet
            )])  # fmt: skip


class ApiTests(ComptesBase):
    def ligne(self, agent, client=None):
        reponse = (client or self.api(self.agent_rem)).get(URL)
        self.assertEqual(reponse.status_code, 200)
        return next((li for li in reponse.data["agents"] if li["agent"] == agent.pk), None)

    def test_lists_the_agents_with_their_account(self):
        agent, sans = self.engager(), self.engager()
        demain = timezone.localdate() + timedelta(days=1)
        self.valide(agent)
        self.valide(agent, "22222", self.bik, demain)
        self.rejete(agent, "33333", self.bik, demain + timedelta(days=1))
        ligne = self.ligne(agent)
        self.assertEqual(ligne["compte"]["numero"], "00100 0000001")
        self.assertEqual((ligne["a_venir"]["numero"], ligne["a_venir"]["banque_code"]),
                         ("22222", "BIK"))  # fmt: skip
        self.assertEqual(
            (ligne["saisie"]["numero"], ligne["saisie"]["statut"], ligne["saisie"]["motif"]),
            ("33333", "rejetee", MOTIF),
        )
        ligne = self.ligne(sans)
        self.assertEqual((ligne["compte"], ligne["a_venir"], ligne["saisie"]), (None, None, None))
        self.assertIsNone(self.ligne(self.agent("Sans contrat")))

    def test_enters_corrects_and_withdraws(self):
        agent, client = self.engager(), self.api(self.agent_rem)
        valeurs = {"agent": agent.pk, "banque": self.bcf.pk, "numero": " ab-123 ",
                   "date_effet": "2026-01-01"}  # fmt: skip
        reponse = client.post(URL, valeurs, format="json")
        self.assertEqual((reponse.status_code, reponse.data["statut"]), (201, "soumise"))
        compte = CompteBancaire.objects.get(pk=reponse.data["id"])
        self.assertEqual((compte.numero, compte.cree_par), ("AB-123", self.agent_rem))
        detail = f"{URL}{compte.pk}/"
        self.assertEqual(client.patch(detail, {"numero": "AB-124"}).status_code, 400)
        services.rejeter(compte.operation, self.chef_rem, MOTIF)
        self.assertEqual(client.patch(detail, {"numero": "AB-124"}).status_code, 200)
        compte.refresh_from_db()
        self.assertEqual(compte.numero, "AB-124")
        services.rejeter(compte.operation, self.chef_rem, MOTIF)
        self.assertEqual(client.post(f"{detail}retirer/").status_code, 204)
        self.assertIsNone(self.ligne(agent)["saisie"])

    def test_refusals_show_next_to_their_field(self):
        agent, client = self.engager(), self.api(self.agent_rem)
        self.valide(self.engager())
        valeurs = {"agent": agent.pk, "banque": self.bcf.pk, "numero": "00100 0000001",
                   "date_effet": "2026-01-01"}  # fmt: skip
        for changement, attendu in (
            ({}, {"numero": [NUMERO_PRIS]}),
            ({"numero": "12"}, {"numero": [NUMERO_HELP]}),
            ({"banque": None}, {"banque": ["Choisissez une banque."]}),
        ):
            with self.subTest(attendu):
                reponse = client.post(URL, {**valeurs, **changement}, format="json")
                self.assertEqual((reponse.status_code, reponse.data), (400, attendu))

    def test_p1_p3_access(self):
        agent = self.engager()
        valeurs = {"agent": agent.pk, "banque": self.bcf.pk, "numero": "55555",
                   "date_effet": "2026-01-01"}  # fmt: skip
        rejete = self.rejete(self.engager())
        for groupe in GROUPS:
            with self.subTest(groupe):
                client = self.api(self.compte(groupe))
                lit = groupe in (
                    "Rémunération", "Chef de service — Rémunération", "Direction RH"
                )  # fmt: skip
                self.assertEqual(client.get(URL).status_code, 200 if lit else 403)
                if not lit or groupe == "Direction RH":
                    for reponse in (
                        client.post(URL, valeurs, format="json"),
                        client.patch(f"{URL}{rejete.pk}/", {"numero": "66666"}),
                        client.post(f"{URL}{rejete.pk}/retirer/"),
                    ):
                        self.assertEqual(reponse.status_code, 403)
        self.assertEqual(self.api().get(URL).status_code, 401)

    def test_b11_the_number_of_queries_is_fixed(self):
        client = self.api(self.agent_rem)

        def mesurer():
            with CaptureQueriesContext(
                connection,
            ) as ctx:
                self.assertEqual(client.get(URL).status_code, 200)
            return len(ctx)

        self.valide(self.engager(), "80000")
        self.rejete(self.engager(), "81000")
        mesurer()  # reads the rights of the profile, once
        avant = mesurer()
        for n in range(9):
            self.valide(self.engager(), f"9000{n}")
            self.rejete(self.engager(), f"9100{n}")
        self.assertEqual(mesurer(), avant)


class ValidationsTests(ComptesBase):
    LISTE = "/api/validations/"

    def test_s3_the_validator_sees_both_accounts(self):
        agent = self.engager()
        self.valide(agent)
        self.saisir(agent, "22222", self.bik, date(2026, 6, 1))
        (ligne,) = self.api(self.chef_rem).get(self.LISTE).data
        self.assertEqual((ligne["compte"]["numero"], ligne["compte"]["banque_code"]),
                         ("22222", "BIK"))  # fmt: skip
        self.assertEqual(ligne["compte"]["remplace"]["numero"], "00100 0000001")
        self.assertFalse(ligne["peut_soumettre"])

    def test_p4_no_account_without_pay(self):
        compte = self.saisir(self.engager())
        reponse = self.api(self.attache).get(f"{self.LISTE}{compte.operation_id}/")
        self.assertEqual((reponse.status_code, reponse.data["compte"]), (200, None))
        self.assertNotIn("00100 0000001", reponse.content.decode())

    def test_a_rejected_account_is_not_submitted_from_there(self):
        self.rejete(self.engager())
        (ligne,) = self.api(self.agent_rem).get(f"{self.LISTE}?boite=mes_saisies").data
        self.assertFalse(ligne["peut_soumettre"])

    def test_p5_audited_under_paie(self):
        compte = self.rejete(self.engager())
        comptes.retirer(compte, self.agent_rem)
        entrees = EntreeAudit.objects.filter(table__model="comptebancaire", objet_id=compte.pk)
        self.assertEqual(
            set(entrees.values_list("action", "module", "auteur")),
            {("creation", "paie", self.agent_rem.pk), ("modification", "paie", self.agent_rem.pk)},
        )
