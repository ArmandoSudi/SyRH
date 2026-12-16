"""The control report (specs/2026-12-16-control-report). The expected amounts of CasTests are the
hand-worked ones of validation.md, written as they are there and never computed here."""

from datetime import date
from decimal import Decimal

from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.agents.models import Classement, Contrat, Enfant
from apps.referentiels.models import Cle, MajorationHeures, Parametre, TypeSanction
from apps.validations.models import StatutOperation as S
from apps.validations.models import TypeOperation as T

from . import controle, periodes, saisies
from . import test_prestation as cas
from .baremes import enregistrer
from .reponses import PaieDuMois
from .test_bulletins import BulletinsBase
from .test_prestation import D2015, DEC, NOV

JAN = date(2027, 1, 1)
PRIMO, NOV_30 = date(2026, 12, 1), date(2026, 11, 30)


class ControleBase(BulletinsBase):
    """November is closed, then December is started and compared with it."""

    def ouvrir_decembre(self):
        self.approuver(self.soumettre())
        self.periode = self.demarrer(DEC)
        return self.periode

    def rapport(self) -> dict:
        avant = controle.reference(self.periode)
        return controle.du_mois_calcule(avant, PaieDuMois.calculer(self.periode.mois))

    def de(self, agent, rapport=None) -> dict | None:
        lignes = (rapport or self.rapport())["agents"]
        return next((li for li in lignes if li["agent"] == agent.pk), None)

    def validee(self, agent, type_operation) -> dict:
        return self.operation_de(agent, type_operation, S.VALIDEE)


