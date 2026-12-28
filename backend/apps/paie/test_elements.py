"""The items added by Rémunération (typed items, specs/2026-12-15-typed-items). The expected amounts
of GradeTests, TauxTests and SaisieTests are the hand-worked ones of validation.md, written as they
are there and never computed here."""

from datetime import date
from io import StringIO
from itertools import product

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from apps.accounts.roles import GROUPS
from apps.agents.models import Agent, Classement, Sanction
from apps.audit.models import EntreeAudit
from apps.referentiels.models import TypeSanction
from apps.referentiels.test_classification import echelon, grade
from apps.validations import services
from apps.validations.models import StatutOperation as S
from apps.validations.models import TypeOperation

from . import periodes, saisies
from .baremes import enregistrer
from .elements import Saisies
from .models import PERIODE_CLOTUREE, SAISIE_MOTIF, SAISIE_POSITIVE, RubriquePaie, SaisiePaie
from .prestation import calculer
from .test_periodes import PaieHierarchie
from .test_prestation import D2015, DEC, FEV, NOV, RetenuesBase

NATURES = ("gain", "avantage_legal", "retenue", "cotisation_patronale")


class ElementsBase(RetenuesBase):
    @classmethod
    def item(cls, code, mode, nature="gain", ordre=50, debut=D2015, fin=None, **extra):
        return RubriquePaie.objects.create(
            code=code, libelle=f"Rubrique {code}", libelle_en=code, nature=nature,
            mode_calcul=mode, ordre=ordre, date_ouverture=debut, date_fermeture=fin, **extra,
        )  # fmt: skip

    def par_grade(self, code="FON", a="60", b="90", **extra) -> RubriquePaie:
        item = self.item(code, "bareme_grade", **extra)
        self.bareme(code, item.date_ouverture, a=a, b=b)
        return item

    def au_taux(self, code, taux, base="salaire_base", **extra) -> RubriquePaie:
        item = self.item(code, "taux_base", base=base, **extra)
        self.taux(code, taux, item.date_ouverture)
        return item

    def trois_jours(self, agent):
        self.absent(agent, date(2026, 11, 3), date(2026, 11, 5))

    def verifier(self, agent, net, montants, mois=NOV):
        """The net pay, and the amount of each added line in the order of the items."""
        p = self.un(agent, mois)
        self.assertEqual(p.problemes, [])
        self.assertEqual([str(e.montant) for e in p.elements], montants)
        self.assertEqual(str(p.net), net)
        return p


class GradeTests(ElementsBase):
    """B1: G1 to G7, and B4."""

    def test_g1_a_full_month(self):
        self.par_grade()
        p = self.verifier(self.engager(), "1081.80", ["60.00"])
        self.assertEqual((p.elements[0].jours, str(p.total_brut)), (26, "840.00"))

    def test_g2_promoted_in_the_month(self):
        self.par_grade()
        agent = self.engager()
        self.classer(agent, self.eb, self.N16)
        p = self.verifier(agent, "1172.34", ["27.69", "48.46"])
        self.assertEqual([e.jours for e in p.elements], [12, 14])
        self.assertEqual(p.elements[1].du, self.N16)

    def test_g3_an_absence_leaves_it_whole(self):
        self.par_grade()
        agent = self.engager()
        self.trois_jours(agent)
        self.verifier(agent, "993.90", ["60.00"])

    def test_g4_hired_in_the_month(self):
        self.par_grade()
        agent = self.engager(debut=date(2027, 2, 15))
        self.verifier(agent, "582.51", ["32.31"], FEV)

    def test_g5_open_during_the_month(self):
        self.par_grade(debut=self.N16)
        p = self.verifier(self.engager(), "1051.80", ["30.00"])
        self.assertEqual(p.elements[0].jours, 13)

    def test_g6_a_grade_at_zero_has_no_line(self):
        self.par_grade(a="0")
        agent = self.engager()
        self.verifier(agent, "1021.80", [])
        # Its days still count: the other grade gets no more than its own.
        self.classer(agent, self.eb, self.N16)
        self.assertEqual([e.jours for e in self.un(agent).elements], [14])

    def test_g7_a_deduction(self):
        self.par_grade(nature="retenue")
        p = self.verifier(self.engager(), "961.80", ["60.00"])
        self.assertEqual((str(p.total_retenues), str(p.total_brut)), ("208.20", "780.00"))

    def test_open_for_one_month_only(self):
        """D7."""
        self.par_grade(debut=NOV, fin=DEC)
        agent = self.engager()
        self.verifier(agent, "1081.80", ["60.00"])
        self.verifier(agent, "1021.80", [], DEC)

    def test_a_new_amount_applies_from_its_day(self):
        self.par_grade()
        self.bareme("FON", self.N16, a="120", b="90")
        p = self.verifier(self.engager(), "1114.11", ["27.69", "64.62"])
        self.assertEqual([e.jours for e in p.elements], [12, 14])

    def test_a_long_month_never_gives_more_than_its_days_due(self):
        self.par_grade(debut=date(2026, 12, 2))
        self.assertEqual(self.un(self.engager(), DEC).elements[0].jours, 25)


