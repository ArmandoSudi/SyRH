"""The retroactive adjustments (specs/2026-12-16-retroactive-adjustments). The expected amounts of
CasTests are the hand-worked ones of validation.md, written as they are there and never computed
here."""

from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext

from apps.accounts.roles import GROUPS
from apps.agents import absences
from apps.agents.models import Classement, Contrat, Enfant, FinDependance, Reprise
from apps.referentiels.models import JourFerie, MajorationHeures, TypeSanction
from apps.validations.models import StatutOperation as S
from apps.validations.models import TypeOperation as T

from . import impression, justifications, periodes, rappels
from . import test_prestation as cas
from .calcul_mois import PaieDuMois
from .models import RubriquePaie
from .test_bulletins import BulletinsBase
from .test_periodes import message
from .test_prestation import D2015, DEC, NOV, le
from .testing import rangees

OCT, JAN = date(2026, 10, 1), date(2027, 1, 1)
ZERO = Decimal("0.00")


class RappelsBase(BulletinsBase):
    EN_COURS = None

    def ouvrir(self, mois=DEC):
        self.periode = self.demarrer(mois)
        return self.periode

    def clore(self):
        self.approuver(self.soumettre())

    def validee(self, agent, type_operation) -> dict:
        return self.operation_de(agent, type_operation, S.VALIDEE)

    def promouvoir(self, agent, jour=NOV) -> Classement:
        return self.classer(
            agent, self.eb, jour, **self.DECISION, **self.validee(agent, T.PROMOTION)
        )

    def trois_jours_tardifs(self, agent):
        return self.absent(agent, date(2026, 11, 9), date(2026, 11, 11))

    def paie(self, agent, mois=None):
        """The agent's pay, which always adds up (B2)."""
        mois = mois or self.periode.mois
        p = next((p for p in PaieDuMois.calculer(mois).lignes if p.agent == agent), None)
        if p is not None and not p.problemes:
            self.assertEqual(p.net, p.total_brut + p.avantages - p.total_retenues)
        return p

    def montants(self, rappel) -> dict[str, str]:
        return {
            li.rubrique.code: str(li.montant)
            for li in rappel.lignes
            if li.nature != "cotisation_patronale"
        }

    def verifier(self, agent, nets, net, lignes=None):
        """`nets`: the adjustment of each closed month."""
        p = self.paie(agent)
        self.assertEqual(p.problemes, [])
        self.assertEqual([str(r.net) for r in p.rappels], nets)
        self.assertEqual(str(p.net), net)
        if lignes is not None:
            self.assertEqual(self.montants(p.rappels[0]), lignes)
        return p


R1 = {
    "SAL-BASE": "220.00", "CNSS": "11.00", "IPR": "56.40", "SYN": "4.40", "LOG": "40.00",
    "TRA": "-30.00",
}  # fmt: skip