class CasTests(ControleBase):
    """B1: E1 to E15."""

    E2 = {
        "SAL-BASE": "220.00", "LOG": "40.00", "TRA": "-30.00", "CNSS": "-11.00", "IPR": "-56.40",
        "SYN": "-4.40",
    }  # fmt: skip

    def verifier(self, agent, effets, ecart, causes, anomalies=(), genre="variation") -> dict:
        ligne = self.de(agent)
        self.assertIsNotNone(ligne)
        codes = {r["cle"]: r["effet"] for r in ligne["rubriques"]}
        noms = {
            "salaire_base": "SAL-BASE", "logement": "LOG", "transport": "TRA", "cnss": "CNSS",
            "ipr": "IPR", "absence": "ABS", "anciennete": "ANC", "allocations_familiales": "ALF",
        }  # fmt: skip
        self.assertEqual({noms.get(c, c): e for c, e in codes.items()}, effets)
        self.assertEqual((ligne["genre"], ligne["ecart"]), (genre, ecart))
        self.assertEqual([c["code"] for c in ligne["causes"]], list(causes))
        self.assertEqual([c["code"] for c in ligne["causes"] if c["anomalie"]], list(anomalies))
        self.detail = {c["code"]: c["detail"] for c in ligne["causes"]}
        return ligne

    def test_e1_nothing_changed(self):
        agent = self.engager()
        self.ouvrir_decembre()
        rapport = self.rapport()
        self.assertEqual(rapport["agents"], [])
        self.assertEqual(rapport["inchanges"], rapport["totaux"]["apres"]["agents"])
        self.assertEqual(rapport["totaux"]["avant"], rapport["totaux"]["apres"])
        self.assertIsNone(self.de(agent))

    def test_e2_a_new_grade(self):
        agent = self.engager()
        self.ouvrir_decembre()
        self.classer(agent, self.eb, PRIMO, **self.DECISION, **self.validee(agent, T.PROMOTION))
        ligne = self.verifier(agent, self.E2, "158.20", ["grade"])
        self.assertEqual(self.detail["grade"], "Grade GA → GB, promotion au 01/12/2026")
        self.assertTrue(all(r["causes"] == ["grade"] for r in ligne["rubriques"]))
        self.assertEqual((ligne["net_avant"], ligne["net_apres"]), ("1021.80", "1180.00"))

    def test_e3_unjustified_absence(self):
        agent = self.engager()
        self.ouvrir_decembre()
        self.absent(agent, date(2026, 12, 8), date(2026, 12, 10))
        self.verifier(
            agent, {"ABS": "-105.00", "CNSS": "4.50", "IPR": "10.80", "SYN": "1.80"}, "-87.90",
            ["absence"],
        )  # fmt: skip
        self.assertEqual(self.detail["absence"], "Jours d'absence injustifiée : 0 → 3")

    def test_e4_sickness(self):
        agent = self.engager()
        self.ouvrir_decembre()
        self.absent(agent, date(2026, 12, 8), date(2026, 12, 9), self.maladie)
        self.verifier(agent, {"TRA": "-10.00"}, "-10.00", ["maladie"])

    def test_e5_one_more_year(self):
        agent = self.engager(debut=date(2025, 12, 1))
        self.ouvrir_decembre()
        self.verifier(agent, {"ANC": "6.50"}, "6.50", ["annuite"])
        self.assertEqual(self.detail["annuite"], "Années d'ancienneté : 0 → 1")

    def test_e6_a_birth(self):
        agent = self.engager()
        self.enfant(agent, date(2026, 11, 10), **self.validee(agent, T.NAISSANCE))
        self.ouvrir_decembre()
        self.verifier(agent, {"ALF": "20.00"}, "20.00", ["dependants"])
        self.assertEqual(self.detail["dependants"], "Enfants à charge : 0 → 1")

    def test_e7_a_child_recorded_late(self):
        agent = self.engager()
        self.ouvrir_decembre()
        self.enfant(agent, **self.validee(agent, T.NAISSANCE))
        self.verifier(agent, {"ALF": "20.00"}, "20.00", ["dependants"])
        self.assertEqual(
            self.detail["dependants"],
            "Enfants à charge : 0 → 1 — enregistré après la paie de novembre 2026",
        )

    def test_a_child_added_outside_the_circuit(self):
        """D9: nobody approved it."""
        agent = self.engager()
        self.ouvrir_decembre()
        self.enfant(agent)
        self.verifier(agent, {"ALF": "20.00"}, "20.00", ["dependants"], ["dependants"])

    def test_e8_a_hiring_date_corrected_by_hand(self):
        agent = self.engager()
        self.ouvrir_decembre()
        contrat = Contrat.objects.get(agent=agent)
        contrat.date_debut = date(2025, 6, 1)
        contrat.save()
        classement = Classement.objects.get(agent=agent)
        classement.date_effet = date(2025, 6, 1)
        classement.save()
        self.verifier(agent, {"ANC": "6.50"}, "6.50", ["annuite"], ["annuite"])
        self.assertEqual(
            self.detail["annuite"],
            "Années d'ancienneté : 0 → 1 — dossier modifié après la paie de novembre 2026, sans "
            "événement enregistré",
        )

    def test_e9_a_grade_corrected_by_hand(self):
        agent = self.engager()
        self.ouvrir_decembre()
        classement = Classement.objects.get(agent=agent)
        classement.echelon = self.eb
        classement.save()
        self.verifier(agent, self.E2, "158.20", ["grade"], ["grade"])

    def test_e10_a_typed_item(self):
        agent = self.engager()
        prime = self.item("PRX", "montant_saisi")
        self.ouvrir_decembre()
        saisies.enregistrer(
            self.periode, prime, [agent], {"montant": "100", "motif": "Mission Goma"},
            self.agent_rem,
        )  # fmt: skip
        self.verifier(agent, {"PRX": "100.00"}, "100.00", ["saisie"])
        self.assertEqual(self.detail["saisie"], "Rubrique PRX : « Mission Goma »")

    def test_e11_an_entry(self):
        self.ouvrir_decembre()
        agent = self.engager(debut=PRIMO)
        self.verifier(agent, {}, "1021.80", ["entree"], genre="entree")
        self.assertEqual(self.detail["entree"], "Contrat du 01/12/2026")

    def test_e12_an_exit(self):
        agent = self.engager()
        self.ouvrir_decembre()
        self.sortir(agent, NOV_30, **self.DECISION, **self.validee(agent, T.SORTIE))
        self.verifier(agent, {}, "-1021.80", ["sortie"], genre="sortie")
        self.assertEqual(self.detail["sortie"], "Sortie le 30/11/2026")

    def test_e13_the_affiliation(self):
        agent = self.engager(affilie=False)
        self.ouvrir_decembre()
        self.affilier(agent, PRIMO)
        self.verifier(
            agent, {"CNSS": "-39.00", "rattrapage": "-39.00"}, "-78.00",
            ["affiliation", "rattrapage"],
        )  # fmt: skip
        self.assertEqual(
            self.detail["affiliation"], "Numéro CNSS enregistré, affiliation au 01/12/2026"
        )

    def test_e14_a_new_scale(self):
        agent = self.engager()
        self.ouvrir_decembre()
        self.bareme("SAL-BASE", PRIMO, a="800", b="1000")
        self.verifier(
            agent, {"SAL-BASE": "20.00", "CNSS": "-1.00", "IPR": "-2.40", "SYN": "-0.40"}, "16.20",
            ["bareme"],
        )  # fmt: skip
        self.assertIn("version du 01/12/2026", self.detail["bareme"])

    def test_e15_promoted_in_the_first_month(self):
        agent = self.engager()
        self.classer(agent, self.eb, self.N16)
        self.ouvrir_decembre()
        self.verifier(
            agent,
            {"SAL-BASE": "101.54", "LOG": "18.46", "TRA": "-13.85", "CNSS": "-5.08",
             "IPR": "-15.23", "SYN": "-2.03"},
            "83.81", ["grade"],
        )  # fmt: skip
        self.assertEqual(self.detail["grade"], "Grade GA puis GB → GB, classement au 16/11/2026")