class TauxTests(ElementsBase):
    """B1: R1 to R7, and B4."""

    def test_r1_r2_on_the_base_salary_really_paid(self):
        self.au_taux("RES", "5")
        agent, absent = self.engager(), self.engager()
        self.trois_jours(absent)
        self.verifier(agent, "1060.80", ["39.00"])
        p = self.verifier(absent, "968.40", ["34.50"])
        self.assertEqual(str(p.elements[0].base), "690.00")

    def test_r3_r4_on_the_gross_total(self):
        """With a gain of 100, here per grade; T cases type it."""
        self.par_grade(a="100", ordre=90)
        self.au_taux("PCT", "10", "brut")
        agent = self.engager()
        p = self.verifier(agent, "1209.80", ["88.00", "100.00"])
        self.assertEqual(str(p.elements[0].base), "880.00")
        self.au_taux("MUT", "1", "brut", nature="retenue")
        p = self.verifier(agent, "1200.12", ["88.00", "100.00"])
        mutuelle = next(c for c in p.retenues if c.rubrique.code == "MUT")
        self.assertEqual((str(mutuelle.base), str(mutuelle.montant)), ("968.00", "9.68"))

    def test_r5_a_benefit_is_outside_the_gross_total(self):
        self.au_taux("AVN", "5", nature="avantage_legal")
        p = self.verifier(self.engager(), "1060.80", ["39.00"])
        self.assertEqual(str(p.total_brut), "780.00")

    def test_r6_two_gains_on_the_gross_total_never_count_each_other(self):
        self.au_taux("P10", "10", "brut", ordre=60)
        self.au_taux("P05", "5", "brut", ordre=61)
        p = self.verifier(self.engager(), "1138.80", ["78.00", "39.00"])
        self.assertEqual([str(e.base) for e in p.elements], ["780.00", "780.00"])

    def test_r7_the_gross_total_less_the_absence(self):
        self.au_taux("PCT", "10", "brut")
        agent = self.engager()
        self.trois_jours(agent)
        self.verifier(agent, "1002.90", ["69.00"])

    def test_a_gain_on_the_base_salary_is_in_the_gross_total(self):
        self.au_taux("PCT", "10", "brut", ordre=60)
        self.au_taux("RES", "5", ordre=61)
        p = self.verifier(self.engager(), "1142.70", ["81.90", "39.00"])
        self.assertEqual(str(p.elements[0].base), "819.00")

    def test_read_on_the_first_of_the_month(self):
        self.au_taux("RES", "5")
        self.taux("RES", "10", self.N16)
        self.au_taux("TARD", "5", debut=self.N16, ordre=60)
        agent = self.engager()
        self.verifier(agent, "1060.80", ["39.00"])
        self.verifier(agent, "1138.80", ["78.00", "39.00"], DEC)


