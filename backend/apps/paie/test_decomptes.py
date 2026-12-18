"""The final settlement (specs/2026-12-17-final-settlement). The expected amounts of CasTests are
the hand-worked ones of validation.md, written as they are there and never computed here."""

from datetime import date
from decimal import Decimal
from io import StringIO

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.db.models import QuerySet
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext

from apps.accounts.roles import GROUPS
from apps.agents import conges
from apps.agents.models import Sortie
from apps.audit.models import EntreeAudit
from apps.referentiels.models import MotifSortie
from apps.validations import services
from apps.validations.models import Operation
from apps.validations.models import StatutOperation as S

from . import controle, decomptes, impression, virements
from .models import DECOMPTE_FIGE, DecompteFinal, LigneDecompte, Pret, RubriquePaie
from .test_periodes import MOTIF
from .test_prestation import D2015, DEC, NOV
from .test_prets import JAN, MARS, PretsBase
from .testing import rangees

N30, N10, D10 = date(2026, 11, 30), date(2026, 11, 10), date(2026, 12, 10)
RAISON = "Indemnité fixée par la décision DEC/DG/2026/210."


class DecomptesBase(PretsBase):
    """December is the month in progress; November is closed first when a test needs it."""

    def donnees(self, jours="12", **montants) -> dict:
        """`montants`: by code of item, « IND_FIN » for IND-FIN."""
        rubriques = {r.code.replace("-", "_"): r.pk for r in RubriquePaie.objects.all()}
        return {
            "jours_conge": jours,
            "motif_conge": "Jours arrêtés avec l'agent.",
            "lignes": [
                {"rubrique": rubriques[code], "montant": montant, "motif": RAISON}
                for code, montant in montants.items()
            ],
        }

    def demander_decompte(self, agent, jours="12", **montants) -> DecompteFinal:
        return decomptes.saisir(agent, self.donnees(jours, **montants), self.agent_rem)

    def regler(self, agent, jours="12", **montants) -> DecompteFinal:
        decompte = self.demander_decompte(agent, jours, **montants)
        services.valider(decompte.operation, self.chef_rem)
        return DecompteFinal.objects.get(pk=decompte.pk)

    def deces(self, agent, jour) -> Sortie:
        motif, _ = MotifSortie.objects.get_or_create(
            code="TDCD",
            defaults={"nom": "Décès", "deces": True, "type_document": self.dec,
                      "date_ouverture": D2015},
        )  # fmt: skip
        return Sortie.objects.create(agent=agent, motif=motif, date_sortie=jour)

    def net(self, agent) -> str:
        p = self.paie(agent)
        self.assertEqual(p.problemes, [])
        return str(p.net)


