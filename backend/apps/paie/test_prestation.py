"""Base salary, transport, absence deduction, seniority bonus, housing, family allowances and
deductions. See specs/2026-12-15-base-salary, 2026-12-15-seniority-bonus,
2026-12-15-housing-transport, 2026-12-15-family-allowances and 2026-12-15-deductions.

The expected amounts of CasTests, AncienneteTests, LogementTransportTests, FamilleTests and
ScolariteTests are the hand-worked ones of validation.md, written as they are there and
never computed here."""

from datetime import date, time, timedelta
from decimal import Decimal
from importlib import import_module
from io import StringIO
from itertools import product
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import CommandError, call_command
from django.db import connection
from django.db.migrations.loader import MigrationLoader
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.roles import GROUPS
from apps.agents import absences
from apps.agents.durees import anciennete_au
from apps.agents.jours_paie import decompte
from apps.agents.models import (
    Absence,
    AffiliationCNSS,
    Agent,
    Classement,
    Conjoint,
    Contrat,
    Enfant,
    FinDependance,
    HeuresSup,
    Interim,
    Reprise,
    Sanction,
    Sortie,
    StatutAgent,
    Suspension,
)
from apps.agents.service import JoursDeService
from apps.audit.models import EntreeAudit
from apps.referentiels.models import (
    Cle,
    JourFerie,
    MajorationHeures,
    MotifSortie,
    Parametre,
    TypeAbsence,
    TypeContrat,
    TypeDocument,
    TypeSanction,
    TypeSuspension,
)
from apps.referentiels.test_classification import categorie, echelon, grade
from apps.validations import services
from apps.validations.models import StatutOperation as S
from apps.validations.models import TypeOperation
from apps.validations.testing import D2015, Hierarchie, unite

from .baremes import enregistrer, valeur_au
from .calcul_views import MOIS_CLOTURE
from .cotisations import SANS_RUBRIQUE
from .models import Bareme, EtatPeriode, PeriodePaie, RubriquePaie, VersementScolarite
from .prestation import Montants, calculer
from .testing import soumettre_releve, transmettre
from .variables import Source, Variables

NOV, DEC, FEV = date(2026, 11, 1), date(2026, 12, 1), date(2027, 2, 1)
migration = import_module("apps.paie.migrations.0007_transport_calcule")
migration_logement = import_module("apps.paie.migrations.0009_logement_calcule")


def rubrique(code) -> RubriquePaie:
    return RubriquePaie.objects.get(code=code)


def le(jour):
    """The day a dependant is entered, whatever the day the tests run."""
    return patch("apps.agents.models.timezone.localdate", return_value=jour)


