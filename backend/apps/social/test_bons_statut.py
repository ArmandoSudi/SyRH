"""Where a voucher stands, and what ends it. The criteria A are those of
specs/2026-12-28-voucher-lifecycle/validation.md."""

from datetime import date
from threading import Barrier, Thread

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import TransactionTestCase
from django.test.utils import CaptureQueriesContext

from apps.agents.models import FinDependance
from apps.alertes import registre
from apps.alertes.models import Alerte, EtatAlerte
from apps.alertes.moteur import calculer
from apps.audit.models import EntreeAudit
from apps.referentiels.models import Cle, Parametre, TypeAlerte
from apps.referentiels.test_access import member
from apps.validations import services

from . import bons
from .models import (
    DEJA_ANNULE,
    DEJA_UTILISE,
    MOTIF_ANNULATION,
    AnnulationBon,
    BonDeSoins,
    TypeSoin,
    UtilisationBon,
)
from .test_bons import D2015, JOUR, URL, Donnees, au, brut
from .test_bons_urgence import REJET, Base

FIN = date(2026, 4, 8)
LENDEMAIN = date(2026, 4, 9)
SOINS = date(2026, 3, 20)


class StatutBase(Base):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.chef = cls.personne("chef-social", cls.bcar, cls.f_cb, "Chef de service — Social")

    def statut(self, bon, jour=JOUR):
        return BonDeSoins.objects.avec_statut(jour).get(pk=bon.pk).statut

    def utiliser(self, bon, jour=SOINS, le=SOINS):
        with au(le):
            return bons.utiliser(bon, jour, self.social)