class CasTests(DecomptesBase):
    """B1: E1 to E13."""

    def parti(self, jour, ech=None):
        agent = self.engager(ech)
        self.fermer(NOV)
        self.sortir(agent, jour)
        self.ouvrir()
        return agent

    def test_e1_e3_e12_gone_in_the_month(self):
        agent = self.parti(D10)
        self.assertEqual(self.net(agent), "319.20")
        self.regler(agent)
        self.assertEqual(self.net(agent), "679.20")
        p = self.paie(agent)
        self.assertEqual((str(p.total_decompte), str(p.base_cotisations)), ("360.00", "240.00"))
        for montants, net in (({"IND_FIN": "780"}, "1459.20"), ({"AVA": "50"}, "629.20")):
            decomptes.annuler(DecompteFinal.objects.get(retire=False), MOTIF, self.agent_rem)
            self.regler(agent, **montants)
            self.assertEqual(self.net(agent), net)

    def test_e2_e9_e11_gone_before_the_month(self):
        agent = self.engager()
        self.sortir(agent, N10)
        self.fermer(NOV)
        self.ouvrir()
        self.assertIsNone(self.paie(agent))
        self.regler(agent)
        p = self.paie(agent)
        self.assertEqual((str(p.net), p.jours_service, p.jours_dus), ("360.00", 0, 0))
        self.clore()
        self.ouvrir(JAN)
        self.assertIsNone(self.paie(agent))
        self.regler(agent, "0", IND_FIN="100")  # E11
        self.assertEqual(self.net(agent), "100.00")

    def test_e9_half_days(self):
        agent = self.parti(N30)
        self.regler(agent, "2.5")
        self.assertEqual(self.net(agent), "75.00")

    def test_e4_a_loan_settled(self):
        agent = self.engager()
        pret = self.preter(agent, mois=NOV)
        self.fermer(NOV)
        self.sortir(agent, D10)
        self.ouvrir()
        self.regler(agent, IND_FIN="780")
        self.assertEqual(self.net(agent), "359.20")
        self.assertEqual(str(self.paie(agent).reste_du), "0.00")
        self.clore()
        self.assertEqual(self.reste(pret), "0.00")

    def test_e5_a_loan_larger_than_the_pay(self):
        agent = self.engager()
        self.fermer(NOV)
        pret = self.preter(agent, "2400")
        self.sortir(agent, D10)
        self.ouvrir()
        self.regler(agent)
        self.assertEqual(self.net(agent), "0.00")
        self.assertEqual(str(self.paie(agent).reste_du), "1720.80")
        self.clore()
        self.assertEqual(self.reste(pret), "1720.80")

    def test_e13_suspended_or_not_begun(self):
        agent = self.engager()
        self.fermer(NOV)
        premier = self.preter(agent, "2400")
        self.changer(premier, "suspension", premier_mois=DEC, nombre_mois=1)
        second = self.preter(agent, "100", 1, mois=MARS)
        self.sortir(agent, D10)
        self.ouvrir()
        self.assertEqual(self.net(agent), "319.20")
        self.regler(agent)
        p = self.paie(agent)
        self.assertEqual(
            [(r.pret.pk, str(r.montant), str(r.reste)) for r in p.prets],
            [(premier.pk, "679.20", "1720.80"), (second.pk, "0.00", "100.00")],
        )
        self.assertEqual((str(p.net), str(p.reste_du)), ("0.00", "1820.80"))

    def test_e6_e7_the_trop_percu(self):
        agent = self.engager()
        self.fermer(NOV)
        self.trois_jours_tardifs(agent)
        self.sortir(agent, N30)
        self.ouvrir()
        self.transmettre(DEC)
        self.regler(agent)
        self.assertEqual(self.net(agent), "272.10")
        decomptes.annuler(DecompteFinal.objects.get(), MOTIF, self.agent_rem)
        self.regler(agent, "1")
        self.assertEqual(self.net(agent), "0.00")
        self.assertEqual(str(self.paie(agent).reste_du), "57.90")

    def test_e8_the_grade_of_the_last_day(self):
        agent = self.parti(N30, self.eb)
        self.regler(agent)
        self.assertEqual(self.net(agent), "461.54")

    def test_e10_the_cnss_to_catch_up(self):
        agent = self.en_attente(jour=DEC)
        self.fermer(NOV)
        self.sortir(agent, N30)
        self.ouvrir()
        self.regler(agent)
        self.assertEqual(self.net(agent), "321.00")