class CasTests(RappelsBase):
    """B1: R1 to R16."""

    def test_r1_r11_r12_a_late_promotion(self):
        agent = self.engager()
        self.fermer(NOV)
        self.ouvrir()
        self.promouvoir(agent)
        p = self.verifier(agent, ["158.20"], "1338.20", R1)
        (constat,) = p.rappels[0].constats
        self.assertEqual(constat.detail, "Grade GA → GB, promotion au 01/11/2026")
        self.assertFalse(constat.anomalie)
        patronale = [li for li in p.rappels[0].lignes if li.nature == "cotisation_patronale"]
        self.assertEqual([str(li.montant) for li in patronale], ["28.60"])  # 13 % of 220
        self.clore()
        self.ouvrir(JAN)  # R11
        self.verifier(agent, [], "1180.00")
        self.trois_jours_tardifs(agent)  # R12
        self.verifier(agent, [], "1180.00")
        self.transmettre(JAN)
        p = self.verifier(
            agent, ["-101.53"], "1078.47",
            {"ABS": "126.92", "CNSS": "-5.77", "IPR": "-17.31", "SYN": "-2.31"},
        )  # fmt: skip
        self.assertEqual([c.cause for c in p.rappels[0].constats], ["absence"])

    def test_r2_two_months(self):
        agent = self.engager()
        self.fermer(OCT, NOV)
        self.ouvrir()
        self.promouvoir(agent, OCT)
        p = self.verifier(agent, ["158.20", "158.20"], "1496.40", R1)
        self.assertEqual([r.mois for r in p.rappels], [OCT, NOV])

    def test_r3_promoted_in_the_month(self):
        agent = self.engager()
        self.fermer(NOV)
        self.ouvrir()
        self.promouvoir(agent, self.N16)
        self.verifier(agent, ["74.39"], "1254.39")

    def test_r4_a_late_absence(self):
        agent = self.engager()
        self.fermer(NOV)
        self.ouvrir()
        self.trois_jours_tardifs(agent)
        self.verifier(agent, [], "1021.80")  # B6
        self.transmettre(DEC)
        p = self.verifier(
            agent, ["-87.90"], "933.90",
            {"ABS": "105.00", "CNSS": "-4.50", "IPR": "-10.80", "SYN": "-1.80"},
        )  # fmt: skip
        self.assertEqual(p.rappels[0].constats[0].detail, "Jours d'absence injustifiée : 0 → 3")

    def test_r5_an_absence_cancelled(self):
        agent = self.engager()
        absence = self.trois_jours_tardifs(agent)
        self.fermer(NOV)
        self.ouvrir()
        absences.annuler(absence, "Saisie par erreur", self.chef_bureau)
        self.transmettre(DEC)
        self.verifier(agent, ["87.90"], "1109.70")

    def test_r6_a_late_birth(self):
        agent = self.engager()
        self.fermer(NOV)
        self.ouvrir()
        self.enfant(agent, date(2026, 10, 10), **self.validee(agent, T.NAISSANCE))
        self.verifier(agent, ["20.00"], "1061.80", {"ALF": "20.00"})

    def test_r7_a_late_scale(self):
        agent = self.engager()
        self.fermer(NOV)
        self.ouvrir()
        self.bareme("SAL-BASE", NOV, a="800", b="1000")
        p = self.verifier(
            agent, ["16.20"], "1054.20",
            {"SAL-BASE": "20.00", "CNSS": "1.00", "IPR": "2.40", "SYN": "0.40"},
        )  # fmt: skip
        self.assertEqual(
            p.rappels[0].constats[0].detail, "« Salaire de base », version du 01/11/2026"
        )
        cnss = next(li for li in p.rappels[0].lignes if li.rubrique.code == "CNSS")
        self.assertEqual((str(cnss.base), str(cnss.taux)), ("20.00", "5.00"))

    def test_r8_hired_late(self):
        self.fermer(NOV)
        self.ouvrir()
        agent = self.agent("Tardif")
        Contrat.objects.create(
            agent=agent, type_contrat=self.cdi, date_debut=NOV, **self.validee(agent, T.ENGAGEMENT)
        )
        self.classer(agent, self.ea, NOV, **self.validee(agent, T.ENGAGEMENT))
        self.affilier(agent)
        p = self.verifier(agent, ["1021.80"], "2043.60")
        self.assertEqual(
            p.rappels[0].constats[0].detail, "Non payé ce mois-là, contrat du 01/11/2026"
        )

    def test_r9_r10_more_than_the_net_pay(self):
        agent = self.engager()
        self.fermer(OCT, NOV)
        self.ouvrir()
        self.absent(agent, OCT, date(2026, 11, 30))
        self.transmettre(DEC)
        p = self.verifier(agent, ["-761.80", "-761.80"], "0.00")
        self.assertEqual(
            [str(v) for v in (p.trop_percu.repris, p.trop_percu.reporte, p.trop_percu.reste)],
            ["0.00", "501.80", "501.80"],
        )
        with patch.object(self, "transmettre"):
            self.clore()
        lignes = self.bulletin(agent, self.periode.cloture).lignes
        self.assertEqual(str(lignes.get(rubrique__code="TRP").montant), "-501.80")
        self.ouvrir(JAN)
        p = self.verifier(agent, [], "520.00")
        self.assertEqual((str(p.trop_percu.repris), str(p.trop_percu.reste)), ("501.80", "0.00"))
        self.clore()
        self.ouvrir(date(2027, 2, 1))
        self.assertIsNone(self.verifier(agent, [], "1021.80").trop_percu)

    def test_r13_the_affiliation_done(self):
        agent = self.en_attente(jour=DEC)
        self.fermer(NOV)
        self.ouvrir()
        self.promouvoir(agent)
        p = self.verifier(agent, ["158.20"], "1299.20", R1)
        self.assertEqual([str(r.montant) for r in p.rattrapages], ["39.00"])
        self.clore()
        self.ouvrir(JAN)
        self.assertEqual(self.verifier(agent, [], "1180.00").rattrapages, [])

    def test_r14_the_affiliation_still_pending(self):
        agent = self.engager(affilie=False)
        self.fermer(NOV)
        self.ouvrir()
        self.promouvoir(agent)
        p = self.verifier(agent, ["169.20"], "1399.20")
        cnss = next(li for li in p.rappels[0].lignes if li.rubrique.code == "CNSS")
        self.assertEqual((cnss.en_attente, str(cnss.base)), (True, "1000.00"))
        self.clore()
        self.ouvrir(JAN)
        with le(JAN):
            self.affilier(agent, JAN)
        p = self.verifier(agent, [], "1080.00")
        self.assertEqual(
            [(r.mois, str(r.montant)) for r in p.rattrapages], [(NOV, "50.00"), (DEC, "50.00")]
        )

    def test_r15_gone_late(self):
        agent = self.engager()
        self.fermer(NOV)
        self.ouvrir()
        self.sortir(agent, date(2026, 10, 31), **self.DECISION, **self.validee(agent, T.SORTIE))
        self.assertIsNone(self.paie(agent))
        (reste,) = PaieDuMois.calculer(DEC).rappels_sans_paie
        self.assertEqual(
            (reste["agent"], reste["mois"], reste["net"]), (agent.pk, ["2026-11"], "-1021.80")
        )
        self.clore()
        self.ouvrir(JAN)  # still named: no pay has settled it
        self.assertEqual(
            [r["net"] for r in PaieDuMois.calculer(JAN).rappels_sans_paie], ["-1021.80"]
        )

    def test_r16_late_overtime(self):
        MajorationHeures.objects.create(tranche="jour", taux=30, date_ouverture=D2015)
        agent = self.engager()
        self.fermer(NOV)
        self.ouvrir()
        self.heures(agent, date(2026, 11, 3), 14, 18)
        self.transmettre(DEC)
        self.verifier(agent, ["19.50"], "1041.30", {"HS": "19.50"})