class StatutTests(StatutBase):
    def test_expires_by_itself(self):  # A1
        bon = self.emettre(self.engager())
        avant = EntreeAudit.objects.count()
        self.assertEqual([self.statut(bon, j) for j in (JOUR, FIN, LENDEMAIN)],
                         ["emis", "emis", "expire"])  # fmt: skip
        self.assertEqual(EntreeAudit.objects.count(), avant)

    def test_used_or_cancelled_for_good(self):  # A2
        utilise, annule = self.emettre(self.engager()), self.emettre(self.engager())
        self.utiliser(utilise)
        bons.annuler(annule, "Erreur de prestataire", self.social)
        self.assertEqual((self.statut(utilise, LENDEMAIN), self.statut(annule, LENDEMAIN)),
                         ("utilise", "annule"))  # fmt: skip

    def test_an_emergency(self):  # A3
        valide, rejete, attente = self.urgence(), self.urgence(), self.urgence()
        services.valider(valide.operation, self.chef_bureau)
        services.rejeter(rejete.operation, self.chef_bureau, REJET)
        self.assertEqual([self.statut(b) for b in (valide, rejete, attente)], ["utilise", "", ""])

    def test_the_day_of_the_care(self):  # A4
        bon = self.emettre(self.engager())
        for jour, le in ((date(2026, 3, 9), SOINS), (LENDEMAIN, date(2026, 5, 1)),
                         (date(2026, 3, 21), SOINS), (None, SOINS)):  # fmt: skip
            with self.subTest(jour), au(le):
                erreurs = self.erreurs(bons.utiliser, bon, jour, self.social)
                self.assertIn("Indiquez un jour entre le 10/03/2026", erreurs["date_soins"][0])
        self.utiliser(bon, FIN, le=date(2026, 5, 1))
        self.assertEqual(self.statut(bon, date(2026, 5, 1)), "utilise")

    def test_one_mark_at_a_time(self):  # A5
        bon = self.emettre(self.engager())
        self.utiliser(bon)
        with au(SOINS):
            self.assertEqual(self.erreurs(bons.utiliser, bon, SOINS, self.social),
                             {"": [DEJA_UTILISE]})  # fmt: skip
        with self.assertRaisesMessage(IntegrityError, "utilisation_unique"), transaction.atomic():
            brut(UtilisationBon(bon=bon, date_soins=SOINS))

    def test_a_withdrawn_mark(self):  # A6
        bon = self.emettre(self.engager())
        self.utiliser(bon)
        bons.retirer_utilisation(bon, self.collegue)
        self.assertEqual((self.statut(bon), self.statut(bon, LENDEMAIN)), ("emis", "expire"))
        self.assertEqual(self.erreurs(bons.retirer_utilisation, bon, self.social),
                         {"": [bons.PAS_UTILISE]})  # fmt: skip
        self.utiliser(bon)
        self.assertEqual(bon.utilisations.count(), 2)

    def test_cancelling(self):  # A7
        bon = self.emettre(self.engager())
        self.assertEqual(self.erreurs(bons.annuler, bon, "  ", self.social),
                         {"motif": [MOTIF_ANNULATION]})  # fmt: skip
        self.utiliser(bon)
        with au(SOINS):
            self.assertEqual(self.erreurs(bons.annuler, bon, "x", self.social),
                             {"": [bons.ANNULER_UTILISE]})  # fmt: skip
            bons.retirer_utilisation(bon, self.social)
            bons.annuler(bon, "Agent parti", self.social)
            for faire in (lambda: bons.annuler(bon, "x", self.social),
                          lambda: bons.utiliser(bon, SOINS, self.social)):  # fmt: skip
                self.assertEqual(self.erreurs(faire), {"": [DEJA_ANNULE]})
        with self.assertRaisesMessage(IntegrityError, "annulation_motivee"), transaction.atomic():
            brut(AnnulationBon(bon=self.emettre(self.engager()), motif=" "))

    def test_the_events_do_not_change(self):  # A8
        utilisation = self.utiliser(self.emettre(self.engager()))
        utilisation.date_soins = JOUR
        with self.assertRaises(PermissionError):
            utilisation.save()
        utilisation.refresh_from_db()
        utilisation.retiree = True
        utilisation.save()
        utilisation.retiree = False
        with self.assertRaises(PermissionError):
            utilisation.save()
        annulation = bons.annuler(self.emettre(self.engager()), "Erreur", self.social)
        annulation.motif = "Autre"
        with self.assertRaises(PermissionError):
            annulation.save()
        for row in (utilisation, annulation):
            with self.assertRaises((PermissionError, RuntimeError)):
                row.delete()

    def test_an_emergency_is_cancelled_by_the_chef(self):  # A9
        attente, bon = self.urgence(), self.urgence()
        services.valider(bon.operation, self.chef_bureau)
        self.assertEqual(self.erreurs(bons.annuler, attente, "x", self.chef),
                         {"": [bons.ANNULER_ATTENTE]})  # fmt: skip
        with self.assertRaises(PermissionDenied):
            bons.annuler(bon, "Saisi deux fois", self.social)
        with self.assertRaises(ValidationError):
            bons.utiliser(bon, JOUR, self.social)
        bons.annuler(bon, "Saisi deux fois", self.chef)
        self.assertEqual(self.statut(bon), "annule")

    def test_printing(self):  # A10
        utilise, annule = self.emettre(self.engager()), self.emettre(self.engager())
        self.utiliser(utilise)
        bons.annuler(annule, "Erreur", self.social)
        with au(LENDEMAIN):
            bons.imprimer(utilise, self.social)
            bons.imprimer(self.emettre(self.engager()), self.social)
            self.assertEqual(self.erreurs(bons.imprimer, annule, self.social), {"": [bons.ANNULE]})
        self.assertFalse(annule.impressions.exists())