class Base(Hierarchie):
    """Two grades: A, 780, 130 and housing 260 a month, 6.50 per year of seniority; B, 1 000, 100,
    300 and 10. No public holiday."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        JourFerie._base_manager.all()._raw_delete("default")
        cadres = categorie("CDX", 40)
        cls.a, cls.b = grade("GA", cadres, 1), grade("GB", cadres, 2)
        cls.ea, cls.ea2, cls.eb = echelon(cls.a, 1), echelon(cls.a, 2), echelon(cls.b, 1)
        cls.cdd = TypeContrat.objects.create(
            code="TCDD", nom="CDD", duree_determinee=True, periode_essai=False,
            date_ouverture=D2015,
        )  # fmt: skip
        cls.dec = TypeDocument.objects.create(code="TDEC", nom="Décision", date_ouverture=D2015)
        cls.bareme("SAL-BASE", a="780", b="1000")
        cls.bareme("TRA", a="130", b="100")
        cls.bareme("ANC", a="6.50", b="10")
        cls.bareme("LOG", a="260", b="300")
        cls.taux("IPR", tranches=[("400", "10"), ("800", "12"), (None, "15")])
        if not Parametre.objects.filter(cle=Cle.AGE_LIMITE_ENFANT).exists():
            Parametre.objects.create(cle=Cle.AGE_LIMITE_ENFANT, valeur=25, date_ouverture=D2015)
        cls.injustifiee = TypeAbsence.objects.create(
            code="TINJ", nom="Absence injustifiée", effet_paie="non_remuneree",
            date_ouverture=D2015,
        )  # fmt: skip
        cls.maladie = TypeAbsence.objects.create(
            code="TMAL", nom="Maladie", effet_paie="transport_retenu", date_ouverture=D2015
        )
        cls.permise = TypeAbsence.objects.create(
            code="TAUT", nom="Absence autorisée", effet_paie="remuneree", date_ouverture=D2015
        )

    @classmethod
    def bareme(cls, code, jour=D2015, *, a, b) -> Bareme:
        montants = [{"grade": cls.a.pk, "montant": a}, {"grade": cls.b.pk, "montant": b}]
        return enregistrer(rubrique(code), {"date_effet": jour, "montants": montants}, None)

    @classmethod
    def taux(cls, code, taux=None, jour=D2015, tranches=()) -> Bareme:
        lignes = [{"plafond": plafond, "taux": t} for plafond, t in tranches]
        return enregistrer(
            rubrique(code), {"date_effet": jour, "taux": taux, "tranches": lignes}, None
        )

    def engager(self, ech=None, debut=D2015, fin=None) -> Agent:
        agent = self.agent("Paye")
        Contrat.objects.create(
            agent=agent, type_contrat=self.cdd if fin else self.cdi, date_debut=debut, date_fin=fin
        )
        self.classer(agent, ech or self.ea, debut)
        return agent

    def classer(self, agent, ech, jour, **extra):
        return Classement.objects.create(agent=agent, echelon=ech, date_effet=jour, **extra)

    def absent(self, agent, debut, fin=None, type_=None, **extra) -> Absence:
        return Absence.objects.create(
            agent=agent, type=type_ or self.injustifiee, date_debut=debut, date_fin=fin or debut,
            **extra,
        )  # fmt: skip

    def suspendre(self, agent, debut, fin, detache=False, **extra) -> Suspension:
        code, evenement = ("TDETA", "detachement") if detache else ("TDISPO", "disponibilite")
        type_suspension, _ = TypeSuspension.objects.get_or_create(
            code=code,
            defaults={"nom": evenement, "evenement": evenement, "compte_anciennete": detache,
                      "type_document": self.dec, "date_ouverture": D2015},
        )  # fmt: skip
        return Suspension.objects.create(
            agent=agent, type_suspension=type_suspension, date_debut=debut, date_fin=fin, **extra
        )

    def sortir(self, agent, jour, **extra) -> Sortie:
        motif, _ = MotifSortie.objects.get_or_create(
            code="TDEM",
            defaults={"nom": "Démission", "type_document": self.dec, "date_ouverture": D2015},
        )
        return Sortie.objects.create(agent=agent, motif=motif, date_sortie=jour, **extra)

    def epouse(self, agent, mariage=date(2020, 5, 2), **extra) -> Conjoint:
        with le(mariage):
            return Conjoint.objects.create(
                agent=agent, nom="Epouse", date_naissance=date(1988, 3, 1), lieu_naissance="K",
                date_mariage=mariage, **extra,
            )  # fmt: skip

    def enfant(self, agent, naissance=date(2020, 5, 2), **extra) -> Enfant:
        type(self).numero += 1
        with le(naissance):
            return Enfant.objects.create(
                agent=agent, nom="Enfant", prenom=f"N{self.numero}", sexe="F",
                date_naissance=naissance, lieu_naissance="K", **extra,
            )  # fmt: skip

    def famille(self, agent, enfants=2, epouse=True) -> Agent:
        """Dependants since 2020: family F of validation.md."""
        for _ in range(enfants):
            self.enfant(agent)
        if epouse:
            self.epouse(agent)
        return agent

    def finir(self, dependant, jour, motif, **extra) -> FinDependance:
        champ = "conjoint" if isinstance(dependant, Conjoint) else "enfant"
        with le(jour):
            return FinDependance.objects.create(
                agent=dependant.agent, motif=motif, date_fin=jour, **{champ: dependant}, **extra
            )

    def allocations(self, enfant, epouse, jour):
        return enregistrer(
            rubrique("ALF"),
            {"date_effet": jour, "montant_enfant": enfant, "montant_epouse": epouse},
            None,
        )

    def heures(self, agent, jour, debut, fin, **extra) -> HeuresSup:
        """Validated overtime; `debut` and `fin` are hours, or (hours, minutes)."""
        extra.setdefault(
            "operation", self.operation(self.attache, TypeOperation.HEURES_SUP, agent,
                                        statut=S.VALIDEE)
        )  # fmt: skip
        debut, fin = ((h, 0) if isinstance(h, int) else h for h in (debut, fin))
        return HeuresSup.objects.create(
            agent=agent, date=jour, heure_debut=time(*debut), heure_fin=time(*fin),
            travail="Clôture", date_autorisation=jour, autorise_par="Chef", **extra,
        )  # fmt: skip

    def operation_de(self, agent, type_operation, statut):
        return {"operation": self.operation(self.attache, type_operation, agent, statut=statut)}

    DECISION = {"reference_decision": "DEC/1", "date_decision": date(2026, 10, 1)}

    def un(self, agent, mois=NOV):
        """Every month computed by these tests keeps the rule of the net pay (deductions B6)."""
        trouve = None
        for p in calculer(mois):
            if not p.problemes:
                retenues = p.retenue + sum(c.montant for c in p.retenues)
                retenues += sum(d.montant for d in p.decisions)
                retenues += sum(e.montant for e in p.elements if e.rubrique.nature == "retenue")
                retenues += sum(r.montant for r in p.rattrapages)
                avantages = p.logement + p.transport + p.autres_avantages
                self.assertEqual(p.net, p.total_brut + avantages - retenues)
                self.assertGreaterEqual(p.net, 0)
                self.assertGreaterEqual(p.base_cotisations, 0)
            if p.agent == agent:
                trouve = p
        return trouve


class CasTests(Base):
    """B3: C1 to C14."""

    def verifier(self, agent, mois, dus, absences, *montants):
        p = self.un(agent, mois)
        self.assertEqual(p.problemes, [])
        self.assertEqual((p.jours_dus, p.jours_absence), (dus, absences))
        self.assertEqual(
            [str(v) for v in (p.salaire_base, p.transport, p.retenue, p.prestation)],
            list(montants),
        )
        return p

    def test_c1_a_full_month(self):
        self.verifier(self.engager(), NOV, 26, 0, "780.00", "130.00", "0.00", "910.00")

    def test_c2_three_days_of_absence(self):
        agent = self.engager()
        self.absent(agent, date(2026, 11, 3), date(2026, 11, 5))
        self.verifier(agent, NOV, 26, 3, "780.00", "130.00", "105.00", "805.00")

    def test_c3_a_rounded_deduction(self):
        agent = self.engager(self.eb)
        self.absent(agent, date(2026, 11, 3))
        self.verifier(agent, NOV, 26, 1, "1000.00", "100.00", "42.31", "1057.69")

    def test_c4_absent_all_month(self):
        agent = self.engager()
        self.absent(agent, NOV, date(2026, 11, 30))
        self.verifier(agent, NOV, 26, 26, "780.00", "130.00", "910.00", "0.00")

    def test_c5_hired_in_the_month(self):
        agent = self.engager(debut=date(2027, 2, 15))
        self.verifier(agent, FEV, 14, 0, "420.00", "70.00", "0.00", "490.00")

    def test_c6_gone_in_the_month(self):
        agent = self.engager()
        self.sortir(agent, date(2026, 11, 10))
        self.verifier(agent, NOV, 9, 0, "270.00", "45.00", "0.00", "315.00")

    def test_c7_suspended_in_the_month(self):
        agent = self.engager()
        self.suspendre(agent, date(2026, 11, 16), date(2027, 11, 15))
        self.verifier(agent, NOV, 13, 0, "390.00", "65.00", "0.00", "455.00")

    def test_c8_c9_promoted_in_the_month(self):
        agent = self.engager()
        self.classer(agent, self.eb, date(2026, 11, 16))
        p = self.verifier(agent, NOV, 26, 0, "898.46", "113.85", "0.00", "1012.31")
        self.assertEqual(
            [(x.jours_service, x.jours_dus, str(x.salaire_base), str(x.transport))
             for x in p.periodes],
            [(12, 12, "360.00", "60.00"), (13, 14, "538.46", "53.85")],
        )  # fmt: skip
        self.absent(agent, date(2026, 11, 17), date(2026, 11, 18))
        self.verifier(agent, NOV, 26, 2, "898.46", "113.85", "84.62", "927.69")

    def test_c10_c11_hired_on_the_last_day(self):
        agent = self.engager(debut=date(2026, 12, 31))
        self.verifier(agent, DEC, 1, 0, "30.00", "5.00", "0.00", "35.00")
        self.absent(agent, date(2026, 12, 31))
        self.verifier(agent, DEC, 1, 1, "30.00", "5.00", "35.00", "0.00")

    def test_c12_c13_a_long_month_with_and_without_its_holiday(self):
        agent = self.engager()
        self.verifier(agent, DEC, 26, 0, "780.00", "130.00", "0.00", "910.00")
        self.assertEqual(self.un(agent, DEC).jours_service, 27)
        JourFerie.objects.create(nom="Noël", jour=25, mois=12, date_ouverture=D2015)
        self.verifier(agent, DEC, 26, 0, "780.00", "130.00", "0.00", "910.00")
        self.assertEqual(self.un(agent, DEC).jours_service, 26)

    def test_c14_one_day_worked_is_one_day_paid(self):
        agent = self.engager()
        self.absent(agent, DEC, date(2026, 12, 30))
        self.verifier(agent, DEC, 26, 25, "780.00", "130.00", "875.00", "35.00")


class AncienneteTests(Base):
    """Seniority bonus: A1 to A14, and B3 to B6."""

    H2018, N30 = NOV.replace(year=2018), date(2026, 11, 30)

    def verifier(self, agent, mois, annees, dus, *montants):
        p = self.un(agent, mois)
        self.assertEqual(p.problemes, [])
        self.assertEqual((p.annees, p.jours_dus), (annees, dus))
        self.assertEqual(
            [str(v) for v in (p.salaire_base, p.prime_anciennete, p.total_brut)], list(montants)
        )
        return p

    def revenir(self, agent, periode, jour):
        Reprise.objects.create(agent=agent, suspension=periode, date_reprise=jour)

    def test_a1_the_anniversary_on_the_first(self):
        self.verifier(self.engager(debut=self.H2018), NOV, 8, 26, "780.00", "52.00", "832.00")

    def test_a2_a3_the_anniversary_counts_from_the_next_month(self):
        agent = self.engager(debut=date(2018, 11, 2))
        self.verifier(agent, NOV, 7, 26, "780.00", "45.50", "825.50")
        self.verifier(agent, DEC, 8, 26, "780.00", "52.00", "832.00")

    def test_a4_hired_in_the_month(self):
        agent = self.engager(debut=date(2027, 2, 15))
        self.verifier(agent, FEV, 0, 14, "420.00", "0.00", "420.00")

    def test_a5_gone_in_the_month(self):
        agent = self.engager(debut=date(2016, 1, 1))
        self.sortir(agent, date(2026, 11, 10))
        self.verifier(agent, NOV, 10, 9, "270.00", "22.50", "292.50")

    def test_a6_suspended_in_the_month(self):
        agent = self.engager(debut=date(2016, 1, 1))
        self.suspendre(agent, date(2026, 11, 16), date(2027, 11, 15))
        self.verifier(agent, NOV, 10, 13, "390.00", "32.50", "422.50")

    def test_a7_promoted_in_the_month(self):
        agent = self.engager(debut=self.H2018)
        self.classer(agent, self.eb, date(2026, 11, 16))
        p = self.verifier(agent, NOV, 8, 26, "898.46", "67.08", "965.54")
        self.assertEqual([str(x.prime_anciennete) for x in p.periodes], ["24.00", "43.08"])

    def test_a8_a9_an_unjustified_absence_leaves_it_whole(self):
        quelques, tous = self.engager(debut=self.H2018), self.engager(debut=self.H2018)
        self.absent(quelques, date(2026, 11, 3), date(2026, 11, 5))
        self.absent(tous, NOV, self.N30)
        for agent, prestation in ((quelques, "805.00"), (tous, "0.00")):
            p = self.verifier(agent, NOV, 8, 26, "780.00", "52.00", "832.00")
            self.assertEqual(str(p.prestation), prestation)

    def test_a10_a11_a_past_suspension_by_its_type(self):
        for detache, annees, prime, brut in ((False, 7, "45.50", "825.50"),
                                             (True, 8, "52.00", "832.00")):  # fmt: skip
            with self.subTest(detache=detache):
                agent = self.engager(debut=self.H2018)
                periode = self.suspendre(agent, date(2020, 11, 1), date(2021, 10, 31), detache)
                self.revenir(agent, periode, date(2021, 11, 1))
                self.verifier(agent, NOV, annees, 26, "780.00", prime, brut)

    def test_a12_back_in_the_month(self):
        agent = self.engager(debut=date(2016, 1, 1))
        periode = self.suspendre(agent, date(2025, 11, 16), date(2026, 11, 15), detache=True)
        self.revenir(agent, periode, date(2026, 11, 16))
        self.verifier(agent, NOV, 10, 14, "420.00", "35.00", "455.00")

    def test_a13_a_new_scale_in_the_month(self):
        agent, neuf = self.engager(debut=self.H2018), self.engager(debut=date(2026, 6, 1))
        self.bareme("ANC", date(2026, 11, 16), a="13", b="20")
        p = self.verifier(agent, NOV, 8, 26, "780.00", "80.00", "860.00")
        self.assertEqual([str(x.prime_anciennete) for x in p.periodes], ["24.00", "56.00"])
        # B5: nothing to split without a completed year.
        p = self.verifier(neuf, NOV, 0, 26, "780.00", "0.00", "780.00")
        self.assertEqual(len(p.periodes), 1)

    def test_a14_rounded_to_the_cent(self):
        agent = self.engager(self.eb, debut=date(2019, 1, 1))
        self.sortir(agent, date(2026, 11, 10))
        self.verifier(agent, NOV, 7, 9, "346.15", "24.23", "370.38")

    def test_sickness_leaves_it_whole(self):
        agent = self.engager(debut=self.H2018)
        self.absent(agent, NOV, self.N30, self.maladie)
        self.verifier(agent, NOV, 8, 26, "780.00", "52.00", "832.00")

    def test_the_years_are_those_of_the_seniority(self):
        """B3, with what would be read without prefetch."""
        simple = self.engager(debut=date(2019, 3, 20))
        dispo = self.engager(debut=date(2019, 3, 20))
        self.revenir(dispo, self.suspendre(dispo, date(2024, 1, 10), date(2024, 12, 31)),
                     date(2025, 2, 3))  # fmt: skip
        entre_deux = self.engager(debut=date(2020, 1, 1), fin=date(2026, 10, 20))
        Contrat.objects.create(
            agent=entre_deux, type_contrat=self.cdi, date_debut=date(2026, 11, 9)
        )
        for agent, annees in ((simple, 7), (dispo, 6), (entre_deux, 6)):
            relu = Agent.objects.get(pk=agent.pk)
            self.assertEqual(self.un(agent).annees, annees)
            self.assertEqual(anciennete_au(relu, NOV).annees, annees)

    def test_a_missing_scale_needs_a_completed_year(self):
        """B4."""
        ancien, neuf = self.engager(debut=self.H2018), self.engager(debut=date(2026, 6, 1))
        self.bareme("ANC", NOV, a="0", b="10")
        self.verifier(ancien, NOV, 8, 26, "780.00", "0.00", "780.00")
        item = rubrique("ANC")
        item.date_fermeture = NOV
        item.save()
        p = self.un(ancien)
        self.assertEqual(
            p.problemes,
            ["Aucune rubrique ouverte ne tient le rôle « Prime d'ancienneté » au 02/11/2026."],
        )
        self.assertEqual((p.prime_anciennete, p.total_brut, p.prestation), (None,) * 3)
        self.verifier(neuf, NOV, 0, 26, "780.00", "0.00", "780.00")


class LogementTransportTests(Base):
    """Housing and transport: L1 to L13, B3 to B5."""

    N30 = date(2026, 11, 30)

    def verifier(self, agent, mois, jours, *montants):
        p = self.un(agent, mois)
        self.assertEqual(p.problemes, [])
        self.assertEqual((p.jours_dus, p.jours_absence, p.jours_sans_transport), jours)
        self.assertEqual(
            [str(v) for v in (p.logement, p.transport, p.transport_retenu, p.retenue,
                              p.prestation)],
            list(montants),
        )  # fmt: skip
        # B3
        self.assertEqual(sum(x.jours_absence for x in p.periodes), p.jours_absence)
        self.assertEqual(sum(x.jours_sans_transport for x in p.periodes), p.jours_sans_transport)
        for x in p.periodes:
            self.assertGreaterEqual(x.jours_libres, 0)
            self.assertEqual(x.transport + x.transport_retenu, x.transport_du)
        return p

    def malade(self, agent, debut, fin=None):
        return self.absent(agent, debut, fin, self.maladie)

    def j(self, n):
        return date(2026, 11, n)

    def test_l1_a_full_month(self):
        self.verifier(self.engager(), NOV, (26, 0, 0), "260.00", "130.00", "0.00", "0.00", "910.00")

    def test_l2_five_days_of_sickness(self):
        agent = self.engager()
        self.malade(agent, self.j(2), self.j(6))
        self.verifier(agent, NOV, (26, 0, 5), "260.00", "105.00", "25.00", "0.00", "885.00")

    def test_l3_l4_maternity(self):
        maternite = TypeAbsence.objects.create(
            code="TMAT", nom="Maternité", effet_paie="transport_retenu", date_ouverture=D2015
        )
        agent = self.engager()
        self.absent(agent, date(2026, 9, 19), date(2026, 12, 18), maternite)
        self.verifier(agent, NOV, (26, 0, 26), "260.00", "0.00", "130.00", "0.00", "780.00")
        self.verifier(agent, DEC, (26, 0, 16), "260.00", "50.00", "80.00", "0.00", "830.00")

    def test_l5_rounded_to_the_cent(self):
        agent = self.engager(self.eb)
        self.malade(agent, self.j(3))
        self.verifier(agent, NOV, (26, 0, 1), "300.00", "96.15", "3.85", "0.00", "1096.15")

    def test_l6_sickness_and_unjustified_days(self):
        agent = self.engager()
        self.absent(agent, self.j(3), self.j(5))
        self.malade(agent, self.j(9), self.j(10))
        self.verifier(agent, NOV, (26, 3, 2), "260.00", "120.00", "10.00", "105.00", "795.00")

    def test_l7_no_day_worked(self):
        agent = self.engager()
        self.malade(agent, NOV, self.j(10))
        self.absent(agent, self.j(11), self.N30)
        self.verifier(agent, NOV, (26, 18, 8), "260.00", "90.00", "40.00", "630.00", "240.00")

    def test_l8_hired_in_the_month(self):
        agent = self.engager(debut=date(2027, 2, 15))
        self.malade(agent, date(2027, 2, 15), date(2027, 2, 17))
        self.verifier(agent, FEV, (14, 0, 3), "140.00", "55.00", "15.00", "0.00", "475.00")

    def test_l9_sick_over_a_promotion(self):
        agent = self.engager()
        self.classer(agent, self.eb, self.j(16))
        self.malade(agent, self.j(12), self.j(18))
        p = self.verifier(agent, NOV, (26, 0, 6), "281.54", "87.31", "26.54", "0.00", "985.77")
        self.assertEqual(
            [(x.jours_sans_transport, str(x.transport), str(x.logement)) for x in p.periodes],
            [(3, "45.00", "120.00"), (3, "42.31", "161.54")],
        )

    def test_l10_unjustified_all_month_keeps_the_housing(self):
        agent = self.engager()
        self.absent(agent, NOV, self.N30)
        self.verifier(agent, NOV, (26, 26, 0), "260.00", "130.00", "0.00", "910.00", "0.00")

    def test_l11_a_new_housing_scale(self):
        agent = self.engager()
        self.bareme("LOG", self.j(16), a="520", b="600")
        p = self.verifier(agent, NOV, (26, 0, 0), "400.00", "130.00", "0.00", "0.00", "910.00")
        self.assertEqual(len(p.periodes), 2)

    def test_l12_l13_sick_before_leaving(self):
        en_partie, toujours = self.engager(), self.engager()
        self.malade(en_partie, self.j(5), self.j(10))
        self.malade(toujours, NOV, self.j(10))
        for agent in (en_partie, toujours):
            self.sortir(agent, self.j(10))
        self.verifier(en_partie, NOV, (9, 0, 5), "90.00", "20.00", "25.00", "0.00", "290.00")
        self.verifier(toujours, NOV, (9, 0, 9), "90.00", "0.00", "45.00", "0.00", "270.00")

    def test_both_kinds_within_the_days_due_of_every_part(self):
        """B3: 13 and 14 counted days for 13 and 13 due, no day worked."""
        agent = self.engager()
        self.classer(agent, self.eb, date(2026, 12, 16))
        self.absent(agent, DEC, date(2026, 12, 19))
        self.malade(agent, date(2026, 12, 20), date(2026, 12, 31))
        p = self.un(agent, DEC)
        self.assertEqual(p.jours_absence + p.jours_sans_transport, 26)
        for x in p.periodes:
            self.assertEqual(x.jours_libres, 0)

    def test_sickness_withholds_the_transport_only(self):
        """B4: the effect of the type « Maladie », then what withholds nothing."""
        self.maladie.effet_paie = "retenue_salaire"
        self.maladie.save()
        agent = self.engager()
        self.malade(agent, self.j(2), self.j(6))
        self.absent(agent, self.j(9), type_=self.permise)
        self.absent(agent, self.j(10), type_=self.maladie, date_annulation=timezone.now(),
                    motif_annulation="Erreur")  # fmt: skip
        self.absent(agent, self.j(11), type_=self.maladie,
                    **self.operation_de(agent, TypeOperation.ABSENCE, S.SOUMISE))  # fmt: skip
        self.verifier(agent, NOV, (26, 0, 5), "260.00", "105.00", "25.00", "0.00", "885.00")

    def test_a_missing_housing_amount_or_item(self):
        """B5."""
        self.bareme("LOG", NOV, a="0", b="300")
        agent = self.engager()
        self.assertEqual(str(self.un(agent).logement), "0.00")
        item = rubrique("LOG")
        item.date_fermeture = NOV
        item.save()
        p = self.un(agent)
        self.assertEqual(
            p.problemes,
            ["Aucune rubrique ouverte ne tient le rôle « Logement » au 02/11/2026."],
        )
        self.assertEqual((p.logement, p.transport, p.prestation), (None,) * 3)


class FamilleTests(Base):
    """Family allowances: F1 to F9, B3 to B5."""

    N1, N2, N16 = date(2026, 11, 1), date(2026, 11, 2), date(2026, 11, 16)
    F = FinDependance.Motif

    def engager(self, ech=None, debut=date(2026, 6, 1), fin=None) -> Agent:
        """Less than one year of seniority."""
        return super().engager(ech, debut, fin)

    def verifier(self, agent, mois, dus, enfants, epouse, allocations, brut):
        p = self.un(agent, mois)
        self.assertEqual(p.problemes, [])
        self.assertEqual((p.jours_dus, p.famille.enfants, p.famille.epouse), (dus, enfants, epouse))
        self.assertEqual((str(p.allocations), str(p.total_brut)), (allocations, brut))
        return p

    def test_f1_a_wife_and_two_children(self):
        agent = self.famille(self.engager())
        p = self.verifier(agent, NOV, 26, 2, True, "70.00", "850.00")
        self.assertEqual(str(p.prestation), "910.00")

    def test_f2_f3_a_birth_counts_from_the_first_of_a_month(self):
        agent = self.famille(self.engager())
        self.enfant(agent, self.N2)
        self.verifier(agent, NOV, 26, 2, True, "70.00", "850.00")
        self.verifier(agent, DEC, 26, 3, True, "90.00", "870.00")
        autre = self.famille(self.engager())
        self.enfant(autre, self.N1)
        self.verifier(autre, NOV, 26, 3, True, "90.00", "870.00")

    def test_f4_f5_a_divorce(self):
        agent, autre = (self.famille(self.engager()) for _ in range(2))
        self.finir(agent.conjoints.get(), self.N1, self.F.DIVORCE)
        self.verifier(agent, NOV, 26, 2, False, "40.00", "820.00")
        self.finir(autre.conjoints.get(), self.N2, self.F.DIVORCE)
        self.verifier(autre, NOV, 26, 2, True, "70.00", "850.00")
        self.verifier(autre, DEC, 26, 2, False, "40.00", "820.00")

    def test_f6_the_age_limit(self):
        agent = self.engager()
        for jour in (1, 2):
            self.enfant(agent, date(2001, 11, jour))
        self.verifier(agent, NOV, 26, 1, False, "20.00", "800.00")
        self.verifier(agent, DEC, 26, 0, False, "0.00", "780.00")

    def test_f7_hired_in_the_month(self):
        agent = self.famille(self.engager(debut=date(2027, 2, 15)))
        self.enfant(agent, date(2027, 2, 10))
        p = self.verifier(agent, FEV, 14, 3, True, "48.46", "468.46")
        self.assertEqual(p.famille.au, date(2027, 2, 15))

    def test_f8_gone_in_the_month(self):
        agent = self.famille(self.engager())
        self.sortir(agent, date(2026, 11, 10))
        self.verifier(agent, NOV, 9, 2, True, "24.23", "294.23")

    def test_f9_a_new_scale_splits_for_a_family_only(self):
        agent, seul = self.famille(self.engager()), self.engager()
        self.allocations("40", "60", self.N16)
        p = self.verifier(agent, NOV, 26, 2, True, "107.69", "887.69")
        self.assertEqual([str(x.allocations) for x in p.periodes], ["32.31", "75.38"])
        self.assertEqual(len(self.un(seul).periodes), 1)

    def test_the_family_is_that_of_the_agent(self):
        """B3: what is not validated changes nothing."""
        agent = self.engager()
        fille, fils, parti = (self.enfant(agent) for _ in range(3))
        self.epouse(agent)

        def en_attente(type_operation):
            return self.operation_de(agent, type_operation, S.SOUMISE)

        self.enfant(agent, **en_attente(TypeOperation.NAISSANCE))
        self.finir(fille, NOV, self.F.DECES, **en_attente(TypeOperation.FIN_DEPENDANCE))
        self.finir(fils, date(2026, 10, 3), self.F.MARIAGE_ENFANT)
        self.finir(parti, date(2026, 11, 3), self.F.DECES)
        marie = self.engager()
        self.epouse(marie, **self.operation_de(marie, TypeOperation.MARIAGE, S.SOUMISE))
        for qui, mois in ((agent, NOV), (agent, DEC), (marie, NOV)):
            famille, relu = self.un(qui, mois).famille, Agent.objects.get(pk=qui.pk)
            self.assertEqual(famille.enfants, len(relu.enfants_a_charge(mois)))
            self.assertEqual(famille.epouse, relu.conjoint_a_charge(mois) is not None)
        self.verifier(agent, NOV, 26, 2, True, "70.00", "850.00")
        self.verifier(agent, DEC, 26, 1, True, "50.00", "830.00")
        self.verifier(marie, NOV, 26, 0, False, "0.00", "780.00")

    def test_no_absence_reduces_them(self):
        """B4."""
        agent = self.famille(self.engager())
        self.absent(agent, NOV, date(2026, 11, 14))
        self.absent(agent, self.N16, date(2026, 11, 30), self.maladie)
        self.verifier(agent, NOV, 26, 2, True, "70.00", "850.00")

    def test_a_missing_scale_stops_a_family_only(self):
        """B5."""
        agent, seul = self.famille(self.engager()), self.engager()
        item = rubrique("ALF")
        item.baremes.all()._raw_delete("default")
        p = self.un(agent)
        self.assertEqual(p.problemes, ["Pas de montant « Allocations familiales » au 02/11/2026."])
        self.assertEqual((p.allocations, p.total_brut), (None, None))
        self.allocations("0", "0", D2015)
        self.verifier(agent, NOV, 26, 2, True, "0.00", "780.00")
        item.date_fermeture = NOV
        item.save()
        self.assertEqual(
            self.un(agent).problemes,
            ["Aucune rubrique ouverte ne tient le rôle « Allocations familiales »"
             " au 02/11/2026."],
        )  # fmt: skip
        self.verifier(seul, NOV, 26, 0, False, "0.00", "780.00")


class ScolariteTests(Base):
    """School bonus: E1 to E6, B4 to B6."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        Parametre.objects.filter(cle=Cle.ENFANTS_MAX)._raw_delete("default")
        cls.maximum = Parametre.objects.create(cle=Cle.ENFANTS_MAX, valeur=6, date_ouverture=D2015)
        cls.bareme("SCO", a="120", b="200")
        for mois in (NOV, FEV):
            VersementScolarite.objects.create(periode=PeriodePaie.objects.create(mois=mois))

    def engager(self, ech=None, debut=date(2026, 6, 1), fin=None) -> Agent:
        return super().engager(ech, debut, fin)

    def verifier(self, agent, mois, enfants, allocations, prime, brut):
        p = self.un(agent, mois)
        self.assertEqual((p.problemes, p.famille.enfants), ([], enfants))
        self.assertEqual(
            [str(v) for v in (p.allocations, p.prime_scolarite, p.total_brut)],
            [allocations, prime, brut],
        )
        return p

    def test_e1_two_children(self):
        agent = self.famille(self.engager())
        self.verifier(agent, NOV, 2, "70.00", "240.00", "1090.00")
        p = self.verifier(agent, DEC, 2, "70.00", "0.00", "850.00")  # B6
        self.assertIsNone(p.scolarite)

    def test_e2_six_children_at_most(self):
        agent = self.famille(self.engager(), enfants=7, epouse=False)
        p = self.verifier(agent, NOV, 7, "140.00", "720.00", "1640.00")
        self.assertEqual(p.scolarite.enfants, 6)

    def test_e3_the_grade_of_the_first(self):
        agent = self.famille(self.engager())
        self.classer(agent, self.eb, date(2026, 11, 16))
        self.verifier(agent, NOV, 2, "70.00", "240.00", "1208.46")

    def test_e4_gone_in_the_month(self):
        agent = self.famille(self.engager())
        self.sortir(agent, date(2026, 11, 10))
        self.verifier(agent, NOV, 2, "24.23", "240.00", "534.23")

    def test_e5_hired_in_the_month(self):
        agent = self.famille(
            self.engager(self.eb, debut=date(2027, 2, 15)), enfants=1, epouse=False
        )
        self.verifier(agent, FEV, 1, "10.77", "200.00", "749.23")

    def test_e6_born_after_the_first(self):
        agent = self.engager()
        self.enfant(agent, date(2026, 11, 2))
        self.verifier(agent, NOV, 0, "0.00", "0.00", "780.00")

    def test_no_absence_reduces_it(self):
        """B4."""
        agent = self.famille(self.engager())
        self.absent(agent, NOV, date(2026, 11, 14))
        self.absent(agent, date(2026, 11, 16), date(2026, 11, 30), self.maladie)
        self.verifier(agent, NOV, 2, "70.00", "240.00", "1090.00")

    def test_what_is_missing_stops_a_parent_in_that_month_only(self):
        """B5."""
        parent, marie = self.famille(self.engager()), self.engager()
        self.epouse(marie)
        rubrique("SCO").baremes.get().montants.filter(grade=self.a)._raw_delete("default")

        def verifier(raison):
            p = self.un(parent)
            self.assertEqual((p.problemes, p.prime_scolarite), ([raison], None))
            self.verifier(marie, NOV, 0, "30.00", "0.00", "810.00")
            self.verifier(parent, DEC, 2, "70.00", "0.00", "850.00")

        verifier("Pas de montant « Prime de scolarité » pour le grade GA au 01/11/2026.")
        Parametre.objects.filter(pk=self.maximum.pk)._raw_delete("default")
        verifier(
            "Aucune valeur du paramètre « Nombre maximal d'enfants pris en charge » au 01/11/2026."
        )

    def test_a_missing_grade_is_told_once(self):
        parent = self.famille(self.engager())
        parent.classements.all()._raw_delete("default")
        self.assertEqual(self.un(parent).problemes, ["Aucun classement au 02/11/2026."])