class SaisieTests(DecomptesBase):
    """B2 to B6."""

    def test_b2_the_days_proposed(self):
        agent = self.engager(debut=date(2024, 1, 1))
        sortie = self.sortir(agent, D10)
        solde = conges.solde(conges.agent_pour_conges(agent.pk), D10)
        self.assertGreater(solde, 0)
        propose = decomptes.proposition(sortie)
        self.assertEqual((propose.solde, propose.jours), (solde, solde))
        decompte = self.demander_decompte(agent, str(solde))
        self.assertEqual((decompte.motif_conge, decompte.solde_conge), ("", solde))
        for solde_lu, deja, jours in ((None, 0, 0), (-3, 0, 0), (10, 4, 6), (10, 12, 0)):
            lu = None if solde_lu is None else Decimal(solde_lu)
            self.assertEqual(decomptes.Proposition(lu, Decimal(deja)).jours, jours)

    def test_b2_the_days_already_paid(self):
        agent = self.engager(debut=date(2024, 1, 1))
        self.fermer(NOV)
        sortie = self.sortir(agent, N30)
        solde = decomptes.proposition(sortie).jours
        self.ouvrir()
        self.regler(agent, "5")
        self.assertEqual(decomptes.proposition(sortie).deja_payes, 0)
        self.clore()
        propose = decomptes.proposition(sortie)
        self.assertEqual((propose.deja_payes, propose.jours), (5, solde - 5))

    def test_b3_refused_with_its_reason(self):
        agent = self.engager()
        self.assertEqual(
            self.refus(lambda: self.demander_decompte(agent)), {"agent": [decomptes.SANS_SORTIE]}
        )
        self.fermer(NOV)
        self.sortir(agent, N30)
        fin, base = (RubriquePaie.objects.get(code=c).pk for c in ("IND-FIN", "SAL-BASE"))
        ligne = {"rubrique": fin, "montant": "10", "motif": RAISON}
        for valeurs, champ, texte in (
            ({"jours_conge": ""}, "jours_conge", decomptes.REQUIS),
            ({"jours_conge": "-1"}, "jours_conge", "par demi-journée"),
            ({"jours_conge": "1.2"}, "jours_conge", "par demi-journée"),
            ({"jours_conge": "NaN"}, "jours_conge", "par demi-journée"),
            ({"jours_conge": "366"}, "jours_conge", "par demi-journée"),
            ({"motif_conge": "court"}, "motif_conge", "n'est pas celui du solde"),
            ({"lignes": [{**ligne, "rubrique": base}]}, "lignes.0.rubrique", "Choisissez"),
            ({"lignes": [{**ligne, "rubrique": None}]}, "lignes.0.rubrique", "Choisissez"),
            ({"lignes": [ligne, ligne]}, "lignes.1.rubrique", "déjà dans le décompte"),
            ({"lignes": [{**ligne, "montant": "0"}]}, "lignes.0.montant", "supérieur à zéro"),
            ({"lignes": [{**ligne, "montant": "1.005"}]}, "lignes.0.montant", "deux décimales"),
            (
                {"lignes": [{**ligne, "montant": "9" * 12}]},
                "lignes.0.montant",
                decomptes.TROP_GRAND,
            ),
            ({"lignes": [{**ligne, "motif": " "}]}, "lignes.0.motif", decomptes.MOTIF_COURT),
            (self.donnees(AVA="400"), "lignes", "de 40,00 USD"),
        ):
            with self.subTest(valeurs):
                donnees = {**self.donnees(), **valeurs}
                erreurs = self.refus(lambda d=donnees: decomptes.saisir(agent, d, self.agent_rem))
                self.assertEqual(list(erreurs), [champ])
                self.assertIn(texte, erreurs[champ][0])
        self.assertFalse(DecompteFinal.objects.exists())
        self.assertFalse(Operation.objects.filter(type_operation="decompte_final").exists())

    def test_b3_b4_one_at_a_time_and_validated_by_someone_else(self):
        agent = self.engager()
        self.fermer(NOV)
        self.sortir(agent, N30)
        self.ouvrir()
        decompte = self.demander_decompte(agent)
        self.assertEqual(decompte.operation.statut, S.SOUMISE)
        self.assertFalse(decompte.operation.approbation_requise)
        autre = self.refus(lambda: self.demander_decompte(agent))
        self.assertEqual(autre, {"agent": [decomptes.EN_VALIDATION]})
        self.assertIsNone(self.paie(agent))
        with self.assertRaises(PermissionDenied):
            services.valider(decompte.operation, self.agent_rem)
        services.rejeter(decompte.operation, self.chef_rem, MOTIF)
        self.assertIsNone(self.paie(agent))
        self.assertIn("rejeté", self.refus(lambda: self.demander_decompte(agent))["agent"][0])
        decompte = decomptes.corriger(decompte, self.donnees("3", IND_PRE="50"), self.agent_rem)
        self.assertEqual([str(li.montant) for li in decompte.lignes.all()], ["50.00"])
        with self.assertRaises(ValidationError):  # back in the circuit
            decomptes.corriger(decompte, self.donnees(), self.agent_rem)
        services.rejeter(decompte.operation, self.chef_rem, MOTIF)
        decomptes.retirer(decompte, self.agent_rem)
        self.assertIsNone(self.paie(agent))
        self.regler(agent)
        self.assertIn("paiement", self.refus(lambda: self.demander_decompte(agent))["agent"][0])
        self.assertEqual(self.net(agent), "360.00")
        trace = EntreeAudit.objects.filter(module="paie", objet_libelle__startswith="Décompte")
        self.assertTrue(trace.exists())

    def test_b5_the_balance_changed_since(self):
        agent = self.engager(debut=date(2024, 1, 1))
        self.fermer(NOV)
        self.sortir(agent, N30)
        decompte = self.demander_decompte(agent)
        QuerySet(DecompteFinal).filter(pk=decompte.pk).update(solde_conge=Decimal("1"))
        operation = Operation.objects.get(pk=decompte.operation_id)
        with self.assertRaises(ValidationError) as contexte:
            services.valider(operation, self.chef_rem)
        self.assertIn("Le solde de congé a changé", str(contexte.exception))
        services.rejeter(operation, self.chef_rem, MOTIF)
        decompte = decomptes.corriger(decompte, self.donnees(), self.agent_rem)
        services.valider(decompte.operation, self.chef_rem)

    def test_b6_frozen_then_cancelled_until_a_closing_holds_it(self):
        agent = self.engager()
        self.fermer(NOV)
        self.sortir(agent, N30)
        self.ouvrir()
        decompte = self.regler(agent, IND_FIN="10")
        decompte.jours_conge = 1
        ligne = decompte.lignes.get()
        ligne.montant = 5
        for faire in (
            decompte.save,
            ligne.save,
            ligne.delete,
            LigneDecompte(decompte=decompte, rubrique=ligne.rubrique, montant=1, motif="x").save,
        ):
            with self.assertRaisesMessage(ValidationError, DECOMPTE_FIGE):
                faire()
        with self.assertRaises(PermissionError):
            decompte.delete()
        rubrique = RubriquePaie.objects.get(code="IND-FIN")
        rubrique.nature = "retenue"
        with self.assertRaises(ValidationError):
            rubrique.save()
        self.assertIn(
            "motif", self.refus(lambda: decomptes.annuler(decompte, "court", self.agent_rem))
        )
        cloture = self.soumettre()
        refus = self.refus(lambda: decomptes.annuler(decompte, MOTIF, self.agent_rem))
        self.assertEqual(refus, {"": [decomptes.DEJA_PAYE]})
        self.rejeter(cloture)
        decomptes.annuler(decompte, MOTIF, self.agent_rem)
        self.assertIsNone(self.paie(agent))


