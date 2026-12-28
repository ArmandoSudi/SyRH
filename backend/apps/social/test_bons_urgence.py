"""The emergency's voucher and its circuit. The cases K and the criteria A are those of
specs/2026-12-23-care-vouchers/validation.md."""

from collections import Counter
from datetime import date
from io import StringIO

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.audit.models import EntreeAudit
from apps.referentiels.test_access import member
from apps.validations import services
from apps.validations.models import Operation, RegleApprobation, StatutOperation
from apps.validations.testing import Hierarchie

from . import bons
from .models import (
    BON_FIGE,
    AnnulationBon,
    BonDeSoins,
    Exclusion,
    FactureSoins,
    ImpressionBon,
    TypeSoin,
    UtilisationBon,
)
from .test_bons import JOUR, UN_JOUR, URL, Donnees, au, brut

S = StatutOperation
SOINS = date(2026, 3, 5)
MOTIF = "Malaise dans la nuit"
REJET = "Le motif ne dit pas pourquoi c'était urgent."
VALIDATIONS = "/api/validations/"


class Base(Donnees, Hierarchie):
    """`attache` works at Social and has chef_bureau, who does not open Social, above."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.donnees()
        cls.social = cls.personne("social", cls.bcar, cls.f_atb, "Social")
        cls.collegue = cls.personne("collegue", cls.bcar, cls.f_atb, "Social")

    def setUp(self):
        self.enterContext(au(JOUR))

    def urgence(self, agent=None, dependant=None, auteur=None, **autres):
        valeurs = {"date_soins": SOINS, "motif": MOTIF, "prestataire": self.hdf,
                   "type_soin": self.soin, **autres}  # fmt: skip
        return bons.saisir_urgence(
            auteur or self.social, agent=agent or self.engager(), dependant=dependant, **valeurs
        )

    def corriger(self, bon, auteur=None, **autres):
        valeurs = {"date_soins": SOINS, "motif": "Fracture ouverte", "agent": bon.agent,
                   "dependant": bon.dependant, "prestataire": self.hdf, "type_soin": self.soin,
                   **autres}  # fmt: skip
        return bons.corriger_urgence(bon, auteur or self.social, **valeurs)

    def erreurs(self, faire, *args, **kwargs) -> dict:
        with self.assertRaises(ValidationError) as ctx, transaction.atomic():
            faire(*args, **kwargs)
        if hasattr(ctx.exception, "error_dict"):
            return ctx.exception.message_dict
        return {"": ctx.exception.messages}

    def compte(self, bon) -> bool:
        return BonDeSoins.objects.emis().filter(pk=bon.pk).exists()

    def api(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client


class RegleTests(Base):
    def test_k11_covered_on_the_day_of_the_care(self):
        agent = self.engager()
        self.sortir(agent, date(2026, 3, 7))
        self.assertIn("beneficiaire", self.erreurs(self.emettre, agent))
        bon = self.urgence(agent)
        self.assertEqual((bon.operation.statut, bon.date_fin, bon.date_emission),
                         (S.SOUMISE, SOINS, JOUR))  # fmt: skip

    def test_k12_no_agreement_yet(self):
        accord = self.hdf.conventions.get()
        accord.date_debut = date(2026, 3, 6)
        accord.save()
        erreurs = self.erreurs(self.urgence)
        self.assertIn("aucune convention en vigueur le 05/03/2026", erreurs["prestataire"][0])
        self.assertFalse(Operation.objects.filter(type_operation="bon_urgence").exists())

    def test_the_day_and_the_reason(self):  # A10
        self.assertEqual(set(self.erreurs(self.urgence, date_soins=None, motif="  ")),
                         {"date_soins", "motif"})  # fmt: skip
        self.assertEqual(self.erreurs(self.urgence, date_soins=JOUR + UN_JOUR),
                         {"date_soins": [bons.JOUR_FUTUR]})  # fmt: skip
        self.assertEqual(self.urgence(date_soins=JOUR).date_fin, JOUR)

    def test_the_database_refuses(self):  # A10
        bon = self.urgence()
        base = {f.attname: getattr(bon, f.attname) for f in BonDeSoins._meta.concrete_fields
                if not f.primary_key}  # fmt: skip
        base |= {"rang": 9, "numero": "BS/26/00009",
                 "operation": self.attente("bon_urgence", bon.agent)}  # fmt: skip
        base.pop("operation_id")
        cas = [
            ("bon_urgence_complete", {"motif": " "}),
            ("bon_urgence_complete", {"operation": None}),
            ("bon_urgence_complete", {"urgence": False, "date_fin": JOUR}),
            ("bon_urgence_complete", {"date_soins": None}),
            ("bon_dates_coherentes", {"date_fin": JOUR}),
            ("bon_dates_coherentes", {"date_soins": JOUR + UN_JOUR, "date_fin": JOUR + UN_JOUR}),
        ]
        for contrainte, valeurs in cas:
            with (
                self.subTest(contrainte, **valeurs),
                self.assertRaisesMessage(IntegrityError, contrainte),
                transaction.atomic(),
            ):
                brut(BonDeSoins(**{**base, **valeurs}))


class CircuitTests(Base):
    def test_k13_rejected_corrected_validated(self):  # A14
        bon = self.urgence()
        self.assertFalse(self.compte(bon))
        services.rejeter(bon.operation, self.chef_bureau, REJET)
        self.assertFalse(self.compte(bon))
        corrige = self.corriger(bon)
        self.assertEqual((corrige.pk, corrige.numero, corrige.motif, corrige.operation.statut),
                         (bon.pk, bon.numero, "Fracture ouverte", S.SOUMISE))  # fmt: skip
        self.assertFalse(self.compte(bon))
        services.valider(corrige.operation, self.chef_bureau)
        self.assertTrue(self.compte(bon))
        self.assertTrue(self.compte(self.emettre(self.engager())))

    def test_frozen_but_when_rejected(self):  # A5, D16
        bon = self.urgence()
        self.assertEqual(self.erreurs(self.corriger, bon), {"": [bons.PAS_REJETE]})
        with self.assertRaisesMessage(PermissionError, BON_FIGE):
            bon.save()
        services.rejeter(bon.operation, self.chef_bureau, REJET)
        self.assertEqual(self.erreurs(self.corriger, bon, self.collegue),
                         {"": [bons.AUTEUR_SEUL]})  # fmt: skip
        services.valider(self.corriger(bon).operation, self.chef_bureau)
        self.assertEqual(self.erreurs(self.corriger, bon), {"": [bons.PAS_REJETE]})
        bon.refresh_from_db()
        with self.assertRaisesMessage(PermissionError, BON_FIGE):
            bon.save()

    def test_corrected_to_someone_else(self):  # D16
        bon = self.urgence()
        services.rejeter(bon.operation, self.chef_bureau, REJET)
        autre = self.engager("Ilunga")
        bon = self.corriger(bon, agent=autre, dependant=self.enfant(autre))
        self.assertEqual((bon.agent_nom, bon.beneficiaire_nom, bon.operation.agent),
                         ("Ilunga Jean", "Kabongo Paul", autre))  # fmt: skip

    def test_a_type_closed_since_stays(self):
        bon = self.urgence()
        services.rejeter(bon.operation, self.chef_bureau, REJET)
        for nom in ("Consultation", "Optique"):
            row = TypeSoin.objects.get(nom=nom)
            row.propose = False
            row.save()
        self.assertEqual(set(self.erreurs(self.corriger, bon, type_soin=row)), {"type_soin"})
        ferme = TypeSoin.objects.get(nom="Consultation")
        self.assertEqual(self.corriger(bon, type_soin=ferme).operation.statut, S.SOUMISE)

    def test_who_validates(self):  # A11
        bon = self.urgence()
        for user in (self.social, self.collegue):
            with self.assertRaises(PermissionDenied):
                services.valider(bon.operation, user)
        self.assertEqual(services.valider(bon.operation, self.chef_bureau).statut, S.VALIDEE)

    def test_an_account_without_agent(self):
        seul = member("seul", "Social")
        self.assertIn("lié à aucun agent", self.erreurs(self.urgence, auteur=seul)[""][0])
        self.assertFalse(BonDeSoins.objects.exists())

    def test_no_longer_covered_at_the_validation(self):  # A12
        agent = self.engager()
        bon = self.urgence(agent)
        self.suspendre(agent, date(2026, 3, 1))
        refus = self.erreurs(services.valider, bon.operation, self.chef_bureau)
        self.assertIn("Agent en détachement", refus[""][0])
        self.assertFalse(self.compte(bon))

    def test_the_approval_when_set(self):  # A13
        regle = RegleApprobation.objects.get(type_operation="bon_urgence")
        self.assertFalse(regle.approbation_direction_rh)
        regle.approbation_direction_rh = True
        regle.save()
        bon = self.urgence()
        operation = services.valider(bon.operation, self.chef_bureau)
        self.assertEqual((operation.statut, self.compte(bon)), (S.A_APPROUVER, False))
        services.valider(operation, self.directeur)
        self.assertTrue(self.compte(bon))


class SecretTests(Base):
    """A15, A16: outside Social, only its author and who decides see an emergency."""

    def test_the_operation_in_the_api(self):
        bon = self.urgence()
        url = f"{VALIDATIONS}{bon.operation_id}/"
        lu = self.api(self.chef_bureau).get(url)
        self.assertEqual(lu.json()["bon"]["motif"], MOTIF)
        for user, statut in ((self.attache, 404), (self.juriste, 404), (self.chef_service, 404),
                             (self.social, 200), (self.collegue, 200),
                             (self.directeur, 200)):  # fmt: skip
            with self.subTest(user.username):
                self.assertEqual(self.api(user).get(url).status_code, statut)
        for action in ("valider", "rejeter", "soumettre"):
            reponse = self.api(self.attache).post(f"{url}{action}/", {"motif": REJET})
            self.assertEqual(reponse.status_code, 404)

    def test_the_reason_of_a_rejection(self):
        bon = self.urgence()
        url = f"{VALIDATIONS}{bon.operation_id}/"
        reponse = self.api(self.chef_bureau).post(f"{url}rejeter/", {"motif": REJET})
        self.assertEqual(reponse.status_code, 200, reponse.content)
        # Decided, it is closed to who decided on it without opening Social.
        for user in (self.chef_bureau, self.attache):
            self.assertEqual(self.api(user).get(url).status_code, 404)
        self.assertIn(REJET, self.api(self.social).get(url).content.decode())
        lu = self.api(self.social).get(f"{URL}{bon.pk}/").json()["validation"]
        self.assertEqual((lu["dernier_motif"], lu["peut_corriger"]), (REJET, True))
        lu = self.api(self.collegue).get(f"{URL}{bon.pk}/").json()["validation"]
        self.assertFalse(lu["peut_corriger"])

    def test_the_boxes(self):
        self.urgence()
        for user, boite, nombre in ((self.chef_bureau, "a_valider", 1),
                                    (self.attache, "a_valider", 0),
                                    (self.social, "mes_saisies", 1),
                                    (self.directeur, "suivi", 1)):  # fmt: skip
            with self.subTest(user.username):
                lues = self.api(user).get(f"{VALIDATIONS}?boite={boite}").json()
                self.assertEqual([bool(op["bon"]) for op in lues], [True] * nombre)

    def test_the_audit_log(self):
        bon = self.urgence()
        services.rejeter(bon.operation, self.chef_bureau, REJET)
        services.valider(self.corriger(bon).operation, self.chef_bureau)
        entrees = EntreeAudit.objects.filter(
            table__model__in=("bondesoins", "operation", "decision")
        )
        self.assertEqual(set(entrees.values_list("module", flat=True)), {"social"})
        self.assertGreaterEqual(entrees.count(), 9)
        auditeur = member("auditeur", "Auditeur")
        lu = self.api(auditeur).get("/api/audit/entrees/").content.decode()
        for trace in ("Bon d'urgence", bon.numero, MOTIF):
            self.assertNotIn(trace, lu)
        self.assertIn(bon.numero, self.api(self.directeur).get(
            "/api/audit/entrees/?module=social").content.decode())  # fmt: skip


class ApiTests(Base):
    def test_entered_then_corrected(self):
        agent = self.engager()
        corps = {"agent": agent.pk, "enfant": self.enfant(agent).pk, "prestataire": self.hdf.pk,
                 "type_soin": self.soin.pk, "date_soins": "2026-03-05", "motif": MOTIF}  # fmt: skip
        api = self.api(self.social)
        reponse = api.post(f"{URL}urgence/", corps, format="json")
        self.assertEqual(reponse.status_code, 201, reponse.content)
        lu = reponse.json()
        self.assertEqual((lu["urgence"], lu["date_fin"], lu["validation"]["statut"]),
                         (True, "2026-03-05", "soumise"))  # fmt: skip
        bon = BonDeSoins.objects.get()
        services.rejeter(bon.operation, self.chef_bureau, REJET)
        corps["motif"] = "Fracture"
        lu = api.patch(f"{URL}{bon.pk}/", corps, format="json").json()
        self.assertEqual((lu["motif"], lu["numero"], lu["validation"]["statut"]),
                         ("Fracture", bon.numero, "soumise"))  # fmt: skip

    def test_refusals_and_rights(self):
        api = self.api(self.social)
        corps = {"agent": self.engager().pk, "prestataire": self.hdf.pk, "type_soin": self.soin.pk}
        self.assertEqual(set(api.post(f"{URL}urgence/", corps, format="json").json()),
                         {"date_soins", "motif"})  # fmt: skip
        for user in (self.directeur, self.attache):
            self.assertEqual(
                self.api(user).post(f"{URL}urgence/", corps, format="json").status_code, 403
            )

    def test_the_filter(self):
        self.urgence()
        self.emettre(self.engager())
        for valeur, numero in (("oui", "BS/26/00001"), ("non", "BS/26/00002")):
            lus = self.api(self.social).get(f"{URL}?urgence={valeur}").json()["results"]
            self.assertEqual([b["numero"] for b in lus], [numero])


class DemoTests(TestCase):  # A19
    def lancer(self, commande, **options):
        call_command(commande, stdout=StringIO(), **options)

    def test_refused_without_debug_or_agents(self):
        with self.assertRaisesMessage(CommandError, "DEBUG est désactivé"):
            self.lancer("create_demo_bons")
        with override_settings(DEBUG=True), self.assertRaisesMessage(CommandError, "d'abord"):
            self.lancer("create_demo_bons")
        self.assertFalse(BonDeSoins.objects.exists())

    @override_settings(DEBUG=True)
    def test_every_kind_once(self):
        self.lancer("create_demo_users", password="demo-test")
        for nom in ("organisation", "classification", "fonctions", "types_contrat", "pieces",
                    "sorties", "banques", "parametres", "agents"):  # fmt: skip
            self.lancer(f"create_demo_{nom}")
        for _ in range(2):
            self.lancer("create_demo_bons")
            self.assertEqual(BonDeSoins.objects.count(), 11)
            self.assertEqual(BonDeSoins.objects.emis().count(), 9)
            self.assertEqual(ImpressionBon.objects.count(), 5)
            self.assertEqual(ImpressionBon.objects.filter(rang=2).count(), 1)
            self.assertEqual(UtilisationBon.objects.count(), 1)  # voucher lifecycle A17
            self.assertEqual(AnnulationBon.objects.count(), 1)
        for _ in range(2):  # invoice entry A12
            self.lancer("create_demo_factures")
            contestee, validee = FactureSoins.objects.order_by("pk")
            self.assertEqual(contestee.lignes.count(), 7)
            # Without dispute, whatever the day it runs (dispute statement D11).
            self.assertEqual(validee.operation.statut, S.VALIDEE)
            self.assertEqual(validee.a_payer, validee.total_annonce)
            self.assertEqual(validee.quote_part, 20)  # agent share D8
        for _ in range(2):  # exclusions D3
            self.lancer("create_demo_exclusions")
            self.assertEqual(Exclusion.objects.count(), 2)
        self.assertEqual(
            Counter(
                Operation.objects.filter(type_operation="bon_urgence").values_list(
                    "statut", flat=True
                )
            ),
            Counter([S.VALIDEE, S.REJETEE, S.SOUMISE]),
        )
        self.assertTrue(BonDeSoins.objects.exclude(conjoint=None).exists())
        self.assertTrue(BonDeSoins.objects.exclude(enfant=None).exists())