class AnomalieTests(ControleBase):
    """D9, D10, on entries and exits too."""

    def seule(self, agent) -> dict:
        (cause,) = self.de(agent)["causes"]
        return cause

    def test_a_contract_recorded_late_or_by_hand(self):
        self.ouvrir_decembre()
        tardif, main = self.agent("Tardif"), self.engager(debut=date(2026, 11, 16))
        Contrat.objects.create(
            agent=tardif, type_contrat=self.cdi, date_debut=date(2026, 11, 16),
            **self.validee(tardif, T.ENGAGEMENT),
        )  # fmt: skip
        self.classer(tardif, self.ea, date(2026, 11, 16))
        self.assertEqual(
            (self.seule(tardif)["code"], self.seule(tardif)["anomalie"]), ("entree", False)
        )
        self.assertEqual((self.seule(main)["code"], self.seule(main)["anomalie"]), ("entree", True))

    def test_an_event_still_in_the_circuit_explains_nothing(self):
        agent = self.engager()
        self.ouvrir_decembre()
        self.classer(
            agent, self.eb, NOV, **self.DECISION,
            **self.operation_de(agent, T.PROMOTION, S.SOUMISE),
        )  # fmt: skip
        self.assertIsNone(self.de(agent))

    def test_a_late_event_of_december_does_not_explain_november(self):
        agent = self.engager()
        self.ouvrir_decembre()
        self.enfant(agent)
        self.enfant(agent, date(2026, 12, 1), **self.validee(agent, T.NAISSANCE))
        self.assertTrue(self.seule(agent)["anomalie"])

    def test_an_agent_to_complete_is_named(self):
        agent = self.engager()
        self.ouvrir_decembre()
        sans = self.agent("Sans")
        Contrat.objects.create(agent=sans, type_contrat=self.cdi, date_debut=PRIMO)
        rapport = self.rapport()
        self.assertEqual([i["agent"] for i in rapport["incomplets"]], [sans.pk])
        self.assertEqual(rapport["agents"], [])
        self.assertIsNone(self.de(agent, rapport))

    def test_an_item_closed_then_replaced(self):
        """D3: the same code stays one item; an item alone has the opening as its cause."""
        fonction = self.par_grade()
        agent = self.engager()
        self.ouvrir_decembre()
        self.par_grade("NEW", debut=PRIMO)
        fonction.date_fermeture = PRIMO
        fonction.save()
        item = self.item("FON", "bareme_grade", debut=PRIMO)
        montants = [
            {"grade": self.a.pk, "montant": "70"}, {"grade": self.b.pk, "montant": "90"}
        ]  # fmt: skip
        enregistrer(item, {"date_effet": PRIMO, "montants": montants}, None)
        ligne = self.de(agent)
        par_cle = {r["cle"]: r for r in ligne["rubriques"]}
        self.assertEqual((par_cle["FON"]["effet"], par_cle["NEW"]["effet"]), ("10.00", "60.00"))
        self.assertEqual(par_cle["NEW"]["causes"], ["rubrique"])
        self.assertEqual(par_cle["FON"]["causes"], ["bareme", "rubrique"])
        self.assertEqual([c["anomalie"] for c in ligne["causes"]], [False, False])

    def test_no_reference(self):
        """B4."""
        self.assertIsNone(controle.reference(self.periode))