class RetenuesBase(Base):
    """Agents hired less than a year ago, with a CNSS number."""

    N16 = date(2026, 11, 16)

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.taux("CNSS-P", "13")

    def engager(self, ech=None, debut=date(2026, 6, 1), fin=None, affilie=True) -> Agent:
        agent = super().engager(ech, debut, fin)
        if affilie:
            self.affilier(agent)
        return agent

    def affilier(self, agent, jour=date(2020, 1, 1)) -> AffiliationCNSS:
        return AffiliationCNSS.objects.create(
            agent=agent, numero=f"N {agent.pk}", date_affiliation=jour
        )

    def verifier(self, agent, mois, base, cnss, ipr, syndicat, retenues, net):
        p = self.un(agent, mois)
        self.assertEqual(p.problemes, [])
        self.assertEqual([c.rubrique.code for c in p.retenues], ["CNSS", "IPR", "SYN"])
        self.assertEqual(
            [str(v) for v in (p.base_cotisations, *(c.montant for c in p.retenues),
                              p.total_retenues, p.net)],
            [base, cnss, ipr, syndicat, retenues, net],
        )  # fmt: skip
        return p

    def patronale(self, p) -> str:
        return str(p.patronales[0].montant)


class HeuresTests(RetenuesBase):
    """Variable items: V1 to V4, B7 to B9, B11."""

    MAJORATIONS = {"jour": 30, "nuit": 60, "repos": 100, "ferie": 100}

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.majorations = {
            tranche: MajorationHeures.objects.create(
                tranche=tranche, taux=taux, date_ouverture=D2015
            )
            for tranche, taux in cls.MAJORATIONS.items()
        }

    def fermer(self, row, jour, **suivante):
        """Closed from a day, with another value from that day."""
        row.date_fermeture = jour
        row.save()
        if suivante:
            champ = "tranche" if isinstance(row, MajorationHeures) else "cle"
            cle = {champ: getattr(row, champ)}
            type(row).objects.create(**cle, **suivante, date_ouverture=jour)

    def verifier(self, agent, montants, net, mois=NOV):
        """The same before and after the month's statement."""
        for transmis in (False, True):
            if transmis:
                transmettre(mois, self.attache, self.chef_bureau)
            p = self.un(agent, mois)
            self.assertEqual(p.problemes, [])
            self.assertEqual([str(h.montant) for h in p.heures], montants)
            self.assertEqual(str(p.net), net)
        return p

    def test_v1_a_working_day(self):
        agent = self.engager()
        self.heures(agent, date(2026, 11, 3), 14, 18)
        p = self.verifier(agent, ["19.50"], "1041.30")
        self.assertEqual((p.taux_horaire, str(p.total_brut)), (Decimal("3.75"), "799.50"))
        self.assertEqual(str(p.base_cotisations), "780.00")

    def test_v2_every_band(self):
        JourFerie.objects.create(nom="Fête", jour=8, mois=11, date_ouverture=D2015)  # a Sunday
        agent = self.engager()
        self.heures(agent, date(2026, 11, 3), 14, 18)
        self.heures(agent, date(2026, 11, 4), 20, (22, 30))
        self.heures(agent, date(2026, 11, 15), 9, 12)
        self.heures(agent, date(2026, 11, 8), 9, (10, 15))
        p = self.verifier(agent, ["19.50", "15.00", "22.50", "9.38"], "1088.18")
        self.assertEqual(str(p.heures_sup), "66.38")
        self.assertEqual(
            [(h.tranche, h.minutes, h.majoration) for h in p.heures],
            [("jour", 240, 30), ("nuit", 150, 60), ("repos", 180, 100), ("ferie", 75, 100)],
        )

    def test_v3_another_grade(self):
        agent = self.engager(self.eb)
        self.heures(agent, date(2026, 11, 3), 14, 18)
        self.verifier(agent, ["25.00"], "1205.00")

    def test_v4_a_promotion_counts_from_the_next_month(self):
        agent = self.engager()
        self.classer(agent, self.eb, self.N16)
        self.heures(agent, date(2026, 11, 20), 14, 18)
        self.heures(agent, date(2026, 12, 3), 14, 18)
        self.verifier(agent, ["19.50"], "1115.69")
        self.assertEqual(str(self.un(agent, DEC).heures_sup), "25.00")

    def test_a_new_value_counts_from_the_next_month(self):
        agent = self.engager()
        self.heures(agent, date(2026, 11, 20), 14, 18)
        self.heures(agent, date(2026, 12, 3), 14, 18)
        self.fermer(self.majorations["jour"], self.N16, taux=50)
        self.fermer(Parametre.objects.get(cle=Cle.HEURES_JOUR_PAIE), self.N16, valeur=10)
        self.assertEqual(str(self.un(agent).heures_sup), "19.50")
        self.assertEqual(str(self.un(agent, DEC).heures_sup), "18.00")  # 3 USD an hour, + 50 %

    def test_what_is_missing_stops_those_with_overtime_only(self):
        agent, autre = self.engager(), self.engager()
        self.heures(agent, date(2026, 11, 3), 17, 21)

        def verifier(*raisons):
            p = self.un(agent)
            self.assertEqual((p.problemes, p.heures_sup, p.net), (list(raisons), None, None))
            self.assertEqual(str(self.un(autre).net), "1021.80")

        nuit = "Pas de majoration « Nuit » au 01/11/2026."
        self.fermer(self.majorations["nuit"], NOV)
        self.fermer(self.majorations["repos"], NOV)  # no hours on a Sunday: not told
        verifier(nuit)
        self.fermer(Parametre.objects.get(cle=Cle.HEURES_JOUR_PAIE), NOV)
        item = rubrique("HS")
        item.date_fermeture = NOV
        item.save()
        p = self.un(agent)
        self.assertEqual(
            (p.problemes[0], len(p.problemes), p.problemes[2]),
            ("Aucune rubrique ouverte ne tient le rôle « Heures supplémentaires » au 01/11/2026.",
             3, nuit),
        )  # fmt: skip
        self.assertIn("Heures de travail d'un jour de paie", p.problemes[1])
        self.assertEqual(str(self.un(autre).net), "1021.80")

    def test_in_the_base_of_the_gross_total_only(self):
        """B9: an item of 10 % on « Total brut »."""
        item = RubriquePaie.objects.create(
            code="MUT", libelle="Mutuelle", libelle_en="Mutual fund", nature="retenue",
            mode_calcul="taux_base", base="brut", ordre=35, date_ouverture=D2015,
        )  # fmt: skip
        enregistrer(item, {"date_effet": D2015, "taux": "10"}, None)
        agent = self.engager()
        self.heures(agent, date(2026, 11, 3), 14, 18)
        p = self.un(agent)
        self.assertEqual(
            [(c.rubrique.code, str(c.base)) for c in p.retenues],
            [("CNSS", "780.00"), ("IPR", "780.00"), ("SYN", "780.00"), ("MUT", "799.50")],
        )

    def test_a_last_night_after_the_exit_is_named(self):
        agent = self.engager()
        self.heures(agent, date(2026, 11, 30), 22, 5)
        self.sortir(agent, date(2026, 11, 30))
        for mois, reste in ((NOV, {}), (DEC, {agent.pk: 300})):
            variables = Variables(mois)
            payes = [p.agent.pk for p in calculer(mois, variables=variables)]
            self.assertEqual(variables.sans_service(payes), reste)