class RevoirTests(StatutBase):
    def test_a_right_that_ended(self):  # A12
        parti, suspendu, pere, utilise, annule, couvert = [self.engager() for _ in range(6)]
        epouse = self.epouse(pere)
        emis = [self.emettre(a) for a in (parti, suspendu)] + [self.emettre(pere, epouse)]
        self.utiliser(self.emettre(utilise))
        bons.annuler(self.emettre(annule), "Erreur", self.social)
        self.emettre(couvert)
        self.sortir(parti, SOINS)
        self.sortir(utilise, SOINS)
        self.sortir(annule, SOINS)
        self.suspendre(suspendu, SOINS)
        brut(FinDependance(agent=pere, conjoint=epouse, motif="divorce", date_fin=SOINS))
        self.assertEqual(bons.a_revoir(JOUR), {})
        trouves = bons.a_revoir(date(2026, 3, 21))
        self.assertEqual(set(trouves), {b.pk for b in emis})
        self.assertIn("Dernier jour de service", trouves[emis[0].pk])
        self.assertIn("détachement", trouves[emis[1].pk])
        self.assertIn("Fin de la qualité de dépendant", trouves[emis[2].pk])

    def test_the_agreement(self):  # A12
        bon = self.emettre(self.engager())
        accord = self.hdf.conventions.get()
        accord.date_fin = SOINS
        accord.save()
        self.assertIn("aucune convention", bons.a_revoir(date(2026, 3, 21))[bon.pk])


class AlerteTests(StatutBase):
    def ouvertes(self):
        return Alerte.objects.filter(type__code="BON_EXPIRE", etat=EtatAlerte.OUVERTE).count()

    def test_before_the_last_day(self):  # A13
        bon, autre = self.emettre(self.engager()), self.emettre(self.engager())
        calculer(date(2026, 4, 4))
        self.assertEqual(self.ouvertes(), 0)
        calculer(date(2026, 4, 5))
        self.assertEqual(self.ouvertes(), 2)
        with au(date(2026, 4, 5)):
            bons.utiliser(bon, SOINS, self.social)
            bons.annuler(autre, "Erreur", self.social)
        calculer(date(2026, 4, 5))
        self.assertEqual(self.ouvertes(), 0)
        self.assertEqual(registre.libelle("BON_EXPIRE", bon, FIN), f"Bon {bon.numero}")
        noms = TypeAlerte.objects.get(code="BON_EXPIRE").groupes.values_list("name", flat=True)
        self.assertEqual(set(noms), {"Social", "Chef de service — Social"})


