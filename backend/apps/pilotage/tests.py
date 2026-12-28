"""The figures of the dashboard. The criteria A are those of
specs/2026-12-28-dashboard/validation.md."""

from datetime import date
from decimal import Decimal
from unittest import mock

from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from apps.agents.models import Absence, Affectation, Contrat, Sortie
from apps.agents.presences import presences
from apps.agents.recherche import rechercher
from apps.listes.sources import nom_complet
from apps.paie.test_etats import EtatsMixin
from apps.paie.test_prestation import NOV
from apps.paie.test_rappels import RappelsBase
from apps.referentiels.models import Cle, MotifSortie, Parametre, TypeAbsence, TypeDocument
from apps.referentiels.test_access import member
from apps.social.test_circuit_facture import Base as SocialBase
from apps.validations.testing import D2015, Hierarchie

from . import chiffres

URL = "/api/pilotage/"
JOUR = date(2026, 6, 30)


def au(jour):
    return mock.patch("django.utils.timezone.localdate", return_value=jour)


class EffectifTests(Hierarchie):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        for cle, valeur in ((Cle.AGE_RETRAITE, 65), (Cle.DUREE_CARRIERE, 30)):
            Parametre.objects.create(cle=cle, valeur=valeur, date_ouverture=D2015)

    def engager(self, nom, debut=date(2020, 1, 1), naissance=date(1985, 1, 1), fin=None):
        agent = self.agent(nom)
        agent.date_naissance = naissance
        agent.save()
        type_contrat = self.cdi
        if fin:
            type_contrat = type(self.cdi).objects.create(
                code=f"D{agent.pk}",
                nom="CDD",
                date_ouverture=D2015,
                duree_determinee=True,
                periode_essai=False,
            )
        Contrat.objects.create(agent=agent, type_contrat=type_contrat, date_debut=debut,
                               date_fin=fin)  # fmt: skip
        Affectation.objects.create(agent=agent, unite=self.baut, fonction=self.f_atb,
                                   date_effet=debut)  # fmt: skip
        return agent

    def test_the_headcount_and_its_splits(self):  # A1
        self.engager("Un", naissance=date(1999, 1, 1))
        self.engager("Neuf", debut=date(2026, 6, 1))
        self.engager("Futur", debut=date(2026, 8, 1))
        with au(JOUR):
            lu = chiffres.effectif()
        attendu = rechercher({"date": JOUR, "statut": ["actif"]}).count()
        self.assertEqual(lu["effectif"], attendu)
        for cle, parts in lu["repartitions"].items():
            with self.subTest(cle):
                self.assertEqual(sum(p["nombre"] for p in parts), attendu)
        ages = {p["nom"]: p["nombre"] for p in lu["repartitions"]["age"]}
        self.assertEqual(ages["Moins de 30 ans"], 1)
        self.assertEqual([e["mois"] for e in lu["evolution"]][::11], ["2025-07", "2026-06"])
        self.assertEqual([e["valeur"] for e in lu["evolution"]][-2:], [attendu - 1, attendu])
        self.assertEqual(lu["engagements"], 1)

    def test_the_departures(self):  # A2
        vieux = date(1961, 9, 1)  # 65 on 1 September 2026
        self.engager("Tard", naissance=date(1950, 1, 1))
        deux = self.engager("Deux", naissance=vieux, fin=date(2026, 7, 31))
        self.engager("Retraite", naissance=vieux)
        parti = self.engager("Parti", naissance=vieux)
        decision = TypeDocument.objects.create(code="DEC", nom="Décision", date_ouverture=D2015)
        motif = MotifSortie.objects.create(code="DEM", nom="Démission", type_document=decision,
                                           date_ouverture=D2015)  # fmt: skip
        Sortie.objects.create(agent=parti, motif=motif, date_sortie=date(2026, 12, 31))
        self.engager("Loin", fin=date(2027, 7, 31))
        with au(JOUR):
            lu = chiffres.effectif()
        self.assertEqual(
            [(d["nom"], d["date"], d["motif"]) for d in lu["departs"]],
            [
                ("Tard", date(2014, 12, 31), "Retraite"),
                (nom_complet(deux), date(2026, 7, 31), "Fin de contrat"),
                ("Retraite", date(2026, 8, 31), "Retraite"),
                ("Parti", date(2026, 12, 31), "Démission"),
            ],
        )

    def test_the_absenteeism(self):  # A4
        agent = self.engager("Absent")
        genre = TypeAbsence.objects.create(code="ZZ", nom="Sans motif", date_ouverture=D2015,
                                           compte_absenteisme=True)  # fmt: skip
        Absence.objects.create(agent=agent, type=genre, date_debut=date(2026, 5, 4),
                               date_fin=date(2026, 5, 15))  # fmt: skip
        with au(JOUR):
            lu = {m["mois"]: m["valeur"] for m in chiffres.absenteisme()["mois"]}
            attendu = presences(date(2026, 5, 1))["total"]["taux"]
        self.assertEqual(len(lu), 12)
        self.assertGreater(attendu, 0)
        self.assertEqual((lu["2026-05"], lu["2026-06"]), (attendu, 0))

    def test_rights(self):  # A5
        def etats(user) -> list[int]:
            client = APIClient()
            client.force_authenticate(user)
            return [client.get(f"{URL}{bloc}/").status_code
                    for bloc in ("effectif", "absenteisme", "masse-salariale",
                                 "depenses-medicales")]  # fmt: skip

        self.assertEqual(etats(self.directeur), [200, 200, 200, 200])
        for groupe, attendu in (
            ("Formation", [200, 403, 403, 403]), ("Social", [200, 403, 403, 200]),
            ("Rémunération", [200, 403, 200, 403]), ("Auditeur", [200, 200, 403, 403]),
            ("Administration du personnel", [200, 200, 403, 403]),
            ("Administrateur système", [403, 403, 403, 403]),
        ):  # fmt: skip
            with self.subTest(groupe):
                self.assertEqual(etats(member(f"x{len(groupe)}", groupe)), attendu)
        self.assertEqual(APIClient().get(f"{URL}effectif/").status_code, 401)

    def test_the_number_of_queries(self):  # A6
        def requetes() -> list[int]:
            nombres = []
            for lire in (chiffres.effectif, chiffres.absenteisme):
                with CaptureQueriesContext(connection) as lues:
                    lire()
                nombres.append(len(lues))
            return nombres

        with au(JOUR):
            self.engager("Un")
            avant = requetes()
            for n in range(4):
                self.engager(f"Autre{n}")
            self.assertEqual(requetes(), avant)


class MasseTests(EtatsMixin, RappelsBase):
    def test_the_payroll_mass(self):  # A3
        self.engager()
        self.fermer(NOV)
        self.ouvrir()
        self.soumettre()  # December waits for its validation
        (services,) = self.rangs("recapitulatif", "total", NOV, tableau=1)
        brut, avantages, patronale = (Decimal(services[n]) for n in (2, 3, 6))
        with au(date(2026, 12, 28)):
            lu = chiffres.masse_salariale()["mois"]
        self.assertGreater(patronale, 0)
        self.assertEqual(lu, [{"mois": "2026-11", "valeur": brut + avantages + patronale}])
        with au(date(2027, 11, 1)):
            self.assertEqual(chiffres.masse_salariale()["mois"], [])


class SoinsTests(SocialBase):
    def test_the_medical_spend(self):  # A4
        self.valider(self.soumise({}))
        with au(date(2026, 12, 28)):
            (dollars,) = chiffres.depenses_medicales()["devises"]
        self.assertEqual((dollars["devise"], dollars["total"], len(dollars["mois"])),
                         ("USD", 20, 12))  # fmt: skip
        self.assertEqual({m["mois"]: m["valeur"] for m in dollars["mois"]}["2026-11"], 20)