class CommunTests(ElementsBase):
    """Every mode and nature together."""

    def test_the_contributions_do_not_move(self):
        """B10."""
        self.par_grade("FON", imposable=True, cotisable=True)
        self.au_taux("PCT", "10", "brut", imposable=True, cotisable=True)
        p = self.un(self.engager())
        self.assertEqual(str(p.base_cotisations), "780.00")
        self.assertEqual([str(c.montant) for c in p.retenues], ["39.00", "93.60", "15.60"])

    def test_every_nature_lands_where_it_should(self):
        """B3, for the modes without typing."""
        agent = self.engager()
        for n, nature in enumerate(NATURES):
            with self.subTest(nature=nature):
                grade_ = self.par_grade(f"G{n}", nature=nature)
                net = {"gain": "1081.80", "avantage_legal": "1081.80", "retenue": "961.80",
                       "cotisation_patronale": "1021.80"}[nature]  # fmt: skip
                self.assertEqual(str(self.un(agent).net), net)
                grade_.date_fermeture = NOV
                grade_.save()
                taux = self.au_taux(f"T{n}", "5", nature=nature)
                net = {"gain": "1060.80", "avantage_legal": "1060.80", "retenue": "982.80",
                       "cotisation_patronale": "1021.80"}[nature]  # fmt: skip
                self.assertEqual(str(self.un(agent).net), net)
                taux.date_fermeture = NOV
                taux.save()

    def test_what_is_missing(self):
        """B12."""
        self.par_grade("FON")  # without GC, which comes later
        agent = self.engager()
        autre = self.engager(echelon(grade("GC", self.a.categorie, 3), 1))
        for code in ("SAL-BASE", "TRA", "LOG"):
            montants = [{"grade": g.pk, "montant": "100"} for g in (self.a, self.b)]
            montants.append({"grade": autre.classements.get().echelon.grade_id, "montant": "100"})
            enregistrer(
                RubriquePaie.objects.get(code=code),
                {"date_effet": NOV, "montants": montants},
                None,
            )
        self.item("VIDE", "bareme_grade", debut=self.N16)
        self.item("PV", "bareme_grade", nature="cotisation_patronale")
        manque = ["Pas de montant « Rubrique VIDE » pour le grade {} au 16/11/2026."]
        self.assertEqual(self.un(agent).problemes, [manque[0].format("GA")])
        RubriquePaie.objects.filter(code="VIDE").update_audited(
            None, date_fermeture=date(2026, 11, 17)
        )
        self.assertEqual(
            self.un(autre).problemes,
            ["Pas de montant « Rubrique FON » pour le grade GC au 02/11/2026.",
             manque[0].format("GC")],
        )  # fmt: skip
        RubriquePaie.objects.filter(code="VIDE").update_audited(
            None, date_ouverture=D2015, date_fermeture=NOV
        )
        p = self.un(agent)
        self.assertEqual(p.problemes, [])
        self.assertEqual([(e.rubrique.code, str(e.montant)) for e in p.elements],
                         [("FON", "60.00"), ("PV", "None")])  # fmt: skip
        for n, nature in enumerate(NATURES):
            self.item(f"S{n}", "taux_base", nature=nature, base="brut", ordre=80 + n)
        self.assertEqual(
            self.un(agent).problemes,
            [f"Pas de taux « Rubrique S{n} » au 01/11/2026." for n in (0, 1, 2)],
        )

    def test_the_excess_of_the_deductions_is_told(self):
        """D23."""
        agent = self.engager()
        self.par_grade("AVC", a="1021.80", nature="retenue")
        self.verifier(agent, "0.00", ["1021.80"])
        self.bareme("AVC", date(2020, 1, 1), a="1021.81", b="0")
        p = self.un(agent)
        self.assertEqual(
            p.problemes,
            ["Les retenues dépassent la paie du mois de 0,01 USD : réduisez-en une."],
        )
        self.assertEqual((p.net, p.periodes, p.elements, p.retenues), (None, [], [], []))

    def test_the_net_pay_over_every_mix(self):
        """B11: un() checks the sum, and that the net pay is never below zero."""
        self.par_grade("FON")
        self.par_grade("RET", a="300", b="200", nature="retenue", ordre=51, debut=self.N16)
        self.au_taux("PCT", "10", "brut", ordre=52)
        self.au_taux("MUT", "20", "brut", nature="retenue", ordre=53)
        self.au_taux("AVN", "5", nature="avantage_legal", ordre=54)
        cas = product((0, 3, 25), ("", "entree", "sortie", "grade"), ("a", "b"))
        for absence, mouvement, echelon_ in cas:
            agent = self.engager(
                self.ea if echelon_ == "a" else self.eb,
                debut=date(2026, 11, 10) if mouvement == "entree" else date(2026, 6, 1),
            )
            if mouvement == "grade":
                self.classer(agent, self.eb if echelon_ == "a" else self.ea, self.N16)
            if mouvement == "sortie":
                self.sortir(agent, date(2026, 11, 24))
            if absence:
                du = 10 if mouvement == "entree" else 2
                fin = min(du + absence - 1, 24 if mouvement == "sortie" else 30)
                self.absent(agent, date(2026, 11, du), date(2026, 11, fin))
        lignes = calculer(NOV)
        self.un(agent)
        for p in lignes:
            if p.problemes and p.agent.nom == "Paye":
                self.assertRegex(p.problemes[0], "^Les retenues dépassent la paie")
        self.assertTrue(any(p.problemes for p in lignes))
        self.assertTrue(any(not p.problemes for p in lignes))

    def test_the_same_number_of_queries(self):
        """B14."""

        def compte():
            with CaptureQueriesContext(connection) as requetes:
                calculer(NOV)
            return len(requetes)

        self.engager()
        self.par_grade("F0")
        self.au_taux("R0", "1", ordre=60)
        avant = compte()
        for n in range(1, 5):
            self.par_grade(f"F{n}", ordre=50 + n)
            self.au_taux(f"R{n}", "1", ordre=60 + n)
        for _ in range(18):
            self.engager(self.eb)
        self.assertEqual(compte(), avant)