class ApiTests(StatutBase):
    def test_the_check_and_the_card(self):  # A11
        client, bon = self.api(self.social), self.emettre(self.engager())
        code = {"code": bon.code}
        with au(SOINS):
            lu = client.post(f"{URL}{bon.pk}/utilisation/", {"date_soins": "2026-03-20"},
                             format="json").json()  # fmt: skip
            self.assertEqual((lu["statut"], lu["peut_annuler"]), ("utilise", False))
            lu = client.post(f"{URL}verifier/", code, format="json").json()
            self.assertEqual((lu["statut"], lu["utilisation"]["date_soins"]),
                             ("utilise", "2026-03-20"))  # fmt: skip
            self.assertEqual(client.delete(f"{URL}{bon.pk}/utilisation/").json()["statut"], "emis")
            client.post(f"{URL}{bon.pk}/annulation/", {"motif": "Agent parti"}, format="json")
            lu = client.post(f"{URL}verifier/", code, format="json").json()
            self.assertEqual((lu["statut_libelle"], lu["annulation"]["motif"]),
                             ("Annulé", "Agent parti"))  # fmt: skip
        autre = self.emettre(self.engager())
        with au(LENDEMAIN):
            lu = client.post(f"{URL}verifier/", {"code": autre.code}, format="json").json()
            self.assertEqual(lu["statut"], "expire")

    def test_the_filter(self):  # A14
        client = self.api(self.social)
        lignes = [self.emettre(self.engager()) for _ in range(4)]
        self.utiliser(lignes[0])
        bons.annuler(lignes[1], "Erreur", self.social)
        self.sortir(lignes[2].agent, SOINS)
        self.urgence()
        with au(date(2026, 3, 21)):
            tous = client.get(URL).json()["results"]
            for statut in ("emis", "utilise", "expire", "annule"):
                lus = client.get(URL, {"statut": statut}).json()["results"]
                self.assertEqual({b["id"] for b in lus},
                                 {b["id"] for b in tous if b["statut"] == statut})  # fmt: skip
            lus = client.get(URL, {"statut": "a_revoir"}).json()["results"]
            self.assertEqual([b["id"] for b in lus], [lignes[2].pk])
            self.assertEqual([r["id"] for r in client.get(f"{URL}a-revoir/").json()],
                             [lignes[2].pk])  # fmt: skip
            self.assertIn("service", client.get(f"{URL}{lignes[2].pk}/").json()["a_revoir"])
            with CaptureQueriesContext(
                connection,
            ) as avant:
                client.get(URL), client.get(f"{URL}a-revoir/")
        for _ in range(5):
            self.emettre(self.engager())
        with au(date(2026, 3, 21)), CaptureQueriesContext(connection) as apres:
            client.get(URL), client.get(f"{URL}a-revoir/")
        self.assertEqual(len(apres), len(avant))

    def test_the_rights(self):  # A9, A15
        bon, urgence = self.emettre(self.engager()), self.urgence()
        services.valider(urgence.operation, self.chef_bureau)

        def essais(client, pk):
            url = f"{URL}{pk}/"
            return [
                client.post(f"{url}utilisation/", {"date_soins": "2026-03-10"}, format="json"),
                client.delete(f"{url}utilisation/"),
                client.post(f"{url}annulation/", {"motif": "Erreur"}, format="json"),
            ]

        def codes(client, pk):
            return [r.status_code for r in essais(client, pk)]

        for profil, lecture in (("Direction RH", 200), ("Auditeur", 403), ("Rémunération", 403),
                                ("Administrateur système", 403)):  # fmt: skip
            client = self.api(member(f"x-{profil}", profil))
            with self.subTest(profil):
                self.assertEqual(client.get(f"{URL}a-revoir/").status_code, lecture)
                self.assertEqual(codes(client, bon.pk), [403] * 3)
        self.assertIn(self.client.get(f"{URL}a-revoir/").status_code, (401, 403))
        self.assertEqual(codes(self.api(self.social), bon.pk), [200] * 3)
        annuler = f"{URL}{urgence.pk}/annulation/"
        motif = {"motif": "Doublon"}
        self.assertEqual(self.api(self.social).post(annuler, motif).status_code, 403)
        self.assertEqual(self.api(self.chef).post(annuler, motif).status_code, 200)

    def test_the_log(self):  # A16
        bon = self.emettre(self.engager())
        self.utiliser(bon)
        bons.retirer_utilisation(bon, self.social)
        bons.annuler(bon, "Erreur", self.social)
        lignes = EntreeAudit.objects.filter(table__model__in=("utilisationbon", "annulationbon"))
        self.assertEqual({(e.module, e.table.model) for e in lignes},
                         {("social", "utilisationbon"), ("social", "annulationbon")})  # fmt: skip
        self.assertEqual(lignes.count(), 3)


class SimultaneTests(Donnees, TransactionTestCase):
    def test_two_marks_at_once(self):  # A5
        TypeSoin.objects.get_or_create(nom="Consultation")
        Parametre.objects.get_or_create(
            cle=Cle.VALIDITE_BON, defaults={"valeur": 30, "date_ouverture": D2015}
        )
        self.donnees()
        bon, depart, refus = self.emettre(self.engager()), Barrier(2), []

        def marquer():
            try:
                depart.wait(10)
                bons.utiliser(bon, JOUR, None)
            except ValidationError as error:
                refus.extend(error.messages)
            finally:
                connection.close()

        with au(JOUR):
            fils = [Thread(target=marquer) for _ in range(2)]
            [f.start() for f in fils]
            [f.join(20) for f in fils]
        self.assertEqual((bon.utilisations.count(), refus), (1, [DEJA_UTILISE]))