class RetenuesTests(RetenuesBase):
    """Deductions: N1 to N14, B4, B5."""

    def test_n1_n2_a_full_month(self):
        p = self.verifier(
            self.engager(), NOV, "780.00", "39.00", "93.60", "15.60", "148.20", "1021.80"
        )
        self.assertEqual(self.patronale(p), "101.40")
        self.verifier(
            self.engager(self.eb), NOV, "1000.00", "50.00", "150.00", "20.00", "220.00", "1180.00"
        )

    def test_n3_affiliation_pending(self):
        agent = self.engager(affilie=False)
        p = self.verifier(agent, NOV, "780.00", "0.00", "93.60", "15.60", "109.20", "1060.80")
        self.assertEqual((p.numero_cnss, p.retenues[0].en_attente), ("", True))
        self.assertEqual(self.patronale(p), "101.40")

    def test_n4_three_unjustified_days(self):
        agent = self.engager()
        self.absent(agent, date(2026, 11, 3), date(2026, 11, 5))
        p = self.verifier(agent, NOV, "690.00", "34.50", "82.80", "13.80", "236.10", "933.90")
        self.assertEqual(self.patronale(p), "89.70")

    def test_n5_unjustified_all_month(self):
        agent = self.engager()
        self.absent(agent, NOV, date(2026, 11, 30))
        self.verifier(agent, NOV, "0.00", "0.00", "0.00", "0.00", "910.00", "260.00")

    def test_n6_hired_in_the_month(self):
        agent = self.engager(debut=date(2027, 2, 15))
        self.verifier(agent, FEV, "420.00", "21.00", "50.40", "8.40", "79.80", "550.20")

    def test_n7_gone_in_the_month(self):
        agent = self.engager()
        self.sortir(agent, date(2026, 11, 10))
        self.verifier(agent, NOV, "270.00", "13.50", "27.00", "5.40", "45.90", "359.10")

    def test_n8_n11_promoted_then_absent(self):
        agent = self.engager()
        self.classer(agent, self.eb, self.N16)
        self.verifier(agent, NOV, "898.46", "44.92", "134.77", "17.97", "197.66", "1096.19")
        self.absent(agent, date(2026, 11, 17), date(2026, 11, 18))
        self.verifier(agent, NOV, "821.54", "41.08", "123.23", "16.43", "265.36", "1028.49")

    def test_n9_sickness_leaves_the_base_whole(self):
        agent = self.engager()
        self.absent(agent, date(2026, 11, 2), date(2026, 11, 6), self.maladie)
        self.verifier(agent, NOV, "780.00", "39.00", "93.60", "15.60", "148.20", "996.80")

    def test_n10_the_allowances_are_not_in_the_base(self):
        agent = self.famille(self.engager())
        self.verifier(agent, NOV, "780.00", "39.00", "93.60", "15.60", "148.20", "1091.80")

    def test_n12_the_limits_of_the_brackets(self):
        agent = self.engager()
        version = rubrique("SAL-BASE").baremes.get()
        for salaire, ipr in (("400.00", "40.00"), ("400.01", "48.00"),
                             ("800.00", "96.00"), ("800.01", "120.00")):  # fmt: skip
            montants = [{"grade": self.a.pk, "montant": salaire},
                        {"grade": self.b.pk, "montant": "1000"}]  # fmt: skip
            donnees = {"date_effet": D2015, "montants": montants}
            enregistrer(rubrique("SAL-BASE"), donnees, None, version)
            with self.subTest(salaire=salaire):
                self.assertEqual(str(self.un(agent).retenues[1].montant), ipr)

    def test_n13_the_start_of_the_affiliation(self):
        le_premier, le_deux = (self.engager(affilie=False) for _ in range(2))
        self.affilier(le_premier, NOV)
        self.affilier(le_deux, date(2026, 11, 2))
        self.assertEqual(str(self.un(le_premier).retenues[0].montant), "39.00")
        self.assertEqual(str(self.un(le_deux).retenues[0].montant), "0.00")
        self.assertEqual(str(self.un(le_deux, DEC).retenues[0].montant), "39.00")

    def test_n14_a_new_rate_in_the_month(self):
        agent = self.engager()
        self.taux("CNSS", "6", self.N16)
        self.assertEqual(len(self.un(agent).periodes), 1)
        self.assertEqual(str(self.un(agent).retenues[0].montant), "39.00")
        self.assertEqual(str(self.un(agent, DEC).retenues[0].montant), "46.80")

    def ajouter(self, code, base, ordre, jour=D2015) -> RubriquePaie:
        item = RubriquePaie.objects.create(
            code=code, libelle=code, nature="retenue", mode_calcul="taux_base", base=base,
            ordre=ordre, date_ouverture=jour,
        )  # fmt: skip
        self.taux(code, "1", jour)
        return item

    def test_an_added_deduction(self):
        """B4: on the gross total less the unpaid absence, in the order of the items."""
        agent = self.famille(self.engager())
        self.absent(agent, date(2026, 11, 3), date(2026, 11, 5))
        item = self.ajouter("MUT", "brut", 15)
        self.ajouter("TARD", "salaire_base", 16, self.N16)
        p = self.un(agent)
        self.assertEqual(
            [(c.rubrique.code, str(c.base), str(c.montant)) for c in p.retenues],
            [("CNSS", "690.00", "34.50"), ("MUT", "760.00", "7.60"), ("IPR", "690.00", "82.80"),
             ("SYN", "690.00", "13.80")],
        )  # fmt: skip
        self.assertEqual(
            [c.rubrique.code for c in self.un(agent, DEC).retenues],
            ["CNSS", "MUT", "TARD", "IPR", "SYN"],
        )
        item.date_fermeture = NOV
        item.save()
        self.assertEqual(len(self.un(agent).retenues), 3)

    def test_what_is_missing(self):
        """B5."""
        agent = self.engager()
        rubrique("CNSS-P").baremes.all()._raw_delete("default")
        p = self.verifier(agent, NOV, "780.00", "39.00", "93.60", "15.60", "148.20", "1021.80")
        self.assertEqual((p.patronales[0].taux, p.patronales[0].montant), (None, None))
        rubrique("IPR").baremes.get().tranches.all()._raw_delete("default")
        for code in ("SYN", "CNSS", "IPR"):
            rubrique(code).baremes.all()._raw_delete("default")
        p = self.un(agent)
        self.assertEqual(
            p.problemes,
            [
                "Pas de taux « Cotisation CNSS » au 01/11/2026.",
                "Pas de tranches « Impôt professionnel sur les rémunérations » au 01/11/2026.",
                "Pas de taux « Cotisation syndicale » au 01/11/2026.",
            ],
        )
        self.assertEqual((p.net, p.total_retenues, p.base_cotisations, p.retenues),
                         (None, None, None, []))  # fmt: skip
        for code in ("SYN", "CNSS", "IPR"):
            item = rubrique(code)
            item.date_fermeture = NOV
            item.save()
        self.assertEqual(
            self.un(agent).problemes,
            ["Aucune rubrique ouverte ne tient le rôle « CNSS » au 01/11/2026.",
             "Aucune rubrique ouverte ne tient le rôle « IPR » au 01/11/2026."],
        )  # fmt: skip


