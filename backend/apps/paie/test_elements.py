"""The items added by Rémunération (typed items, specs/2026-12-15-typed-items). The expected amounts
of GradeTests, TauxTests and SaisieTests are the hand-worked ones of validation.md, written as they
are there and never computed here."""

from datetime import date
from itertools import product

from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.referentiels.test_classification import echelon, grade

from .baremes import enregistrer
from .models import RubriquePaie
from .prestation import calculer
from .test_prestation import D2015, DEC, FEV, NOV, RetenuesBase

NATURES = ("gain", "avantage_legal", "retenue", "cotisation_patronale")


class ElementsBase(RetenuesBase):
    def item(self, code, mode, nature="gain", ordre=50, debut=D2015, fin=None, **extra):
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