class ReglesTests(RappelsBase):
    """B2 to B4, B7."""

    def test_the_saved_lines_add_up(self):
        agent = self.engager()
        self.fermer(NOV)
        self.ouvrir()
        self.promouvoir(agent)
        self.clore()
        bulletin = self.bulletin(agent, self.periode.cloture)
        self.assertEqual(str(bulletin.net), "1338.20")
        (rappel,) = bulletin.rappels.all()
        self.assertEqual((rappel.mois, rappel.lignes.count()), (NOV, 7))
        self.assertEqual(rappel.detail["net"], "1180.00")
        self.assertEqual(
            self.lignes(bulletin)[:2], [("SAL-BASE", 26, "1000.00"), ("SAL-BASE", None, "220.00")]
        )
        self.assertEqual(
            bulletin.lignes.get(rappel=None, mois=None, rubrique__code="IPR").montant, 150
        )

    def test_a_rejected_closing_pays_nothing(self):
        agent = self.engager()
        self.fermer(NOV)
        self.ouvrir()
        self.promouvoir(agent)
        self.rejeter(self.soumettre())
        self.verifier(agent, ["158.20"], "1338.20")
        with patch.object(self, "transmettre"):
            self.clore()
        self.assertEqual(str(self.bulletin(agent, self.periode.cloture).net), "1338.20")
        self.ouvrir(JAN)
        self.verifier(agent, [], "1180.00")

    def test_nothing_changed_nothing_computed(self):
        self.engager()
        with patch.object(rappels, "MARGE", timedelta(0)):  # what the test entered is older
            self.fermer(OCT, NOV)
            self.ouvrir()
            with patch.object(rappels, "calculer") as recalcul:
                PaieDuMois.calculer(DEC)
        recalcul.assert_not_called()

    def test_a_month_opened_ahead(self):
        agent = self.engager()
        self.fermer(NOV)
        self.ouvrir()
        self.promouvoir(agent)
        periodes.ouvrir(JAN, self.agent_rem)
        self.assertEqual(self.paie(agent, JAN).rappels, [])
        self.assertEqual(len(self.paie(agent, DEC).rappels), 1)

    def test_a_closed_month_that_cannot_be_computed(self):
        agent = self.engager()
        self.fermer(NOV)
        self.ouvrir()
        classement = Classement.objects.get(agent=agent)
        classement.date_effet = DEC
        Classement._base_manager.filter(pk=classement.pk)._raw_delete("default")
        self.classer(agent, self.ea, DEC)
        self.assertEqual(
            self.paie(agent).problemes,
            ["Recalcul de la paie de novembre 2026 : Aucun classement au 02/11/2026."],
        )