class ReleveTests(RetenuesBase):
    """Variable items: V17 to V20, B2, B3."""

    N3, N5 = date(2026, 11, 3), date(2026, 11, 5)

    def transmettre(self, mois=NOV):
        return transmettre(mois, self.attache, self.chef_bureau)

    def net(self, agent, mois=NOV) -> str:
        return str(self.un(agent, mois).net)

    def annuler(self, absence):
        absences.annuler(absence, "Saisie par erreur.", self.attache)

    def test_v17_a_cancelled_absence_no_longer_moves_the_month(self):
        agent, provisoire = self.engager(), self.engager()
        absence = self.absent(agent, self.N3, self.N5)
        self.annuler(self.absent(provisoire, self.N3, self.N5))
        self.assertEqual((self.net(agent), self.net(provisoire)), ("933.90", "1021.80"))
        self.transmettre()
        self.annuler(absence)
        self.assertEqual((self.net(agent), self.net(provisoire)), ("933.90", "1021.80"))
        p = self.un(agent)
        self.assertEqual([(a["type_nom"], a["jours"]) for a in p.absences],
                         [("Absence injustifiée", 3)])  # fmt: skip

    def test_v18_v19_what_is_late_is_shown_with_the_next_month(self):
        agent = self.engager()
        self.transmettre()
        self.absent(agent, self.N3, self.N5)
        self.heures(agent, date(2026, 11, 12), 14, 18)
        self.assertEqual(self.net(agent), "1021.80")
        self.assertEqual(Variables(NOV).minutes, {})
        self.assertEqual(self.un(agent, DEC).corrections, [])
        self.transmettre(DEC)
        p = self.un(agent, DEC)
        self.assertEqual(str(p.net), "1021.80")
        self.assertEqual(
            [(c.mois, c.jours, c.minutes) for c in p.corrections],
            [(NOV, {"non_remuneree": 3}, {"jour": 240})],
        )

    def test_v20_gone_in_the_month_and_absent_on_every_day(self):
        agent = self.engager()
        self.sortir(agent, date(2026, 11, 10))
        self.absent(agent, NOV, date(2026, 11, 10))
        for transmis in (False, True):
            if transmis:
                self.transmettre()
            p = self.un(agent)
            self.assertEqual((p.jours_dus, p.jours_absence, str(p.net)), (9, 9, "90.00"))

    def test_the_source_of_the_month(self):
        self.assertEqual(Variables(NOV).source, Source.PROVISOIRE)
        releve = soumettre_releve(NOV, self.attache)
        self.assertEqual(Variables(NOV).source, Source.PROVISOIRE)
        services.rejeter(releve.operation, self.chef_bureau, "À refaire avec les absences.")
        self.assertEqual(Variables(NOV).source, Source.PROVISOIRE)
        self.transmettre()
        sources = [Variables(mois).source for mois in (date(2026, 10, 1), NOV, DEC)]
        self.assertEqual(sources, [Source.ANTERIEUR, Source.VALIDE, Source.PROVISOIRE])

    def test_the_statement_changes_no_figure(self):
        """B2: over a full month, a promotion, a hire and an exit, with both kinds of absence."""
        agents = [self.engager() for _ in range(3)]
        agents.append(self.engager(debut=date(2026, 11, 10)))
        self.classer(agents[1], self.eb, self.N16)
        self.sortir(agents[2], date(2026, 11, 24))
        for agent in agents:
            self.absent(agent, date(2026, 11, 11), date(2026, 11, 13))
            self.absent(agent, date(2026, 11, 17), date(2026, 11, 19), self.maladie)
            self.heures(agent, date(2026, 11, 20), 16, 22)

        def lire():
            return [
                (p.agent.pk, p.effets, p.absences, p.periodes, p.problemes, p.net)
                for p in calculer(NOV)
            ], Variables(NOV).minutes

        avant = lire()
        self.assertEqual(avant[1][agents[0].pk], {"jour": 180, "nuit": 180})
        self.transmettre()
        self.assertEqual(lire(), avant)

    def test_only_validated_overtime_counts(self):
        agent = self.engager()
        for debut, statut in ((10, S.BROUILLON), (14, S.SOUMISE), (18, S.REJETEE)):
            self.heures(agent, self.N3, debut, debut + 4,
                        **self.operation_de(agent, TypeOperation.HEURES_SUP, statut))  # fmt: skip
        self.heures(agent, self.N5, 14, 18, date_annulation=timezone.now(),
                    motif_annulation="Erreur")  # fmt: skip
        self.assertEqual(Variables(NOV).minutes, {})