class PaiementTests(DecomptesBase):
    """B7 to B11."""

    def prete(self, jour=N30, pret=None, **montants):
        agent = self.engager()
        self.fermer(NOV)
        if pret:
            self.preter(agent, pret, 1)
        self.sortir(agent, jour)
        self.ouvrir()
        return agent, self.regler(agent, **montants)

    def test_b7_a_rejected_closing_gives_it_back(self):
        agent, decompte = self.prete()
        self.rejeter(self.soumettre())
        self.assertFalse(decomptes.payes().exists())
        self.assertEqual(self.net(agent), "360.00")
        self.clore()
        self.assertEqual([b.decompte_id for b in decomptes.payes()], [decompte.pk])

    def test_nothing_due_nor_owed(self):
        """An empty décompte closes the exit: a payslip of zero, left out of the transfer."""
        agent = self.engager()
        self.fermer(NOV)
        self.sortir(agent, N30)
        self.ouvrir()
        self.regler(agent, "0")
        self.assertEqual(self.net(agent), "0.00")
        cloture = self.soumettre()
        self.approuver(cloture)
        self.assertNotIn(agent.pk, [p.bulletin.agent_id for p in virements.lire(cloture).a_payer])
        self.assertTrue(decomptes.payes().filter(agent=agent).exists())

    def test_b7_validated_while_the_closing_waits(self):
        agent = self.engager()
        self.fermer(NOV)
        self.sortir(agent, N30)
        self.ouvrir()
        cloture = self.soumettre()
        self.regler(agent)
        self.approuver(cloture)
        self.ouvrir(JAN)
        self.assertEqual(self.net(agent), "360.00")

    def test_b8_no_adjustment_afterwards(self):
        autre = self.engager()
        agent, _ = self.prete(D10, IND_FIN="100")
        self.clore()
        self.ouvrir(JAN)
        self.classer(agent, self.eb, DEC, **self.DECISION)  # computed again, for a real reason
        self.assertIsNone(self.paie(agent))
        self.assertEqual(str(self.paie(autre).net), "1021.80")
        (reste,) = self.calcul(mois="2027-01")["rappels_sans_paie"]
        # 8 days at 1 000 for 780, less 5 %, 2 % and the tax: never the 460 of the settlement.
        self.assertEqual(reste["agent"], agent.pk)
        self.assertLess(Decimal(reste["net"]), 100)
        self.assertGreater(Decimal(reste["net"]), 0)

    def test_b8_paid_for_it_alone(self):
        agent, _ = self.prete()
        self.clore()
        self.ouvrir(JAN)
        self.promouvoir(agent)  # computed again, for a real reason
        self.assertIsNone(self.paie(agent))
        (reste,) = self.calcul(mois="2027-01")["rappels_sans_paie"]
        self.assertEqual((reste["mois"], reste["net"]), (["2026-11"], "158.20"))

    def test_b9_the_payslip(self):
        agent, _ = self.prete(D10, "3000", IND_FIN="100")
        self.clore()
        bulletin = self.bulletin(agent, self.periode.clotures.get())
        self.assertEqual(str(bulletin.net), "0.00")
        self.assertEqual(
            list(bulletin.lignes.filter(decompte=True).values_list("rubrique__code", flat=True)),
            ["IND-CGE", "IND-FIN"],
        )

        def lignes():
            return rangees(impression.imprimer(self.periode, agent.pk).contenu)

        avant = lignes()
        for textes in (
            ("Décompte final / Final settlement",),
            ("Indemnité de congé non pris / Unused leave allowance", "12 j / d", "30,00", "360,00"),
            ("Indemnité de fin de service", "100,00"),
            ("reste / left 2 220,80", "779,20"),
        ):
            self.assertTrue(any(all(t in li for t in textes) for li in avant), (textes, avant))
        self.assertEqual(lignes(), avant)

    def test_b10_the_control_report(self):
        agent, _ = self.prete(pret="100")

        def causes():
            rapport = controle.lire(self.periode).rapport
            ligne = next(li for li in rapport["agents"] if li["agent"] == agent.pk)
            self.assertFalse(any(c["anomalie"] for c in ligne["causes"]), ligne)
            return {c["code"]: c["detail"] for c in ligne["causes"]}

        # Paid in November, gone, and paid for the settlement alone.
        vues = causes()
        self.assertIn("Indemnité de congé non pris", vues["decompte"])
        self.assertIn("avec le décompte final", vues["pret"])
        self.clore()
        self.ouvrir(JAN)
        self.assertEqual(causes(), {"decompte": "Payé avec la paie de décembre 2026"})

    def test_b10_back_on_the_pay(self):
        """Gone in October, settled in December: not an entry without an event."""
        self.fermer(NOV)
        agent = self.engager()
        self.sortir(agent, date(2026, 10, 30))
        self.ouvrir()
        self.regler(agent)
        ligne = next(
            li for li in controle.lire(self.periode).rapport["agents"] if li["agent"] == agent.pk
        )
        self.assertEqual([c["code"] for c in ligne["causes"]], ["decompte"])
        self.assertFalse(ligne["causes"][0]["anomalie"])

    def test_b11_after_a_death(self):
        agent = self.famille(self.engager(), enfants=1)
        self.fermer(NOV)
        self.deces(agent, D10)
        self.ouvrir()
        self.regler(agent)
        cloture = self.soumettre()
        self.approuver(cloture)
        ecartes = {p.bulletin.agent_id: p for p in virements.lire(cloture).ecartes}
        paiement = ecartes[agent.pk]
        self.assertEqual(paiement.motif, virements.Motif.DECES)
        self.assertIn("Epouse (épouse)", paiement.detail)
        self.assertIn("(fille)", paiement.detail)