class TouchesTests(RappelsBase):
    """B5, B10."""

    def preparer(self):
        """Two closed months, with something of each kind in the files."""
        MajorationHeures.objects.create(tranche="jour", taux=30, date_ouverture=D2015)
        self.bareme("INT", a="130", b="200")
        self.type_sanction = TypeSanction.objects.create(
            code="TRET", nom="Retenue", type_document=self.dec, retenue=True, date_ouverture=D2015
        )
        self.agents = [self.engager() for _ in range(3)]
        un, deux, trois = self.agents
        self.famille(un)
        self.heures(un, date(2026, 11, 3), 14, 18)
        self.suspension = self.suspendre(deux, date(2026, 11, 16), date(2027, 11, 15))
        self.interim_ = cas.CarriereTests.interim(self, trois)
        self.sanction_ = cas.CarriereTests.sanction(self, trois, 10)
        self.fermer(OCT, NOV)
        self.ouvrir()

    def changements(self) -> dict:
        un, deux, trois = self.agents

        def modifier(objet, **champs):
            for champ, valeur in champs.items():
                setattr(objet, champ, valeur)
            objet.save()

        def recent(modele, **filtres):
            return modele.objects.filter(**filtres).latest("pk")

        return {
            "promotion": lambda: self.promouvoir(un),
            "classement modifié": lambda: modifier(recent(Classement, agent=un), echelon=self.eb),
            "contrat modifié": lambda: modifier(
                recent(Contrat, agent=un), date_debut=date(2020, 1, 1)
            ),
            "engagement": lambda: self.engager(debut=NOV),
            "sortie": lambda: self.sortir(un, date(2026, 11, 10), **self.DECISION),
            "suspension": lambda: self.suspendre(un, date(2026, 11, 10), date(2027, 5, 9)),
            "suspension modifiée": lambda: modifier(self.suspension, date_debut=date(2026, 11, 23)),
            "reprise": lambda: Reprise.objects.create(
                agent=deux, suspension=self.suspension, date_reprise=date(2026, 11, 23),
                **self.DECISION,
            ),
            "enfant": lambda: self.enfant(deux, date(2026, 10, 5)),
            "mariage": lambda: self.epouse(deux, date(2026, 10, 5)),
            "fin de dépendance": lambda: self.finir(
                recent(Enfant, agent=un), date(2026, 10, 15), FinDependance.Motif.DECES
            ),
            "intérim": lambda: cas.CarriereTests.interim(self, un, unite=self.bcar),
            "intérim modifié": lambda: modifier(self.interim_, date_fin=date(2026, 11, 20)),
            "sanction": lambda: cas.CarriereTests.sanction(self, un, 20),
            "sanction modifiée": lambda: modifier(self.sanction_, taux_retenue=5),
            "barème": lambda: self.bareme("SAL-BASE", NOV, a="800", b="1000"),
            "tranches": lambda: self.taux(
                "IPR", jour=NOV, tranches=[("400", "10"), ("800", "14"), (None, "15")]
            ),
            "rubrique": lambda: self.au_taux("PRB", "10", base="brut", debut=NOV),
            "rubrique fermée": lambda: modifier(
                RubriquePaie.objects.get(code="SYN"), date_fermeture=NOV
            ),
            "jour férié": lambda: JourFerie.objects.create(
                nom="Fête", jour=10, mois=11, date_ouverture=NOV
            ),
            "absence": lambda: (self.trois_jours_tardifs(un), self.transmettre(DEC)),
            "heures": lambda: (
                self.heures(deux, date(2026, 11, 4), 14, 18), self.transmettre(DEC)
            ),
        }  # fmt: skip

    def lire(self) -> list:
        paie = PaieDuMois.calculer(DEC)
        return [
            (p.agent.pk, [(r.mois, self.montants(r), r.net) for r in p.rappels], p.net)
            for p in paie.lignes
        ] + paie.rappels_sans_paie

    def test_nobody_is_missed(self):
        with patch.object(rappels, "MARGE", timedelta(0)):
            self.preparer()
            rien = self.lire()
            self.assertFalse(any(r[1] for r in rien))
            for nom, changer in self.changements().items():
                with self.subTest(nom):
                    point = transaction.savepoint()
                    changer()
                    lu = self.lire()
                    with patch.object(rappels.Touches, "agents", return_value=None):
                        self.assertEqual(lu, self.lire())
                    if nom != "jour férié":
                        self.assertNotEqual(lu, rien)
                    transaction.savepoint_rollback(point)

    def test_a_rule_deleted(self):
        """The files of the agents are never deleted; a public holiday can be."""
        with patch.object(rappels, "MARGE", timedelta(0)):
            ferie = JourFerie.objects.create(nom="Fête", jour=10, mois=11, date_ouverture=D2015)
            self.engager()
            self.fermer(NOV)
            self.ouvrir()
            with patch.object(rappels, "calculer", return_value=[]) as recalcul:
                PaieDuMois.calculer(DEC)
                recalcul.assert_not_called()
                ferie.delete()
                PaieDuMois.calculer(DEC)
                self.assertIsNone(recalcul.call_args.args[1])  # everyone

    def test_the_same_number_of_queries(self):
        def compter() -> int:
            with CaptureQueriesContext(connection) as requetes:
                self.paie(agent)
            return len(requetes)

        agent = self.engager()
        autres = [self.engager() for _ in range(18)]
        self.fermer(OCT, NOV)
        self.ouvrir()
        self.promouvoir(agent, OCT)
        compter()
        peu = compter()
        for autre in autres:
            self.promouvoir(autre, OCT)
            self.enfant(autre, date(2026, 10, 5))
        self.assertEqual(compter(), peu)