class CarriereTests(RetenuesBase):
    """Variable items: V5 to V16, B6, B7, B10."""

    FIN = date(2026, 11, 30)

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.bareme("INT", a="130", b="200")
        cls.type_sanction = TypeSanction.objects.create(
            code="TRET", nom="Retenue sur traitement", type_document=cls.dec, retenue=True,
            date_ouverture=D2015,
        )  # fmt: skip

    def interim(self, agent, debut=NOV, fin=FIN, unite=None, statut=None) -> Interim:
        """Of a vacant post; validated unless a status is given."""
        extra = self.operation_de(agent, TypeOperation.INTERIM, statut or S.VALIDEE)
        return Interim.objects.create(
            agent=agent, unite=unite or self.baut, fonction=self.f_cb, date_debut=debut,
            date_fin=fin, **self.DECISION, **extra,
        )  # fmt: skip

    def sanction(self, agent, taux, mois=1, effet=NOV, statut=None) -> Sanction:
        extra = self.operation_de(agent, TypeOperation.SANCTION, statut or S.VALIDEE)
        return Sanction.objects.create(
            agent=agent, type=self.type_sanction, date_effet=effet, motif="Retards répétés",
            taux_retenue=taux, mois_retenue=mois, **self.DECISION, **extra,
        )  # fmt: skip

    def verifier(self, agent, net, mois=NOV, interims=(), decisions=()):
        p = self.un(agent, mois)
        self.assertEqual(p.problemes, [])
        self.assertEqual([(i.jours, str(i.montant)) for i in p.interims], list(interims))
        self.assertEqual([str(d.montant) for d in p.decisions], list(decisions))
        self.assertEqual(str(p.net), net)
        return p

    def test_v5_interim_all_month(self):
        agent = self.engager()
        self.interim(agent, date(2026, 10, 12), date(2027, 1, 15))
        p = self.verifier(agent, "1151.80", interims=[(26, "130.00")])
        self.assertEqual((str(p.total_brut), str(p.base_cotisations)), ("910.00", "780.00"))

    def test_v6_v7_part_of_the_month_then_all_of_it(self):
        agent = self.engager()
        self.interim(agent, self.N16, self.FIN)
        self.verifier(agent, "1086.80", interims=[(13, "65.00")])
        self.interim(agent, NOV, date(2026, 11, 14), self.drh)
        self.verifier(agent, "1151.80", interims=[(26, "130.00")])

    def test_v8_promoted_during_the_interim(self):
        agent = self.engager()
        self.classer(agent, self.eb, self.N16)
        self.interim(agent)
        p = self.verifier(agent, "1263.88", interims=[(12, "60.00"), (14, "107.69")])
        self.assertEqual(str(p.prime_interim), "167.69")

    def test_v9_an_absence_leaves_it_whole(self):
        agent = self.engager()
        self.absent(agent, date(2026, 11, 3), date(2026, 11, 5))
        self.interim(agent)
        self.verifier(agent, "1063.90", interims=[(26, "130.00")])

    def test_v10_hired_in_the_month(self):
        debut = date(2027, 2, 15)
        agent = self.engager(debut=debut)
        self.interim(agent, debut, date(2027, 2, 28))
        self.verifier(agent, "620.20", FEV, interims=[(14, "70.00")])

    def test_a_long_month_never_gives_more_than_its_days_due(self):
        agent = self.engager()
        self.interim(agent, date(2026, 12, 2), date(2026, 12, 31))
        self.assertEqual(self.un(agent, DEC).interims[0].jours, 25)
        self.classer(agent, self.eb, date(2026, 12, 31))
        self.assertEqual(sum(i.jours for i in self.un(agent, DEC).interims), 25)

    def test_v11_a_rate_all_month(self):
        agent = self.engager()
        self.sanction(agent, 10, mois=2)
        p = self.verifier(agent, "943.80", decisions=["78.00"])
        self.assertEqual((str(p.total_retenues), p.decisions[0].jours), ("226.20", 26))
        self.assertEqual(p.decisions[0].au, date(2026, 12, 31))
        self.verifier(agent, "943.80", DEC, decisions=["78.00"])
        self.verifier(agent, "1021.80", date(2027, 1, 1))

    def test_v12_shared_between_two_months(self):
        agent = self.engager()
        self.sanction(agent, 10, effet=self.N16)
        for mois in (NOV, DEC):
            self.verifier(agent, "982.80", mois, decisions=["39.00"])

    def test_v13_the_days_of_absence_are_not_withheld_twice(self):
        agent = self.engager()
        self.absent(agent, date(2026, 11, 3), date(2026, 11, 5))
        self.sanction(agent, 10, mois=2)
        self.verifier(agent, "864.90", decisions=["69.00"])

    def test_v14_the_net_pay_stays_above_zero(self):
        agent = self.engager()
        self.sanction(agent, 100)
        p = self.verifier(agent, "390.00", decisions=["631.80"])
        self.assertTrue(p.decisions[0].reduite)
        self.sanction(agent, 10)  # nothing is left for a second one
        self.verifier(agent, "390.00", decisions=["631.80", "0.00"])

    def test_v15_two_at_once(self):
        agent = self.engager()
        self.sanction(agent, 10)
        self.sanction(agent, 20)
        p = self.verifier(agent, "787.80", decisions=["78.00", "156.00"])
        self.assertFalse(any(d.reduite for d in p.decisions))

    def test_v16_over_a_promotion(self):
        agent = self.engager()
        self.classer(agent, self.eb, self.N16)
        self.sanction(agent, 10)
        self.verifier(agent, "1006.34", decisions=["89.85"])
        # With two days of absence after the 16th: 10 % of the salary really paid.
        self.absent(agent, date(2026, 11, 17), date(2026, 11, 18))
        p = self.un(agent)
        self.assertEqual((str(p.base_cotisations), str(p.decisions[0].montant)),
                         ("821.54", "82.15"))  # fmt: skip

    def test_absent_all_month_nothing_is_left_to_withhold(self):
        agent = self.engager()
        self.absent(agent, NOV, self.FIN)
        self.sanction(agent, 50)
        self.verifier(agent, "260.00")

    def test_only_the_validated_ones_count(self):
        agent = self.engager()
        for n, statut in enumerate((S.BROUILLON, S.SOUMISE, S.REJETEE)):
            debut = NOV + timedelta(days=7 * n)
            self.interim(agent, debut, debut + timedelta(days=6), statut=statut)
            self.sanction(agent, 10, statut=statut)
        self.verifier(agent, "1021.80")

    def test_what_is_missing_stops_those_concerned_only(self):
        interimaire, sanctionne, autre = (self.engager() for _ in range(3))
        self.interim(interimaire)
        self.sanction(sanctionne, 10)
        neuf = grade("GC", self.a.categorie, 3)
        for code in ("SAL-BASE", "TRA", "LOG"):
            enregistrer(
                rubrique(code),
                {"date_effet": NOV, "montants": [
                    {"grade": g.pk, "montant": "780"} for g in (self.a, self.b, neuf)
                ]},
                None,
            )  # fmt: skip
        self.classer(interimaire, echelon(neuf, 1), NOV)
        item = rubrique("DEC")
        item.date_fermeture = self.N16
        item.save()
        raisons = [self.un(agent).problemes for agent in (interimaire, sanctionne, autre)]
        self.assertEqual(
            raisons,
            [
                ["Pas de montant « Prime d'intérim » pour le grade GC au 02/11/2026."],
                [SANS_RUBRIQUE.format(role="Retenue sur décision", jour="16/11/2026")],
                [],
            ],
        )

    def test_the_net_pay_over_every_mix(self):
        """B10: un() checks the sum and that the net pay is never below zero."""
        cas = product((0, 3, 25), (False, True), ("", "entree", "sortie", "grade"), (0, 60, 100))
        for n, (absence, maladie, mouvement, taux) in enumerate(cas):
            agent = self.engager(debut=date(2026, 11, 10) if mouvement == "entree" else D2015)
            if mouvement == "grade":
                self.classer(agent, self.eb, self.N16)
            if mouvement == "sortie":
                self.sortir(agent, date(2026, 11, 24))
            if absence:
                du = 10 if mouvement == "entree" else 2
                au = min(du + absence - 1, 24 if mouvement == "sortie" else 30)
                self.absent(agent, date(2026, 11, du), date(2026, 11, au))
            if maladie and absence < 25:
                self.absent(agent, date(2026, 11, 17), date(2026, 11, 20), self.maladie)
            if taux:
                self.sanction(agent, taux, effet=date(2026, 11, 10 + n % 12))
                self.sanction(agent, 30, effet=date(2026, 11, 10))
            if n % 5 == 0:  # each its own vacant post
                self.interim(agent, date(2026, 11, 10), date(2026, 11, 20),
                             unite(f"U{n}", "bureau", self.scar))  # fmt: skip
        for p in calculer(NOV):
            if p.problemes:
                continue
            self.assertEqual(p.net, p.total_brut + p.logement + p.transport - p.total_retenues)
            self.assertGreaterEqual(p.net, p.logement + p.transport - p.retenue)
            self.assertGreaterEqual(p.net, 0)
            self.assertLessEqual(p.retenue_decision, p.base_cotisations)


class MigrationDecisionTests(Base):
    """Validation 5: the item, unless its code or its role is taken."""

    def test_created_once_and_never_over_another(self):
        from django.apps import apps

        migration = import_module("apps.paie.migrations.0012_rubrique_decision")
        item = rubrique("DEC")
        self.assertEqual((item.role, item.nature, item.ordre), ("decision", "retenue", 35))
        RubriquePaie._base_manager.filter(pk=item.pk).update(
            libelle="Décharge", role="", mode_calcul="montant_saisi"
        )
        migration.creer(apps, None)
        self.assertEqual(rubrique("DEC").libelle, "Décharge")
        RubriquePaie._base_manager.filter(pk=item.pk).update(
            code="RSD", role="decision", mode_calcul="calcule"
        )
        migration.creer(apps, None)
        self.assertFalse(RubriquePaie.objects.filter(code="DEC").exists())


class ServiceTests(Base):
    """B1, B2: the same rule as Agent.statut_au()."""

    def test_the_days_agree_with_the_status(self):
        def j(n):
            return date(2026, 11, n)

        engage = self.engager(debut=j(12))
        fini = self.engager(fin=j(12))
        entre_deux = self.engager(fin=j(9))
        Contrat.objects.create(agent=entre_deux, type_contrat=self.cdi, date_debut=j(17))
        suspendu = self.engager()
        self.suspendre(suspendu, j(5), j(10))  # past its end, until a return
        revenu = self.engager()
        periode = self.suspendre(revenu, j(5), j(10))
        Reprise.objects.create(agent=revenu, suspension=periode, date_reprise=j(19))
        sorti = self.engager()
        self.sortir(sorti, j(19))
        en_attente = self.engager()

        def pending(type_operation):
            return {**self.operation_de(en_attente, type_operation, S.SOUMISE), **self.DECISION}

        self.suspendre(
            en_attente,
            j(5),
            j(10),
            **pending(TypeOperation.DISPONIBILITE),
        )
        self.sortir(en_attente, j(20), **pending(TypeOperation.SORTIE))
        agents = [engage, fini, entre_deux, suspendu, revenu, sorti, en_attente]
        service = JoursDeService(NOV, j(30), [a.pk for a in agents])
        attendus = [19, 12, 23, 4, 16, 19, 30]
        for agent, attendu in zip(agents, attendus, strict=True):
            relu = Agent.objects.get(pk=agent.pk)
            jours = [NOV + timedelta(days=n) for n in range(30)]
            trouves = [service.en_service(agent.pk, jour) for jour in jours]
            with self.subTest(agent=agents.index(agent)):
                self.assertEqual(
                    trouves, [relu.statut_au(jour) == StatutAgent.ACTIF for jour in jours]
                )
                self.assertEqual(sum(trouves), attendu)

    def test_out_of_service_all_month_is_left_out(self):
        parti, futur = self.engager(), self.engager(debut=DEC)
        dimanche = self.engager(debut=date(2026, 11, 29), fin=date(2026, 11, 29))
        self.sortir(parti, date(2026, 10, 31))
        for agent in (parti, futur, dimanche):
            self.assertIsNone(self.un(agent))


class PeriodesTests(Base):
    """B4, B8."""

    def test_a_new_scale_splits_the_month_a_new_echelon_does_not(self):
        agent = self.engager()
        self.classer(agent, self.ea2, date(2026, 11, 10))
        self.assertEqual(len(self.un(agent).periodes), 1)
        self.bareme("TRA", date(2026, 11, 16), a="260", b="100")
        p = self.un(agent)
        self.assertEqual([x.jours_dus for x in p.periodes], [12, 14])
        self.assertEqual((str(p.salaire_base), str(p.transport)), ("780.00", "200.00"))

    def test_on_a_tie_the_latest_period_takes_the_difference(self):
        agent = self.engager()
        self.classer(agent, self.eb, date(2027, 2, 15))  # 12 and 12 of 24
        self.assertEqual([x.jours_dus for x in self.un(agent, FEV).periodes], [12, 14])

    def test_a_pending_promotion_changes_nothing(self):
        agent = self.engager()
        attente = self.operation_de(agent, TypeOperation.PROMOTION, S.SOUMISE)
        self.classer(agent, self.eb, date(2026, 11, 16), **attente, **self.DECISION)
        self.assertEqual(str(self.un(agent).salaire_base), "780.00")

    def test_absences_over_two_periods_and_never_beyond_the_days_due(self):
        agent = self.engager()
        self.classer(agent, self.eb, date(2026, 12, 16))  # 13 and 14 of 27: 13 and 13 due
        self.absent(agent, date(2026, 12, 16), date(2026, 12, 31))
        p = self.un(agent, DEC)
        self.assertEqual([x.jours_dus for x in p.periodes], [13, 13])
        self.assertEqual([x.jours_absence for x in p.periodes], [1, 13])
        self.assertEqual(p.jours_absence, 14)

    def test_the_amounts_are_those_of_valeur_au(self):
        self.bareme("SAL-BASE", date(2026, 11, 16), a="800", b="1100")
        lus = Montants(["salaire_base", "transport"], date(2026, 11, 30))
        for jour in (date(2014, 12, 31), D2015, date(2026, 11, 15), date(2026, 11, 16)):
            for role, code in (("salaire_base", "SAL-BASE"), ("transport", "TRA")):
                for g in (self.a, self.b):
                    with self.subTest(jour=jour, code=code, grade=g.code):
                        self.assertEqual(
                            lus.lire(role, jour, g)[0], valeur_au(rubrique(code), jour, g)
                            if jour >= D2015 else None,
                        )  # fmt: skip