class ApiTests(DecomptesBase):
    """B12, P1 to P3 and the answers of the API."""

    URL = "/api/paie/decomptes/"

    def ligne(self, agent, client=None) -> dict:
        corps = (client or self.api(self.agent_rem)).get(self.URL).json()
        return next(li for li in corps["lignes"] if li["agent"] == agent.pk)

    def test_from_the_estimate_to_the_payslip(self):
        agent = self.engager(debut=date(2024, 1, 1))  # E1, 4.00 of seniority bonus, a loan of 100
        self.fermer(NOV)
        self.preter(agent, "100", 1)
        self.sortir(agent, D10)
        client = self.api(self.agent_rem)
        vue = self.ligne(agent)
        self.assertEqual((vue["etat"], vue["prets_reste"]), ("a_preparer", "100.00"))
        propose = client.post(f"{self.URL}estimation/", {"agent": agent.pk}, format="json").json()
        self.assertGreater(propose["proposition"]["jours"], 0)
        self.assertEqual(propose["paie"]["mois"], "2026-12")
        donnees = {**self.donnees(), "agent": agent.pk, "motif_conge": ""}
        estime = client.post(f"{self.URL}estimation/", donnees, format="json").json()["paie"]
        self.assertEqual((estime["net"], estime["decompte"]["reste_du"]), ("583.20", "0.00"))
        refus = client.post(self.URL, donnees, format="json")
        self.assertEqual((refus.status_code, list(refus.json())), (400, ["motif_conge"]))
        reponse = client.post(self.URL, {**self.donnees(), "agent": agent.pk}, format="json")
        self.assertEqual(reponse.status_code, 201, reponse.content)
        pk = reponse.json()["id"]
        self.assertEqual(self.ligne(agent)["etat"], "attente")
        services.valider(DecompteFinal.objects.get(pk=pk).operation, self.chef_rem)
        self.assertEqual((self.ligne(agent)["etat"], self.ligne(agent)["mois"]),
                         ("a_payer", "2026-12"))  # fmt: skip
        self.ouvrir()
        estime["decompte"]["decompte"] = pk  # it had no number before it was saved
        self.assertEqual(client.get(f"{self.URL}{pk}/").json()["paie"], estime)
        calcul = self.calcul(agent, mois="2026-12")
        self.assertEqual((calcul["net"], calcul["total_decompte"]), ("583.20", "360.00"))
        self.assertEqual(calcul["decompte"]["decompte"], pk)
        self.assertEqual(self.calcul(mois="2026-12")["decomptes"], 1)
        self.clore()
        vue = self.ligne(agent)
        self.assertEqual(
            (vue["etat"], vue["net"], vue["reste_du"], vue["prets_reste"], vue["provisoire"]),
            ("paye", "583.20", "0.00", "0.00", False),
        )
        paye = client.get(f"{self.URL}{pk}/").json()["paie"]
        self.assertEqual(paye, {**estime, "payee": True})

    def test_rejected_cancelled_and_old(self):
        agent, ancien = self.engager(), self.engager()
        self.sortir(ancien, date(2026, 8, 31))
        self.fermer(NOV)
        self.sortir(agent, N30)
        client = self.api(self.agent_rem)
        self.assertEqual(self.ligne(ancien)["etat"], "ancienne")
        decompte = self.demander_decompte(agent)
        services.rejeter(decompte.operation, self.chef_rem, MOTIF)
        vue = self.ligne(agent)
        self.assertEqual((vue["etat"], vue["decompte"]["motif_rejet"]), ("rejete", MOTIF))
        un = f"{self.URL}{decompte.pk}/"
        self.assertEqual(client.patch(un, self.donnees("3"), format="json").status_code, 200)
        services.valider(Operation.objects.get(pk=decompte.operation_id), self.chef_rem)
        reponse = client.post(f"{un}annuler/", {"motif": MOTIF}, format="json")
        self.assertEqual(reponse.status_code, 204)
        etats = [li["etat"] for li in client.get(self.URL).json()["lignes"]
                 if li["agent"] == agent.pk]  # fmt: skip
        self.assertEqual(etats, ["a_preparer", "annule"])
        self.assertIsNone(client.get(un).json()["paie"])
        self.assertEqual(client.post(f"{un}retirer/").status_code, 400)

    def test_p1_p2_who_may(self):
        agent = self.engager()
        self.fermer(NOV)
        self.sortir(agent, N30)
        decompte = self.regler(agent)
        ecrivent = {"Rémunération", "Chef de service — Rémunération"}
        saisie = {**self.donnees(), "agent": agent.pk}
        un = f"{self.URL}{decompte.pk}/"
        for groupe in GROUPS:
            client = self.api(self.compte(groupe))
            code = 200 if groupe in ecrivent | {"Direction RH"} else 403
            with self.subTest(groupe):
                self.assertEqual(client.get(self.URL).status_code, code)
                self.assertEqual(client.get(un).status_code, code)
                if groupe in ecrivent:
                    continue
                for chemin in (self.URL, f"{self.URL}estimation/", f"{un}retirer/",
                               f"{un}annuler/"):  # fmt: skip
                    self.assertEqual(client.post(chemin, saisie, format="json").status_code, 403)
                self.assertEqual(client.patch(un, saisie, format="json").status_code, 403)
        self.assertEqual(self.api().get(self.URL).status_code, 401)
        self.assertFalse(DecompteFinal.objects.get().retire)

    def test_p3_validations_shows_it_to_the_pay_profiles(self):
        agent = self.engager()
        self.fermer(NOV)
        self.sortir(agent, N30)
        decompte = self.demander_decompte(agent, IND_FIN="780")
        url = f"/api/validations/{decompte.operation_id}/"
        vu = self.api(self.chef_rem).get(url).json()["decompte"]
        self.assertEqual(
            (vu["jours_conge"], vu["lignes"][0]["montant"], vu["sortie"], vu["dernier_net"]["net"]),
            (12.0, "780.00", "2026-11-30", "1021.80"),
        )
        self.assertIsNone(self.api(self.compte("Gestion de carrière")).get(url).json()["decompte"])

    def test_b12_the_queries_do_not_grow(self):
        client = self.api(self.agent_rem)
        agents = [self.engager() for _ in range(20)]
        self.fermer(NOV)
        self.ouvrir()

        def requetes(chemin):
            with CaptureQueriesContext(connection) as contexte:
                self.assertEqual(client.get(chemin).status_code, 200)
            return len(contexte)

        chemins = (self.URL, "/api/paie/calcul/?mois=2026-12")

        def partir(choix):
            for agent in choix:
                self.sortir(agent, N30)
                self.regler(agent, IND_FIN="10")

        partir(agents[:2])
        for chemin in chemins:
            requetes(chemin)  # the first call fills the caches
        avant = [requetes(c) for c in chemins]
        partir(agents[2:])
        self.assertEqual([requetes(c) for c in chemins], avant)