class PaiementTests(RappelsBase):
    """B8, B9, S1, P1 to P3: the payslip, the control report and « Calcul »."""

    def imprimer(self, agent) -> str:
        return " ".join(rangees(impression.imprimer(self.periode, agent.pk).contenu))

    def test_the_payslip(self):
        agent = self.engager()
        self.fermer(NOV)
        self.ouvrir()
        self.promouvoir(agent)
        self.soumettre()
        texte, position = self.imprimer(agent), 0
        for attendu in (
            "Salaire de base / Basic salary 26 j / d 38,4615 1 000,00",
            "Rappel, Salaire de base, novembre 2026 / Adjustment, Basic salary, November 2026 "
            "220,00",
            "Total brut / Gross total 1 220,00",
            "Cotisation CNSS / Social security (CNSS) 1 000,00 × 5 % 50,00",
            "Rappel, Cotisation CNSS, novembre 2026 / Adjustment, Social security (CNSS), "
            "November 2026 220,00 × 5 % 11,00",
            "Base imposable / Taxable base 1 000,00",
            "Total des retenues / Total deductions 291,80",
            "Rappel, Transport, novembre 2026 / Adjustment, Transport, November 2026 -30,00",
            "Total des avantages / Total benefits 410,00",
            "Net à payer / Net pay 1 338,20 USD",
        ):
            trouve = texte.find(attendu, position)
            self.assertGreater(trouve, 0, (attendu, texte))
            position = trouve

    def test_a_trop_percu(self):
        """R9 and R10 on paper, in the report and in « Calcul »."""
        agent = self.engager()
        self.fermer(OCT, NOV)
        self.ouvrir()
        self.absent(agent, OCT, date(2026, 11, 30))
        cloture = self.soumettre()
        texte = self.imprimer(agent)
        self.assertIn(
            "Trop-perçu, reporté à la paie suivante / Overpayment, carried to the next pay -501,80",
            texte,
        )
        self.assertIn("Net à payer / Net pay 0,00 USD", texte)
        ligne = next(li for li in cloture.controle["agents"] if li["agent"] == agent.pk)
        causes = {c["code"]: c for c in ligne["causes"]}
        self.assertEqual(causes["trop_percu"]["detail"], "Retenu : 0,00 USD, reste dû : 501,80 USD")
        self.assertEqual(
            causes["rappel"]["detail"],
            "−1 523,60 USD ; octobre 2026, novembre 2026 : Jours d'absence injustifiée : 0 → 26",
        )
        self.assertFalse(any(c["anomalie"] for c in ligne["causes"]))
        self.approuver(cloture)
        self.ouvrir(JAN)
        self.soumettre()
        self.assertIn("Trop-perçu / Overpayment 501,80", self.imprimer(agent))

    def test_calcul(self):
        """S1, computed then saved."""
        agent, parti = self.engager(), self.engager()
        self.fermer(NOV)
        self.ouvrir()
        self.promouvoir(agent)
        self.sortir(parti, date(2026, 10, 31), **self.DECISION, **self.validee(parti, T.SORTIE))
        corps = self.calcul(mois="2026-12")
        self.assertEqual((corps["rappels"], corps["total"]["total_rappels"]), (1, "158.20"))
        self.assertEqual(
            [(r["matricule"], r["net"], r["mois"]) for r in corps["rappels_sans_paie"]],
            [(parti.matricule, "-1021.80", ["2026-11"])],
        )
        detail = self.calcul(agent, mois="2026-12")
        (rappel,) = detail["rappels"]
        self.assertEqual((rappel["mois"], rappel["net"]), ("2026-11", "158.20"))
        self.assertEqual(
            rappel["causes"],
            [{"code": "grade", "libelle": "Changement de grade",
              "detail": "Grade GA → GB, promotion au 01/11/2026", "anomalie": False}],
        )  # fmt: skip
        self.assertEqual(rappel["lignes"][0]["montant"], "220.00")
        self.assertIsNone(detail["trop_percu"])
        self.soumettre()
        apres = self.calcul(mois="2026-12")
        for c in (corps, apres):
            c.pop("enregistre")
        self.assertEqual(apres, {**corps, "source": apres["source"]})
        self.assertEqual(self.calcul(agent, mois="2026-12")["rappels"], detail["rappels"])

    def test_a_file_altered_by_hand_stops_the_closing(self):
        """B8."""
        agent = self.engager()
        self.fermer(NOV)
        self.ouvrir()
        self.enfant(agent, date(2026, 10, 10))
        self.assertIn("1 écart sans cause enregistrée", message(self.soumettre))
        justifications.justifier(
            self.periode, agent, "rappel", "Enfant oublié à l'engagement.", self.agent_rem
        )
        self.soumettre()

    def test_who_reads(self):
        """P1, P2."""
        agent = self.engager()
        self.fermer(NOV)
        self.ouvrir()
        lisent = {"Rémunération", "Chef de service — Rémunération", "Direction RH"}
        for groupe in [*GROUPS, None]:
            client = self.api(self.compte(groupe) if groupe else None)
            attendu = 401 if groupe is None else 200 if groupe in lisent else 403
            for url in ("calcul/", f"calcul/{agent.pk}/", "controle/"):
                url = f"/api/paie/{url}?mois=2026-12"
                self.assertEqual(client.get(url).status_code, attendu, (groupe, url))
                refus = {401, 403, 405}
                for ecrire in (client.post, client.put, client.delete):
                    self.assertIn(ecrire(url).status_code, refus, (groupe, url))

    def test_no_secret_in_a_cause(self):
        """P3."""
        agent = self.engager()
        self.type_sanction = TypeSanction.objects.create(
            code="TRET", nom="Blâme secret", type_document=self.dec, retenue=True,
            date_ouverture=D2015,
        )  # fmt: skip
        self.fermer(NOV)
        self.ouvrir()
        self.famille(agent)
        cas.CarriereTests.sanction(self, agent, 20)
        suspension = self.suspendre(agent, date(2026, 11, 20), date(2027, 11, 19))
        Reprise.objects.create(
            agent=agent, suspension=suspension, date_reprise=date(2026, 11, 27), **self.DECISION
        )
        (rappel,) = self.calcul(agent, mois="2026-12")["rappels"]
        self.assertTrue(rappel["causes"])
        for secret in ("Enfant N", "Epouse", "secret", "Retards", "isponibilit"):
            self.assertNotIn(secret, str(rappel["causes"]))