class AbsencesTests(Base):
    """B5, B6."""

    def test_the_days_are_those_of_the_monthly_statement(self):
        seul, mixte, plein, presque = (self.engager() for _ in range(4))
        self.absent(seul, date(2026, 11, 6), date(2026, 11, 10))
        self.absent(mixte, NOV, date(2026, 11, 10), self.maladie)
        self.absent(mixte, date(2026, 11, 11), date(2026, 11, 30))
        self.absent(plein, NOV, date(2026, 11, 16), self.maladie)
        self.absent(plein, date(2026, 11, 17), date(2026, 11, 30))
        self.absent(presque, NOV, date(2026, 11, 28))
        releve = decompte(NOV, NOV)[NOV]
        for agent in (seul, mixte, plein, presque):
            with self.subTest(agent=agent.matricule):
                self.assertEqual(
                    self.un(agent).effets, {e: c.jours for e, c in releve[agent.pk].items()}
                )
        self.assertEqual(self.un(mixte).effets, {"transport_retenu": 8, "non_remuneree": 18})

    def test_what_deducts_nothing(self):
        agent = self.engager()
        self.absent(agent, date(2026, 11, 3), type_=self.permise)
        self.absent(agent, date(2026, 11, 4), date_annulation=timezone.now(),
                    motif_annulation="Erreur")  # fmt: skip
        self.absent(agent, date(2026, 11, 5),
                    **self.operation_de(agent, TypeOperation.ABSENCE, S.SOUMISE))  # fmt: skip
        self.absent(agent, date(2026, 11, 8))  # a Sunday
        self.absent(agent, date(2026, 11, 9), date(2026, 11, 10), self.maladie)
        self.absent(agent, date(2026, 11, 26), date(2026, 11, 30))
        self.sortir(agent, date(2026, 11, 24))
        p = self.un(agent)
        self.assertEqual(p.effets, {"transport_retenu": 2})
        self.assertEqual((p.jours_absence, str(p.retenue)), (0, "0.00"))
        self.assertEqual([li["type_nom"] for li in p.absences], ["Maladie"])


class ManquesTests(Base):
    """B7: a reason, never a silent zero."""

    def sans_montant(self, agent, *raisons):
        p = self.un(agent)
        self.assertEqual(p.problemes, list(raisons))
        self.assertEqual((p.salaire_base, p.transport, p.retenue, p.prestation), (None,) * 4)

    def test_no_grade_and_no_amount(self):
        self.sans_montant(self.attache.agent, "Aucun classement au 02/11/2026.")
        neuf = grade("GC", self.a.categorie, 3)
        agent = self.engager(echelon(neuf, 1))
        self.sans_montant(
            agent,
            "Pas de montant « Salaire de base » pour le grade GC au 02/11/2026.",
            "Pas de montant « Transport » pour le grade GC au 02/11/2026.",
            "Pas de montant « Logement » pour le grade GC au 02/11/2026.",
            "Pas de montant « Prime d'ancienneté » pour le grade GC au 02/11/2026.",
        )

    def test_no_item(self):
        agent = self.engager()
        for code in ("TRA", "ABS"):
            item = rubrique(code)
            item.date_fermeture = date(2026, 11, 10)
            item.save()
        self.sans_montant(
            agent, "Aucune rubrique ouverte ne tient le rôle « Transport » au 10/11/2026."
        )
        self.absent(agent, date(2026, 11, 12))
        self.assertEqual(len(self.un(agent).problemes), 2)

    def test_an_amount_of_zero_is_a_value(self):
        self.bareme("TRA", NOV, a="0", b="100")
        p = self.un(self.engager())
        self.assertEqual((p.problemes, str(p.transport), str(p.prestation)),
                         ([], "0.00", "780.00"))  # fmt: skip


class RequetesTests(Base):
    """B9."""

    def test_the_same_number_of_queries_whatever_the_agents(self):
        def compte():
            with CaptureQueriesContext(connection) as requetes:
                calculer(NOV)
            return len(requetes)

        self.bareme("INT", a="130", b="200")
        for tranche in ("jour", "nuit"):
            MajorationHeures.objects.create(tranche=tranche, taux=30, date_ouverture=D2015)
        type_sanction = TypeSanction.objects.create(
            code="TRET", nom="Retenue", type_document=self.dec, retenue=True, date_ouverture=D2015
        )

        def varier(agent, n):
            """Overtime, an interim and a sanction (variable items B12)."""
            self.heures(agent, date(2026, 11, 5), 17, 21)
            Interim.objects.create(
                agent=agent, unite=unite(f"U{n}", "bureau", self.scar), fonction=self.f_cb,
                date_debut=NOV, date_fin=DEC, **self.DECISION,
            )  # fmt: skip
            Sanction.objects.create(
                agent=agent, type=type_sanction, date_effet=NOV, motif="Retards",
                taux_retenue=10, mois_retenue=2, **self.DECISION,
            )  # fmt: skip

        premier = self.famille(self.engager())
        self.absent(premier, date(2026, 11, 3))
        varier(premier, 0)
        avant = compte()
        for n in range(1, 19):
            agent = self.famille(self.engager(self.eb))
            varier(agent, n)
            AffiliationCNSS.objects.create(
                agent=agent, numero=f"N {agent.pk}", date_affiliation=D2015
            )
            self.absent(agent, date(2026, 11, 3))
            self.finir(agent.conjoints.get(), date(2026, 10, 5), FinDependance.Motif.DECES)
        self.assertEqual(compte(), avant)
        transmettre(NOV, self.attache, self.chef_bureau)
        self.assertLessEqual(compte(), avant)


class MigrationTests(Base):
    """B10."""

    def setUp(self):
        self.apps = MigrationLoader(connection).project_state().apps

    def test_transport_has_its_role_and_keeps_its_scales(self):
        tra = rubrique("TRA")
        self.assertEqual((tra.mode_calcul, tra.role, tra.genre_bareme),
                         ("calcule", "transport", "par_grade"))  # fmt: skip
        migration.retirer_le_role(self.apps, None)
        self.assertEqual(rubrique("TRA").mode_calcul, "bareme_grade")
        migration.donner_le_role(self.apps, None)
        self.assertEqual(rubrique("TRA").role, "transport")
        self.assertEqual(valeur_au(rubrique("TRA"), NOV, self.a), Decimal("130.00"))

    def test_a_changed_item_is_left(self):
        tra = rubrique("TRA")
        tra.mode_calcul, tra.role = "montant_saisi", ""
        tra.save()
        migration.donner_le_role(self.apps, None)
        self.assertEqual(rubrique("TRA").mode_calcul, "montant_saisi")


class MigrationLogementTests(Base):
    """Housing B6."""

    def setUp(self):
        self.apps = MigrationLoader(connection).project_state().apps

    def test_housing_has_its_role_and_keeps_its_scales(self):
        log = rubrique("LOG")
        self.assertEqual((log.mode_calcul, log.role, log.genre_bareme),
                         ("calcule", "logement", "par_grade"))  # fmt: skip
        migration_logement.retirer_le_role(self.apps, None)
        self.assertEqual(rubrique("LOG").mode_calcul, "bareme_grade")
        self.assertEqual(rubrique("TRA").role, "transport")
        migration_logement.donner_le_role(self.apps, None)
        self.assertEqual(rubrique("LOG").role, "logement")
        self.assertEqual(valeur_au(rubrique("LOG"), NOV, self.a), Decimal("260.00"))

    def test_a_changed_item_is_left(self):
        log = rubrique("LOG")
        log.mode_calcul, log.role = "montant_saisi", ""
        log.save()
        migration_logement.donner_le_role(self.apps, None)
        self.assertEqual(rubrique("LOG").mode_calcul, "montant_saisi")