class SaisieBase(ElementsBase, PaieHierarchie):
    """November in progress, with items to type."""

    PAYE = True

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.prime = cls.item("PRX", "montant_saisi")
        cls.jours = cls.item("JRS", "quantite_taux", ordre=51)

    def setUp(self):
        self.periode = periodes.demarrer(periodes.ouvrir(NOV, self.agent_rem), self.agent_rem)

    def transmettre(self, mois=NOV) -> None:
        """What the closing waits for: the statement, and a grade for the staff (payroll run D2)."""
        for agent in Agent.objects.filter(classements=None):
            Classement.objects.create(agent=agent, echelon=self.ea, date_effet=D2015)
        super().transmettre(mois)

    def saisir(self, agents, rubrique=None, auteur=None, **data):
        agents = agents if isinstance(agents, list) else [agents]
        data.setdefault("motif", "Décision du DG")
        return saisies.enregistrer(
            self.periode, rubrique or self.prime, agents, data, auteur or self.agent_rem
        )

    def erreurs(self, faire) -> dict:
        with self.assertRaises(ValidationError) as contexte:
            faire()
        erreur = contexte.exception
        return erreur.message_dict if hasattr(erreur, "error_dict") else {"": erreur.messages}

    def clore(self):
        self.transmettre(NOV)
        operation = periodes.soumettre(self.periode, self.agent_rem).operation
        services.valider(operation, self.chef_rem)
        services.valider(operation, self.directeur)


class SaisieTests(SaisieBase):
    """B1: T1 to T8, and the calculation of the entries."""

    def test_t1_an_amount(self):
        agent = self.engager()
        self.saisir(agent, montant="100")
        p = self.verifier(agent, "1121.80", ["100.00"])
        self.assertEqual((p.elements[0].motif, str(p.total_brut)), ("Décision du DG", "880.00"))

    def test_t2_t5_a_quantity_and_its_rate(self):
        agent, autre = self.engager(), self.engager()
        self.saisir(agent, self.jours, quantite="3", taux_unitaire="12.50")
        self.saisir(autre, self.jours, quantite="1.5", taux_unitaire="3.35")
        self.verifier(agent, "1059.30", ["37.50"])
        self.verifier(autre, "1026.83", ["5.03"])

    def test_t3_an_advance(self):
        agent = self.engager()
        self.saisir(agent, RubriquePaie.objects.get(code="AVA"), montant="200")
        self.verifier(agent, "821.80", ["200.00"])

    def test_t4_a_benefit(self):
        agent = self.engager()
        self.saisir(agent, self.item("AVN", "montant_saisi", "avantage_legal"), montant="50")
        p = self.verifier(agent, "1071.80", ["50.00"])
        self.assertEqual(str(p.total_brut), "780.00")

    def test_t6_paid_in_full_to_an_agent_hired_in_the_month(self):
        """The month of February, whose entry is written before November is closed."""
        agent = self.engager(debut=date(2027, 2, 15))
        fevrier = type(self.periode).objects.create(mois=FEV, demarree_le=self.periode.demarree_le)
        saisies.enregistrer(
            fevrier, self.prime, [agent], {"montant": "100", "motif": "Accueil"}, self.agent_rem
        )
        self.verifier(agent, "650.20", ["100.00"], FEV)
        self.assertEqual(Saisies(NOV).sans_service([]), [])

    def test_t7_t8_beside_a_deduction_by_decision(self):
        agent = self.engager()
        self.decider(agent, 100)
        avance = RubriquePaie.objects.get(code="AVA")
        (saisie,) = self.saisir(agent, avance, montant="200")
        p = self.verifier(agent, "190.00", ["200.00"])
        self.assertEqual(str(p.retenue_decision), "631.80")
        saisies.corriger(saisie, {"montant": "400", "motif": "Avance"}, self.agent_rem)
        self.assertEqual(
            self.un(agent).problemes,
            ["Les retenues dépassent la paie du mois de 10,00 USD : réduisez-en une."],
        )

    def decider(self, agent, taux):
        type_sanction = TypeSanction.objects.create(
            code="TRET", nom="Retenue", type_document=self.dec, retenue=True, date_ouverture=D2015
        )
        Sanction.objects.create(
            agent=agent, type=type_sanction, date_effet=NOV, motif="Retards", taux_retenue=taux,
            mois_retenue=1, **self.DECISION,
            **self.operation_de(agent, TypeOperation.SANCTION, S.VALIDEE),
        )  # fmt: skip

    def test_every_nature_lands_where_it_should(self):
        """B3, for the typed modes."""
        for mode, data in (("montant_saisi", {"montant": "10"}),
                           ("quantite_taux", {"quantite": "2", "taux_unitaire": "5"})):  # fmt: skip
            for n, nature in enumerate(NATURES):
                with self.subTest(mode=mode, nature=nature):
                    agent = self.engager()
                    self.saisir(agent, self.item(f"{mode[0]}{n}".upper(), mode, nature), **data)
                    net = {"gain": "1031.80", "avantage_legal": "1031.80", "retenue": "1011.80",
                           "cotisation_patronale": "1021.80"}[nature]  # fmt: skip
                    self.verifier(agent, net, ["10.00"])

    def test_a_rate_of_the_gross_total_counts_the_entries(self):
        """R3, typed."""
        self.au_taux("PCT", "10", "brut", ordre=90)
        agent = self.engager()
        self.saisir(agent, montant="100")
        self.verifier(agent, "1209.80", ["100.00", "88.00"])

    def test_an_item_closed_since(self):
        """B12."""
        agent = self.engager()
        (saisie,) = self.saisir(agent, montant="100")
        self.prime.date_fermeture = NOV
        self.prime.save()
        self.assertEqual(
            self.un(agent).problemes,
            ["La rubrique « Rubrique PRX » n'est plus ouverte au 01/11/2026 : retirez sa saisie."],
        )
        saisies.retirer(saisie, self.agent_rem)
        self.verifier(agent, "1021.80", [])

    def test_an_agent_left_without_a_day_in_service(self):
        """B13."""
        agent = self.engager()
        (saisie,) = self.saisir(agent, montant="100")
        self.sortir(agent, date(2026, 10, 31))
        payes = [p.agent.pk for p in calculer(NOV)]
        self.assertNotIn(agent.pk, payes)
        self.assertEqual(Saisies(NOV).sans_service(payes), [saisie])

    def test_the_same_number_of_queries(self):
        """B14."""

        def compte():
            with CaptureQueriesContext(connection) as requetes:
                calculer(NOV)
            return len(requetes)

        self.saisir(self.engager(), montant="1")
        avant = compte()
        agents = [self.engager() for _ in range(19)]
        self.saisir(agents, montant="1")
        self.saisir(agents, self.jours, quantite="1", taux_unitaire="1")
        self.assertEqual(compte(), avant)