class MelangeTests(ControleBase):
    """B2, B10."""

    def test_the_effects_add_up_over_every_mix(self):
        for tranche, taux in (("jour", 30), ("nuit", 60), ("repos", 100), ("ferie", 100)):
            MajorationHeures.objects.create(tranche=tranche, taux=taux, date_ouverture=D2015)
        self.bareme("INT", a="130", b="200")
        self.bareme("SCO", a="120", b="200")
        Parametre.objects.filter(cle=Cle.ENFANTS_MAX)._raw_delete("default")
        Parametre.objects.create(cle=Cle.ENFANTS_MAX, valeur=6, date_ouverture=D2015)
        self.type_sanction = TypeSanction.objects.create(
            code="TRET", nom="Retenue sur traitement", type_document=self.dec, retenue=True,
            date_ouverture=D2015,
        )  # fmt: skip
        self.par_grade()
        self.au_taux("PRB", "10", base="brut")
        self.au_taux("AVX", "3", nature="avantage_legal")
        self.au_taux("RTX", "1.5", base="brut", nature="retenue")
        prime = self.item("PRX", "montant_saisi")
        agents = [
            self.engager(debut=date(2019, 12, 10)),
            self.engager(self.eb),
            self.engager(debut=date(2026, 11, 12)),
            self.engager(affilie=False, fin=date(2026, 12, 12)),
            self.en_attente(jour=PRIMO),
            self.engager(debut=date(2025, 12, 1)),
            self.engager(),
        ]
        sanction = cas.CarriereTests.sanction
        for n, agent in enumerate(agents[:6]):
            self.famille(agent, enfants=n, epouse=bool(n % 2))
        self.classer(agents[2], self.eb, self.N16)
        sanction(self, agents[0], 20, effet=date(2026, 11, 14))
        sanction(self, agents[5], 20, effet=date(2026, 12, 14))
        cas.CarriereTests.interim(self, agents[0], debut=date(2026, 11, 13), fin=date(2026, 12, 9))
        self.heures(agents[1], date(2026, 11, 5), 17, (20, 15))
        self.absent(agents[0], date(2026, 11, 13), date(2026, 11, 17))
        self.absent(agents[1], date(2026, 11, 9), date(2026, 11, 11), self.maladie)
        saisies.enregistrer(
            self.periode, prime, agents[:3], {"montant": "33.33", "motif": "Prime"}, self.agent_rem
        )
        self.ouvrir_decembre()
        periodes.verser_scolarite(self.periode, self.agent_rem)
        self.heures(agents[1], date(2026, 12, 3), 17, 19)
        self.heures(agents[4], date(2026, 12, 3), 18, 23)
        self.absent(agents[0], date(2026, 12, 15))
        self.absent(agents[3], date(2026, 12, 2), date(2026, 12, 5))
        self.enfant(agents[1], date(2026, 11, 20))
        self.classer(agents[1], self.ea, date(2026, 12, 16))
        self.suspendre(agents[5], date(2026, 12, 21), date(2027, 12, 20))
        self.sortir(agents[6], NOV_30)
        self.engager(debut=date(2026, 12, 14))
        self.bareme("LOG", PRIMO, a="261", b="300")
        saisies.enregistrer(
            self.periode, prime, agents[1:5], {"montant": "12.5", "motif": "Prime"}, self.agent_rem
        )
        rapport = self.rapport()
        self.assertEqual(rapport["incomplets"], [])
        vus = set()
        for ligne in rapport["agents"]:
            causes = [c["code"] for c in ligne["causes"]]
            vus |= set(causes)
            self.assertNotIn("sans_cause", causes, ligne)
            if ligne["genre"] == "variation":
                somme = sum(Decimal(r["effet"]) for r in ligne["rubriques"])
                self.assertEqual(str(somme), ligne["ecart"])
            for cause in ligne["causes"]:
                self.assertTrue(cause["detail"], cause)
                for secret in ("Épouse N", "Enfant N", "Epouse", "Démission", "anction", "TRET",
                               "isponibilit"):  # fmt: skip
                    self.assertNotIn(secret, cause["detail"])
        for code in ("entree", "sortie", "jours", "grade", "annuite", "dependants", "absence",
                     "maladie", "heures_sup", "interim", "decision", "scolarite", "affiliation",
                     "rattrapage", "saisie", "bareme"):  # fmt: skip
            self.assertIn(code, vus)
        totaux, rapprochement = rapport["totaux"], rapport["rapprochement"]
        self.assertEqual(
            Decimal(totaux["apres"]["net"]) - Decimal(totaux["avant"]["net"]),
            sum(Decimal(r["ecart"]) for r in rapprochement.values()),
        )
        avant, cloture = rapport, self.soumettre()
        apres = controle.de_la_cloture(controle.reference(self.periode), cloture)
        self.assertEqual(apres, avant)

    def test_the_same_number_of_queries(self):
        """B12."""
        self.famille(self.engager())
        self.ouvrir_decembre()

        def compter():
            with CaptureQueriesContext(connection) as requetes:
                self.rapport()
            return len(requetes)

        agent = self.engager(debut=PRIMO)
        compter()
        peu = compter()
        for _ in range(18):
            agent = self.famille(self.engager(debut=PRIMO))
        self.assertTrue(Enfant.objects.filter(agent=agent).exists())
        self.assertEqual(compter(), peu)