class ApiTests(Base):
    """D11 to D14, S4, P1 to P4."""

    URL = "/api/paie/calcul/"
    LECTEURS = ("Rémunération", "Chef de service — Rémunération", "Direction RH")

    def setUp(self):
        self.periode = PeriodePaie.objects.create(mois=NOV)

    def lire(self, user, suite="?mois=2026-11"):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client.get(self.URL + suite)

    def compte(self, groupe):
        user = get_user_model().objects.create_user(f"u-{groupe}", password="x")
        user.groups.set(Group.objects.filter(name=groupe))
        return user

    def test_the_list_its_totals_and_the_detail(self):
        # Eight completed years, then less than one.
        agent = self.engager(debut=date(2018, 11, 1))
        autre = self.engager(self.eb, debut=date(2026, 6, 1))
        self.famille(agent)
        AffiliationCNSS.objects.create(agent=agent, numero="01-234", date_affiliation=D2015)
        self.absent(agent, date(2026, 11, 3), date(2026, 11, 5))
        self.maladie.effet_paie = "retenue_salaire"  # as the type « Maladie »
        self.maladie.save()
        self.absent(agent, date(2026, 11, 9), type_=self.maladie)
        user = self.compte("Rémunération")
        corps = self.lire(user).json()
        lignes = {li["agent"]: li for li in corps["agents"]}
        self.assertEqual(lignes[agent.pk], {
            "agent": agent.pk, "matricule": agent.matricule, "agent_nom": "Paye", "grade": "GA",
            "jours_dus": 26, "jours_absence": 3, "jours_sans_transport": 1,
            "salaire_base": "780.00", "prime_anciennete": "52.00", "prime_interim": "0.00",
            "heures_sup": "0.00", "allocations": "70.00",
            "prime_scolarite": "0.00", "autres_gains": "0.00", "total_brut": "902.00",
            "logement": "260.00", "transport": "125.00", "transport_retenu": "5.00",
            "autres_avantages": "0.00", "autres_retenues": "0.00", "rattrapage_cnss": "0.00",
            "retenue": "105.00", "prestation": "800.00", "problemes": [],
            "cnss_en_attente": False, "retenue_decision": "0.00", "total_retenues": "236.10",
            "total_rappels": "0.00", "retenue_trop_percu": "0.00", "retenue_prets": "0.00",
            "total_decompte": "0.00",
            "net": "1050.90",
        })  # fmt: skip
        self.assertEqual(lignes[autre.pk]["prestation"], "1100.00")
        sans_grade = lignes[self.juriste.agent.pk]
        self.assertEqual((sans_grade["prestation"], len(sans_grade["problemes"])), (None, 1))
        self.assertEqual((corps["mois"], corps["etat"], corps["problemes"]),
                         ("2026-11", "ouverte", len(lignes) - 2))  # fmt: skip
        self.assertEqual(corps["total"], {
            "salaire_base": "1780.00", "prime_anciennete": "52.00", "prime_interim": "0.00",
            "heures_sup": "0.00", "allocations": "70.00", "retenue_decision": "0.00",
            "prime_scolarite": "0.00", "autres_gains": "0.00", "total_brut": "1902.00",
            "autres_avantages": "0.00", "autres_retenues": "0.00", "rattrapage_cnss": "0.00",
            "logement": "560.00", "transport": "225.00", "transport_retenu": "5.00",
            "retenue": "105.00", "prestation": "1900.00", "total_retenues": "406.10",
            "total_rappels": "0.00", "retenue_trop_percu": "0.00", "retenue_prets": "0.00",
            "total_decompte": "0.00",
            "net": "2280.90",
        })  # fmt: skip
        # The other agent's affiliation is pending, and the employer share has no rate (D13).
        self.assertTrue(lignes[autre.pk]["cnss_en_attente"])
        self.assertEqual(corps["affiliations_en_attente"], len(lignes) - 1)
        self.assertEqual(
            [(r["code"], r["montant"]) for r in corps["retenues"] + corps["patronales"]],
            [("CNSS", "34.50"), ("IPR", "232.80"), ("SYN", "33.80"), ("CNSS-P", None),
             ("INPP", None), ("ONEM", None)],
        )  # fmt: skip

        detail = self.lire(user, f"{agent.pk}/?mois=2026-11").json()
        self.assertEqual(
            (detail["base"], detail["annees"], detail["jours_service"], detail["prestation"]),
            (26, 8, 25, "800.00"),
        )
        self.assertEqual(detail["periodes"], [{
            "du": "2026-11-02", "au": "2026-11-30", "grades": ["GA"],
            "salaire_mensuel": "780.00", "anciennete_annuelle": "6.50",
            "montant_enfant": "20.00", "montant_epouse": "30.00", "famille_mensuelle": "70.00",
            "logement_mensuel": "260.00", "transport_mensuel": "130.00", "jours_service": 25,
            "jours_dus": 26, "jours_absence": 3, "jours_sans_transport": 1,
            "salaire_base": "780.00", "prime_anciennete": "52.00", "allocations": "70.00",
            "logement": "260.00",
            "transport": "125.00", "transport_retenu": "5.00", "retenue": "105.00",
        }])  # fmt: skip
        self.assertEqual((detail["numero_cnss"], detail["base_cotisations"]), ("01-234", "690.00"))
        self.assertEqual(detail["retenues"][0], {
            "code": "CNSS", "libelle": "Cotisation CNSS", "base": "690.00", "taux": "5.00",
            "montant": "34.50", "en_attente": False,
        })  # fmt: skip
        self.assertEqual(
            [(r["taux"], r["montant"]) for r in detail["retenues"][1:] + detail["patronales"]],
            [("12.00", "82.80"), ("2.00", "13.80"), *[(None, None)] * 3],
        )
        self.assertEqual(
            [(a["type_nom"], a["du"], a["jours"], a["effet"]) for a in detail["absences"]],
            [("Absence injustifiée", "2026-11-03", 3, "Non rémunérée"),
             ("Maladie", "2026-11-09", 1, "Transport non versé")],
        )  # fmt: skip

    def test_the_family_and_the_school_bonus(self):
        """Family S1: how many dependants, never their names."""
        agent = self.famille(self.engager(debut=date(2026, 6, 1)), enfants=7, epouse=False)
        self.engager(debut=date(2026, 6, 1))
        self.bareme("SCO", a="120", b="200")
        if not Parametre.objects.filter(cle=Cle.ENFANTS_MAX).exists():
            Parametre.objects.create(cle=Cle.ENFANTS_MAX, valeur=6, date_ouverture=D2015)
        user = self.compte("Direction RH")
        corps = self.lire(user).json()
        self.assertEqual((corps["scolarite"], corps["total"]["prime_scolarite"]), (False, "0.00"))
        detail = self.lire(user, f"{agent.pk}/?mois=2026-11").json()
        self.assertEqual(
            (detail["famille"], detail["scolarite"]),
            ({"au": "2026-11-01", "enfants": 7, "epouse": False}, None),
        )
        VersementScolarite.objects.create(periode=self.periode)
        corps = self.lire(user).json()
        self.assertTrue(corps["scolarite"])
        self.assertEqual(
            [corps["total"][champ] for champ in ("allocations", "prime_scolarite", "total_brut")],
            ["140.00", "720.00", "2420.00"],
        )
        reponse = self.lire(user, f"{agent.pk}/?mois=2026-11")
        self.assertEqual(
            reponse.json()["scolarite"], {"enfants": 6, "montant": "120.00", "grade": "GA"}
        )
        self.assertNotIn("Enfant", reponse.content.decode())

    def test_the_variables_and_nothing_of_the_sanction(self):
        """Variable items S1, S2, P1, P2."""
        self.bareme("INT", a="130", b="200")
        for tranche, taux in (("jour", 30), ("nuit", 60)):
            MajorationHeures.objects.create(tranche=tranche, taux=taux, date_ouverture=D2015)
        agent, parti = self.engager(debut=date(2026, 6, 1)), self.engager()
        Interim.objects.create(
            agent=agent, unite=self.baut, fonction=self.f_cb, date_debut=date(2026, 11, 16),
            date_fin=date(2026, 12, 31), **self.DECISION,
        )  # fmt: skip
        type_sanction = TypeSanction.objects.create(
            code="TSEC", nom="Faute confidentielle", type_document=self.dec, retenue=True,
            date_ouverture=D2015,
        )  # fmt: skip
        Sanction.objects.create(
            agent=agent, type=type_sanction, date_effet=DEC, motif="Motif confidentiel",
            taux_retenue=10, mois_retenue=2, reference_decision="DEC/SECRET/7",
            date_decision=date(2026, 10, 1),
        )  # fmt: skip
        transmettre(NOV, self.attache, self.chef_bureau)
        self.absent(agent, date(2026, 11, 3), date(2026, 11, 5))
        self.heures(agent, date(2026, 11, 6), 17, 20)
        self.heures(agent, date(2026, 12, 2), 17, 20)
        self.heures(parti, date(2026, 11, 30), 22, 5)
        self.sortir(parti, date(2026, 11, 30))
        PeriodePaie.objects.create(mois=DEC)
        user = self.compte("Rémunération")
        corps = self.lire(user, "?mois=2026-12").json()
        self.assertEqual(
            (corps["source"], corps["corrections"], corps["heures_sans_service"]),
            ("provisoire", 0,
             [{"agent": parti.pk, "matricule": parti.matricule, "agent_nom": "Paye",
               "minutes": 300}]),
        )  # fmt: skip
        self.assertEqual(self.lire(user).json()["source"], "valide")

        transmettre(DEC, self.attache, self.chef_bureau)
        reponse = self.lire(user, "?mois=2026-12")
        corps = reponse.json()
        ligne = next(li for li in corps["agents"] if li["agent"] == agent.pk)
        self.assertEqual(
            [ligne[c] for c in ("prime_interim", "heures_sup", "total_brut", "retenue_decision")],
            ["130.00", "15.75", "925.75", "78.00"],
        )
        self.assertEqual(
            [corps["total"][c] for c in ("prime_interim", "heures_sup", "retenue_decision")],
            ["130.00", "15.75", "78.00"],
        )
        self.assertEqual((corps["source"], corps["corrections"]), ("valide", 2))

        detail = self.lire(user, f"{agent.pk}/?mois=2026-12")
        corps = detail.json()
        self.assertEqual(
            (corps["source"], corps["taux_horaire"], corps["heures"]),
            ("valide", "3.7500", [
                {"tranche": "Jour ouvrable", "minutes": 120, "majoration": 30, "montant": "9.75"},
                {"tranche": "Nuit", "minutes": 60, "majoration": 60, "montant": "6.00"},
            ]),
        )  # fmt: skip
        self.assertEqual(corps["interims"], [{
            "du": "2026-12-01", "au": "2026-12-31", "mensuel": "130.00", "jours": 26,
            "montant": "130.00",
        }])  # fmt: skip
        self.assertEqual(corps["decisions"], [{
            "du": "2026-12-01", "au": "2027-01-31", "taux": 10, "jours": 26, "montant": "78.00",
            "reduite": False,
        }])  # fmt: skip
        self.assertEqual(corps["corrections"], [{
            "mois": "2026-11", "jours": [{"effet": "Non rémunérée", "jours": 3}],
            "heures": [{"tranche": "Jour ouvrable", "minutes": 120},
                       {"tranche": "Nuit", "minutes": 60}],
        }])  # fmt: skip
        for contenu in (reponse.content.decode(), detail.content.decode()):
            for secret in ("confidentiel", "SECRET", "TSEC", "anction"):
                self.assertNotIn(secret, contenu)
        # Rémunération still reads no sanction.
        for groupe in ("Rémunération", "Chef de service — Rémunération"):
            lecteur = user if groupe == "Rémunération" else self.compte(groupe)
            self.assertFalse(lecteur.has_perm("agents.view_sanction"), groupe)

    def test_the_months_refused(self):
        user = self.compte("Rémunération")
        self.assertEqual(self.lire(user, "").status_code, 400)
        self.assertEqual(self.lire(user, "?mois=2026-13").status_code, 400)
        self.assertEqual(self.lire(user, "?mois=2026-12").status_code, 404)
        self.assertEqual(self.lire(user, "999999/?mois=2026-11").status_code, 404)
        with patch.object(PeriodePaie, "etat", EtatPeriode.CLOTUREE):
            for suite in ("?mois=2026-11", f"{self.juriste.agent.pk}/?mois=2026-11"):
                response = self.lire(user, suite)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["mois"], [MOIS_CLOTURE])

    def test_who_reads(self):
        agent = self.engager()
        for groupe in GROUPS:
            user = self.compte(groupe)
            attendu = 200 if groupe in self.LECTEURS else 403
            for suite in ("?mois=2026-11", f"{agent.pk}/?mois=2026-11"):
                with self.subTest(groupe=groupe, suite=suite):
                    self.assertEqual(self.lire(user, suite).status_code, attendu)
        self.assertEqual(self.lire(None).status_code, 401)

    def test_nothing_is_written(self):
        self.engager()
        user = self.compte("Rémunération")
        client = APIClient()
        client.force_authenticate(user)
        for methode in ("post", "put", "patch", "delete"):
            self.assertEqual(getattr(client, methode)(self.URL).status_code, 405)
        with CaptureQueriesContext(connection) as requetes:
            self.lire(user)
        self.assertTrue(requetes.captured_queries)
        self.assertEqual(
            [q["sql"] for q in requetes if not q["sql"].lstrip().startswith("SELECT")], []
        )


@override_settings(DEBUG=True)
class DemoTests(TestCase):
    """Validation 5.3: the demo agents of the calculation, twice, whatever the day."""

    def test_refused_without_debug(self):
        with override_settings(DEBUG=False), self.assertRaises(CommandError):
            call_command("create_demo_calcul", stdout=StringIO())

    def test_a_hire_an_exit_and_a_promotion_with_absences(self):
        call_command("create_demo_users", password="demo-test", stdout=StringIO())
        call_command("create_demo_agents", stdout=StringIO())
        call_command("create_demo_baremes", stdout=StringIO())
        out = StringIO()
        # On the first of the month, everything is still to come.
        premier = timezone.localdate().replace(day=1)
        with patch("apps.paie.management.commands.create_demo_calcul.timezone") as horloge:
            horloge.localdate.return_value = premier
            call_command("create_demo_calcul", stdout=out)
        self.assertIn("calcul : 7 créés", out.getvalue())
        mois = {p.agent.matricule[6:10]: p for p in calculer(premier)}
        entree, sortie, promue, fete, mere, variables = (
            mois[n] for n in ("0018", "0019", "0020", "0021", "0022", "0023")
        )
        for p in (entree, sortie, promue, fete, mere, variables):
            self.assertEqual(p.problemes, [])
        self.assertLess(entree.jours_dus, 26)
        self.assertLess(sortie.jours_dus, 26)
        self.assertEqual((promue.jours_dus, len(promue.periodes)), (26, 2))
        self.assertEqual(promue.effets, {"non_remuneree": promue.jours_absence})
        self.assertGreater(promue.retenue, 0)
        # The sixth year, reached on the 20th, counts from the next month.
        self.assertEqual((entree.annees, fete.annees), (0, 5))
        self.assertGreater(promue.prime_anciennete, 0)
        self.assertEqual((mere.famille.enfants, str(mere.allocations)), (7, "140.00"))
        self.assertCountEqual([m for m, p in mois.items() if not p.numero_cnss], ["0018", "0024"])
        # The only one that stops the closing, this month and not the one before (payroll run).
        self.assertEqual([m for m, p in mois.items() if p.problemes], ["0024"])
        avant = (premier - timedelta(days=1)).replace(day=1)
        self.assertEqual([p.agent for p in calculer(avant) if p.problemes], [])
        # The interim covers part of the month, the deduction all of it.
        self.assertLess(variables.interims[0].jours, 20)
        self.assertGreater(variables.prime_interim, 0)
        self.assertEqual((variables.decisions[0].jours, variables.decisions[0].taux), (26, 10))
        # Overtime cannot be in the future: it comes once the first Thursday is over.
        self.assertEqual(variables.heures, [])
        call_command("create_demo_calcul", stdout=out)
        jeudi = premier + timedelta(days=(3 - premier.weekday()) % 7)
        if jeudi < timezone.localdate():
            p = calculer(premier, [variables.agent.pk])[0]
            self.assertEqual(p.problemes, [])
            self.assertGreater(p.heures_sup, 0)
        avant = EntreeAudit.objects.count()
        call_command("create_demo_calcul", stdout=out)
        self.assertIn("calcul : 0 créés, 0 numéros CNSS", out.getvalue())
        self.assertEqual(EntreeAudit.objects.count(), avant)