class EcritureTests(SaisieBase):
    """B5 to B9."""

    def test_the_values_are_refused_on_their_field(self):
        agent = self.engager()
        cas = [
            (self.prime, {"montant": ""}, {"montant": [saisies.REQUIS]}),
            (self.prime, {"montant": "0"}, {"montant": [SAISIE_POSITIVE]}),
            (self.prime, {"montant": "-1"}, {"montant": [SAISIE_POSITIVE]}),
            (self.prime, {"montant": "1.005"}, {"montant": [saisies.DEUX_DECIMALES]}),
            (self.prime, {"montant": "abc"}, {"montant": [saisies.DEUX_DECIMALES]}),
            (self.prime, {"montant": "NaN"}, {"montant": [saisies.DEUX_DECIMALES]}),
            (self.prime, {"montant": "1e60"}, {"montant": [saisies.TROP_GRAND]}),
            (self.prime, {"montant": "1", "quantite": "2"},
             {"quantite": [saisies.QUANTITE_INUTILE]}),
            (self.jours, {"quantite": "1", "taux_unitaire": "2", "montant": "3"},
             {"montant": [saisies.MONTANT_INUTILE]}),
            (self.jours, {"quantite": "100000"},
             {"quantite": [saisies.TROP_GRAND], "taux_unitaire": [saisies.REQUIS]}),
            (self.prime, {"montant": "1", "motif": " a  "}, {"motif": [SAISIE_MOTIF]}),
            (self.prime, {"montant": "1", "motif": "a" * 256}, {"motif": [saisies.MOTIF_LONG]}),
        ]  # fmt: skip
        for rubrique, data, attendu in cas:
            with self.subTest(data=data):
                self.assertEqual(
                    self.erreurs(lambda r=rubrique, d=data: self.saisir(agent, r, **d)), attendu
                )
        self.assertFalse(SaisiePaie.objects.exists())

    def test_the_item_must_be_typed_and_open_on_the_first(self):
        agent = self.engager()
        calculee = RubriquePaie.objects.get(code="SAL-BASE")
        self.assertIn("SyRH la calcule", self.erreurs(
            lambda: self.saisir(agent, calculee, montant="1"))["rubrique"][0])  # fmt: skip
        for debut, fin in ((self.N16, None), (D2015, NOV)):
            item = self.item("X", "montant_saisi", debut=debut, fin=fin)
            self.assertEqual(
                self.erreurs(lambda i=item: self.saisir(agent, i, montant="1")),
                {"rubrique": ["La rubrique « Rubrique X » n'est pas ouverte au 01/11/2026."]},
            )
            item._meta.model.objects.filter(pk=item.pk)._raw_delete("default")

    def test_several_agents_all_or_none(self):
        """B7."""
        premier, deuxieme = self.engager(), self.engager()
        parti = self.engager()
        self.sortir(parti, date(2026, 10, 31))
        self.assertEqual(self.erreurs(lambda: self.saisir([], montant="1")),
                         {"agents": [saisies.SANS_AGENT]})  # fmt: skip
        self.saisir(premier, montant="5")
        self.assertEqual(
            self.erreurs(lambda: self.saisir([premier, deuxieme, parti], montant="1")),
            {"agents": [
                f"Sans jour de service ce mois-ci : {parti.matricule} Paye.",
                f"Déjà une saisie de cette rubrique ce mois-ci : {premier.matricule} Paye.",
            ]},
        )  # fmt: skip
        self.assertEqual(SaisiePaie.objects.count(), 1)
        # Twice the same agent is one entry; another item is another entry.
        self.assertEqual(len(self.saisir([deuxieme, deuxieme], montant="1")), 1)
        self.saisir(premier, self.jours, quantite="1", taux_unitaire="1")
        with self.assertRaises(IntegrityError), transaction.atomic():
            SaisiePaie.objects.create(
                periode=self.periode, agent=premier, rubrique=self.prime, montant=1, motif="abc"
            )

    def test_corrected_removed_and_audited(self):
        """B8."""
        agent = self.engager()
        (saisie,) = self.saisir(agent, montant="100")
        corrigee = saisies.corriger(saisie, {"montant": "80", "motif": "Erreur"}, self.chef_rem)
        self.assertEqual((str(corrigee.montant), corrigee.modifie_par), ("80.00", self.chef_rem))
        self.assertEqual(
            self.erreurs(lambda: saisies.corriger(saisie, {"quantite": "2"}, self.agent_rem)),
            {"montant": [saisies.REQUIS], "quantite": [saisies.QUANTITE_INUTILE],
             "motif": [SAISIE_MOTIF]},
        )  # fmt: skip
        saisies.retirer(saisie, self.agent_rem)
        self.verifier(agent, "1021.80", [])
        traces = EntreeAudit.objects.filter(
            module="paie", objet_libelle=f"PRX, {agent.matricule}, paie 11/2026"
        ).order_by("pk")
        self.assertEqual([t.auteur for t in traces],
                         [self.agent_rem, self.chef_rem, self.agent_rem])  # fmt: skip
        for faire in (
            lambda: saisies.retirer(saisie, self.agent_rem),
            lambda: saisies.corriger(saisie, {"montant": "1"}, self.agent_rem),
        ):
            self.assertEqual(self.erreurs(faire), {"": [saisies.DEJA_RETIREE]})
        corrigee.pk, corrigee._state.adding = None, True
        corrigee.save()
        corrigee.agent = self.engager()
        with self.assertRaises(PermissionError):
            corrigee.save()

    def test_the_lock_of_the_month(self):
        """B6."""
        agent = self.engager()
        (saisie,) = self.saisir(agent, montant="100")

        def refuse(motif):
            for faire in (
                lambda: self.saisir(agent, self.jours, quantite="1", taux_unitaire="1"),
                lambda: saisies.corriger(saisie, {"montant": "1", "motif": "abc"}, self.agent_rem),
                lambda: saisies.retirer(saisie, self.agent_rem),
            ):
                self.assertEqual(self.erreurs(faire), {"": [motif]})

        decembre = periodes.ouvrir(DEC, self.agent_rem)
        self.assertEqual(
            self.erreurs(
                lambda: saisies.enregistrer(
                    decembre, self.prime, [agent], {"montant": "1", "motif": "abc"}, self.agent_rem
                )
            ),
            {"": [periodes.NON_DEMARREE]},
        )
        self.transmettre(NOV)
        operation = periodes.soumettre(self.periode, self.agent_rem).operation
        refuse(periodes.EN_CIRCUIT)
        services.valider(operation, self.chef_rem)
        refuse(periodes.EN_CIRCUIT)
        services.rejeter(operation, self.directeur, "Le total ne correspond pas.")
        saisies.corriger(saisie, {"montant": "90", "motif": "Erreur"}, self.agent_rem)
        self.clore()
        refuse(PERIODE_CLOTUREE)
        saisie = SaisiePaie.objects.get(pk=saisie.pk)
        for faire in (saisie.save, saisie.delete):
            with self.assertRaises(PermissionError):
                faire()

    def test_an_item_with_entries_keeps_its_rules(self):
        """B9."""
        (saisie,) = self.saisir(self.engager(), montant="100")
        for champ, valeur in (("nature", "retenue"), ("mode_calcul", "quantite_taux")):
            item = RubriquePaie.objects.get(pk=self.prime.pk)
            setattr(item, champ, valeur)
            self.assertIn("a déjà des saisies", self.erreurs(item.save)[champ][0])
        item = RubriquePaie.objects.get(pk=self.prime.pk)
        item.libelle, item.ordre = "Gratification", 70
        item.save()
        saisies.retirer(saisie, self.agent_rem)
        item.nature = "retenue"
        item.save()