@override_settings(DEBUG=True)
class DemoTests(TestCase):
    """Plan 4.1."""

    def lancer(self, commande="create_demo_decomptes", **options) -> str:
        out = StringIO()
        call_command(commande, stdout=out, **options)
        return out.getvalue()

    def test_loaded_once(self):
        with override_settings(DEBUG=False), self.assertRaises(CommandError):
            self.lancer()
        self.lancer("create_demo_users", password="demo-test")
        self.lancer("create_demo_sorties")
        self.lancer("create_demo_agents")
        with self.assertRaisesMessage(CommandError, "Lancez d'abord"):
            self.lancer()
        self.lancer("create_demo_periodes")
        self.assertIn("2 créés, 1 décès", self.lancer())
        traces = EntreeAudit.objects.count()
        self.assertIn("0 créés, 0 décès", self.lancer())
        self.assertEqual(EntreeAudit.objects.count(), traces)
        self.assertEqual(
            sorted(DecompteFinal.objects.values_list("operation__statut", flat=True)),
            ["soumise", "validee"],
        )
        bancaire = Pret.objects.get(nature="pret_bancaire")
        self.assertEqual(
            (bancaire.agent.matricule, bancaire.cause, bancaire.operation.statut),
            ("ARPTC/0022/2015", "deces", "validee"),
        )