class ApiTests(SaisieBase):
    """P1 to P4, and what « Éléments du mois » and « Calcul » show (D26 to D28)."""

    URL = "/api/paie/elements/"
    AUTEURS = ("Rémunération", "Chef de service — Rémunération")

    def api(self, user) -> APIClient:
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client

    def corps(self, agents, rubrique=None, **data) -> dict:
        data.setdefault("motif", "Décision du DG")
        return {
            "mois": "2026-11", "rubrique": (rubrique or self.prime).pk,
            "agents": [a.pk for a in agents], **data,
        }  # fmt: skip

    def test_type_list_correct_and_remove(self):
        premier, deuxieme = self.engager(), self.engager()
        api = self.api(self.agent_rem)
        reponse = api.post(self.URL, self.corps([premier, deuxieme], montant="100"), format="json")
        self.assertEqual((reponse.status_code, reponse.json()), (201, {"saisies": 2}))
        api.post(self.URL, self.corps([premier], self.jours, quantite="3", taux_unitaire="12.5"),
                 format="json")  # fmt: skip
        corps = api.get(self.URL + "?mois=2026-11").json()
        self.assertEqual((corps["mois"], corps["blocage"]), ("2026-11", ""))
        self.assertEqual(
            [(s["agent"], s["rubrique_code"], s["montant"], s["quantite"], s["total"])
             for s in corps["saisies"]],
            [(premier.pk, "PRX", "100.00", None, "100.00"),
             (premier.pk, "JRS", None, "3.00", "37.50"),
             (deuxieme.pk, "PRX", "100.00", None, "100.00")],
        )  # fmt: skip
        self.assertEqual(
            [(t["code"], t["saisies"], t["montant"]) for t in corps["totaux"]],
            [("PRX", 2, "200.00"), ("JRS", 1, "37.50")],
        )
        self.assertEqual(
            [r["code"] for r in corps["rubriques"]], ["PRX", "JRS", "IND-PRE", "IND-FIN", "AVA"]
        )
        url = f"{self.URL}{corps['saisies'][0]['id']}/"
        self.assertEqual(
            api.patch(url, {"montant": "80", "motif": "Erreur"}, format="json").json()["total"],
            "80.00",
        )
        self.assertEqual(api.delete(url).status_code, 204)
        self.assertEqual(api.delete(url).status_code, 404)

    def test_the_refusals_are_on_their_field(self):
        agent = self.engager()
        api = self.api(self.agent_rem)

        def refus(**corps):
            reponse = api.post(self.URL, corps, format="json")
            self.assertEqual(reponse.status_code, 400)
            return reponse.json()

        self.assertEqual(
            refus(mois="2026-11"),
            {"rubrique": ["Choisissez une rubrique."], "agents": [saisies.SANS_AGENT]},
        )
        self.saisir(agent, montant="1")
        corps = refus(**self.corps([agent], montant="0", motif=""))
        self.assertEqual(corps["montant"], [SAISIE_POSITIVE])
        self.assertEqual(corps["motif"], [SAISIE_MOTIF])
        self.assertIn("Déjà une saisie", corps["agents"][0])
        self.transmettre(NOV)
        periodes.soumettre(self.periode, self.agent_rem)
        corps = refus(**self.corps([self.engager()], montant="1"))
        self.assertEqual(corps, {"non_field_errors": [periodes.EN_CIRCUIT]})
        self.assertEqual(api.get(self.URL + "?mois=2026-11").json()["blocage"], periodes.EN_CIRCUIT)
        self.assertEqual(api.get(self.URL + "?mois=2027-11").status_code, 404)

    def test_who_reads_and_who_types(self):
        """P1 to P3."""
        agent = self.engager()
        (saisie,) = self.saisir(agent, montant="100")
        for groupe in GROUPS:
            user = get_user_model().objects.create_user(f"p-{groupe}", password="x")
            user.groups.set(Group.objects.filter(name=groupe))
            api = self.api(user)
            lecture = groupe in (*self.AUTEURS, "Direction RH")
            with self.subTest(groupe=groupe):
                self.assertEqual(api.get(self.URL + "?mois=2026-11").status_code,
                                 200 if lecture else 403)  # fmt: skip
                url = f"{self.URL}{saisie.pk}/"
                codes = [
                    api.post(self.URL, {}, format="json").status_code,
                    api.patch(url, {}, format="json").status_code,
                ]
                if groupe in self.AUTEURS:
                    self.assertEqual(codes, [400, 400])
                else:
                    self.assertEqual([*codes, api.delete(url).status_code], [403, 403, 403])
        self.assertEqual(self.api(None).get(self.URL + "?mois=2026-11").status_code, 401)
        self.assertTrue(SaisiePaie.objects.filter(pk=saisie.pk).exists())

    def test_the_calculation_shows_them(self):
        """S3 and P4."""
        self.par_grade("FON", ordre=40)
        self.au_taux("AVN", "5", nature="avantage_legal")
        self.item("PV", "bareme_grade", nature="cotisation_patronale")
        premier, deuxieme, parti = self.engager(), self.engager(), self.engager()
        self.saisir([premier, deuxieme, parti], montant="100")
        self.saisir(premier, RubriquePaie.objects.get(code="AVA"), montant="200")
        self.sortir(parti, date(2026, 10, 31))
        traces = EntreeAudit.objects.count()
        api = self.api(self.agent_rem)
        corps = api.get("/api/paie/calcul/?mois=2026-11").json()
        self.assertEqual(
            [(e["code"], e["nature"], e["montant"]) for e in corps["elements"]],
            [("FON", "gain", "120.00"), ("PRX", "gain", "200.00"), ("AVA", "retenue", "200.00"),
             ("AVN", "avantage_legal", "78.00"), ("PV", "cotisation_patronale", None)],
        )  # fmt: skip
        lignes = {a["agent"]: a for a in corps["agents"]}
        ligne = lignes[premier.pk]
        self.assertEqual(
            [ligne[c] for c in ("autres_gains", "autres_avantages", "autres_retenues", "net")],
            ["160.00", "39.00", "200.00", "1020.80"],
        )
        for champ, total in corps["total"].items():
            calculees = [a for a in corps["agents"] if not a["problemes"]]
            self.assertAlmostEqual(sum(float(a[champ]) for a in calculees), float(total), 2, champ)
        self.assertEqual(
            corps["saisies_sans_service"],
            [{"agent": parti.pk, "matricule": parti.matricule, "agent_nom": "Paye",
              "rubrique": "Rubrique PRX", "montant": "100.00"}],
        )  # fmt: skip
        detail = api.get(f"/api/paie/calcul/{premier.pk}/?mois=2026-11").json()
        self.assertEqual(
            [(e["code"], e["jours"], e["base"], e["motif"]) for e in detail["elements"]],
            [("FON", 26, None, ""), ("AVN", None, "780.00", ""), ("PRX", None, None,
             "Décision du DG"), ("PV", None, None, ""), ("AVA", None, None, "Décision du DG")],
        )  # fmt: skip
        self.assertEqual(EntreeAudit.objects.count(), traces)


@override_settings(DEBUG=True)
class DemoTests(TestCase):
    """Plan 4.1."""

    def lancer(self, commande="create_demo_elements", **options) -> str:
        out = StringIO()
        call_command(commande, stdout=out, **options)
        return out.getvalue()

    def test_loaded_once(self):
        with override_settings(DEBUG=False), self.assertRaises(CommandError):
            self.lancer()
        with self.assertRaisesMessage(CommandError, "Lancez d'abord create_demo_users"):
            self.lancer()
        self.lancer("create_demo_users", password="demo-test")
        for commande in ("agents", "baremes", "calcul", "periodes"):
            self.lancer(f"create_demo_{commande}")
        self.assertIn("4 rubriques et 5 saisies", self.lancer())
        self.assertIn("0 rubriques et 0 saisies", self.lancer())
        mois = SaisiePaie.objects.first().periode.mois
        lignes = {p.agent.nom: p for p in calculer(mois)}
        self.assertEqual(lignes["Mbala"].problemes, [])
        self.assertEqual(
            [e.rubrique.code for e in lignes["Mbala"].elements], ["AVA", "FON", "REND", "GRAT"]
        )
