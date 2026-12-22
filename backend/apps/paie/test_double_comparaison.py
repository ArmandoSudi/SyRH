"""The comparison with the official payroll, its explanations and the switch (parallel run D10 to
D23; validation K1 to K12, A3, A7 to A14)."""

from datetime import date
from decimal import Decimal
from io import BytesIO

from django.core.exceptions import PermissionDenied
from django.db import connection
from django.test.utils import CaptureQueriesContext
from openpyxl import load_workbook

from apps.agents.models import Agent, Contrat
from apps.audit.models import EntreeAudit
from apps.validations import services
from apps.validations.models import RegleApprobation

from . import (
    double_bascule,
    double_comparaison,
    double_paie,
    impression,
    justifications,
    periodes,
    virements,
)
from .calcul_mois import PaieDuMois
from .controle import a_justifier
from .controle import lire as controle
from .double_exemple import exemple
from .models import BasculePaie, ExplicationDouble, LigneBulletin
from .test_double_paie import URL, DoubleBase
from .test_periodes import DEC, JAN, MOTIF, NOV, message
from .test_prestation import D2015, le
from .test_prets import PretsBase
from .test_rappels import RappelsBase
from .testing import rangees

RAISON = "Arrondi au centime de la paie officielle"
FEV = NOV.replace(year=2027, month=2)
GAINS, RETENUES = double_comparaison.GAINS, double_comparaison.RETENUES


class ComparaisonBase(DoubleBase):
    def comparer(self, mois=NOV) -> dict:
        return double_comparaison.comparer(self.lire(mois))

    def ecarts(self, agent, mois=NOV) -> list[tuple]:
        """(item, SyRH, official, effect) of an agent."""
        ligne = next((li for li in self.comparer(mois)["agents"] if li["agent"] == agent.pk), None)
        return [
            (e["libelle"], e["syrh"], e["officiel"], e["effet"])
            for e in (ligne["ecarts"] if ligne else [])
        ]

    def expliquer(self, *agents, poste, mois=NOV, cause="arrondi", motif=RAISON) -> int:
        return double_comparaison.expliquer(
            self.lire(mois), poste, [a.pk for a in agents], cause, motif, self.agent_rem
        )

    def poste(self, agent, mois=NOV) -> str:
        (ligne,) = (li for li in self.comparer(mois)["agents"] if li["agent"] == agent.pk)
        return ligne["ecarts"][0]["poste"]


class CasTests(ComparaisonBase):
    def test_k1_les_memes_montants(self):
        self.importer()
        rapport = self.comparer()
        self.assertEqual((rapport["ecarts"], rapport["agents"], rapport["postes"]), (0, [], []))
        self.assertGreaterEqual(rapport["compares"], 2)
        self.assertEqual(rapport["totaux"]["ecart"], "0.00")

    def test_sans_chiffres_officiels(self):
        rapport = self.comparer()
        self.assertIsNone(rapport["officiel"])
        self.assertEqual(rapport["agents"], [])

    def test_k2_un_centime(self):
        self.importer({self.a.matricule: {"CNSS": "39.01"}})
        ((_, syrh, officiel, effet),) = self.ecarts(self.a)
        self.assertEqual((syrh, officiel, effet), ("39.00", "39.01", "-0.01"))
        rapport = self.comparer()
        self.assertEqual((rapport["ecarts"], rapport["agents"][0]["ecart"]), (1, "-0.01"))

    def test_k3_le_meme_net_deux_ecarts(self):
        self.importer({self.a.matricule: {"LOG": "0", "Autres gains": "260"}})
        self.assertEqual(
            [e[1:] for e in self.ecarts(self.a)],
            [("0.00", "260.00", "260.00"), ("260.00", "0.00", "-260.00")],
        )
        self.assertEqual(self.comparer()["agents"][0]["ecart"], "0.00")

    def test_k5_un_agent_d_un_seul_cote(self):
        parti = self.agent("Ancien")
        self.importer(sans=(self.b.matricule,), ajouts={parti.matricule: {"SAL-BASE": "500"}})
        self.assertEqual(self.ecarts(parti), [("Absent de SyRH", None, "500.00", "500.00")])
        self.assertEqual(
            self.ecarts(self.b), [("Absent de la paie officielle", "1021.80", None, "-1021.80")]
        )
        self.assertEqual(
            {p["poste"] for p in self.comparer()["postes"]},
            {":presence:syrh", ":presence:officiel"},
        )

    def test_a8_les_ecarts_font_l_ecart_du_net(self):
        self.importer({
            self.a.matricule: {"CNSS": "45", "TRA": "99.99", "Autres retenues": "12.34"},
            self.b.matricule: {"SAL-BASE": "801.10", "IPR": "-5", "Autres gains": "3"},
        })  # fmt: skip
        rapport = self.comparer()
        self.assertEqual(len(rapport["agents"]), 2)
        for ligne in rapport["agents"]:
            effets = sum(Decimal(e["effet"]) for e in ligne["ecarts"])
            self.assertEqual(effets, Decimal(ligne["ecart"]))
        total = sum(Decimal(li["ecart"]) for li in rapport["agents"])
        self.assertEqual(Decimal(rapport["totaux"]["ecart"]), total)

    def test_a7_la_meme_avant_et_apres_la_cloture(self):
        parti = self.agent("Ancien")
        self.importer(
            {self.a.matricule: {"CNSS": "45"}}, sans=(self.b.matricule,),
            ajouts={parti.matricule: {"SAL-BASE": "500"}},
        )  # fmt: skip
        avant = self.comparer()
        self.assertFalse(avant["enregistre"])
        self.approuver(self.soumettre())
        apres = self.comparer()
        self.assertTrue(apres["enregistre"])
        for champ in ("agents", "totaux", "postes", "compares"):
            self.assertEqual(avant[champ], apres[champ], champ)

    def test_un_agent_a_completer(self):
        """D12: named, and compared with nothing."""
        self.importer()
        sans = self.agent("Sans")
        Contrat.objects.create(agent=sans, type_contrat=self.cdi, date_debut=D2015)
        self.importer({sans.matricule: {"SAL-BASE": "500"}})
        rapport = self.comparer()
        self.assertEqual([i["agent"] for i in rapport["incomplets"]], [sans.pk])
        self.assertEqual(rapport["agents"], [])


class ExplicationTests(ComparaisonBase):
    def setUp(self):
        super().setUp()
        self.importer({x.matricule: {"CNSS": "39.01"} for x in (self.a, self.b)})
        self.cnss = self.poste(self.a)

    def a_expliquer(self) -> int:
        return self.comparer()["a_expliquer"]

    def test_k6_a9_elle_tombe_quand_un_montant_change(self):
        self.expliquer(self.a, poste=self.cnss)
        self.assertEqual(self.a_expliquer(), 1)
        self.importer({x.matricule: {"CNSS": "39.01"} for x in (self.a, self.b)})
        self.assertEqual(self.a_expliquer(), 1)  # the same amounts
        self.importer({x.matricule: {"CNSS": "39.02"} for x in (self.a, self.b)})
        self.assertEqual(self.a_expliquer(), 2)
        self.importer({x.matricule: {"CNSS": "39.01"} for x in (self.a, self.b)})
        self.assertEqual(self.a_expliquer(), 1)
        self.trois_jours(self.a)  # now SyRH's side
        self.assertEqual(
            [e["explication"]["valable"] for li in self.comparer()["agents"]
             for e in li["ecarts"] if e["poste"] == self.cnss and e["explication"]],
            [False],
        )  # fmt: skip

    def test_k7_plusieurs_agents_ensemble(self):
        reponse = self.api(self.agent_rem).post(
            f"{URL}2026-11/explications/",
            {"poste": self.cnss, "agents": [self.a.pk, self.b.pk], "cause": "regle",
             "motif": "  Autre règle   d'arrondi  "},
            format="json",
        )  # fmt: skip
        self.assertEqual((reponse.status_code, reponse.json()), (200, {"nombre": 2}))
        rapport = self.comparer()
        self.assertEqual(rapport["a_expliquer"], 0)
        self.assertEqual(
            rapport["causes"],
            [{"cause": "regle", "libelle": "Règle différente", "ecarts": 2, "effet": "-0.02"}],
        )
        self.assertEqual(
            {x.motif for x in ExplicationDouble.objects.all()}, {"Autre règle d'arrondi"}
        )
        self.assertEqual(EntreeAudit.objects.filter(table__model="explicationdouble").count(), 2)

    def test_corriger_et_retirer(self):
        self.expliquer(self.a, poste=self.cnss)
        self.expliquer(self.a, poste=self.cnss, cause="autre", motif="Une autre explication")
        explication = ExplicationDouble.objects.get()
        self.assertEqual(explication.cause, "autre")
        chemin = f"{URL}explications/{explication.pk}/"
        self.assertEqual(self.api(self.directeur).delete(chemin).status_code, 403)
        self.assertEqual(self.api(self.agent_rem).delete(chemin).status_code, 204)
        self.assertEqual(self.api(self.agent_rem).delete(chemin).status_code, 404)
        self.assertEqual(self.a_expliquer(), 2)

    def test_les_refus(self):
        self.assertIn("10 caractères", message(lambda: self.expliquer(
            self.a, poste=self.cnss, motif="Court")))  # fmt: skip
        self.assertIn("500 caractères", message(lambda: self.expliquer(
            self.a, poste=self.cnss, motif="x" * 501)))  # fmt: skip
        self.assertIn("n'existe plus", message(lambda: self.expliquer(
            self.a, self.b, poste=GAINS)))  # fmt: skip
        self.assertFalse(ExplicationDouble.objects.exists())

    def test_a11_les_fichiers(self):
        self.expliquer(self.a, poste=self.cnss)
        api = self.api(self.directeur)
        reponse = api.get(f"{URL}2026-11/fichier/pdf/")
        self.assertEqual(reponse.status_code, 200)
        texte = " ".join(rangees(reponse.content))
        for attendu in (self.a.matricule, self.b.matricule, "39,01", "39,00", "À expliquer",
                        "PROVISOIRE", "Arrondi"):  # fmt: skip
            self.assertIn(attendu, texte)
        wb = load_workbook(BytesIO(api.get(f"{URL}2026-11/fichier/excel/").content))
        self.assertEqual(wb.sheetnames, ["Totaux", "Agents", "Écarts"])
        lignes = {li[0]: li for li in wb["Écarts"].iter_rows(min_row=3, values_only=True)}
        ligne = lignes[self.a.matricule]
        self.assertEqual([round(v, 2) for v in ligne[4:8]], [39.01, 39, 0.01, -0.01])
        self.assertIn(RAISON, ligne[8])
        self.assertEqual(lignes[self.b.matricule][8], "À expliquer")
        filtre = api.get(f"{URL}2026-11/fichier/excel/?etat=a_expliquer&poste={self.cnss}")
        lignes = load_workbook(BytesIO(filtre.content))["Écarts"]
        self.assertEqual(
            [li[0] for li in lignes.iter_rows(min_row=3, values_only=True)], [self.b.matricule]
        )
        self.assertEqual(api.get(f"{URL}2026-11/fichier/word/").status_code, 404)


class BasculeBase(ComparaisonBase):
    """November and December closed; the official payroll differs by a cent for A each month."""

    def clore(self, mois, **options):
        if mois != NOV:
            self.periode = self.demarrer(mois)
        self.approuver(self.soumettre(self.lire(mois)))
        if options.pop("importe", True):
            self.importer({self.a.matricule: {"CNSS": "39.01"}}, mois)
            if options.pop("explique", True):
                self.expliquer(self.a, poste=self.poste(self.a, mois), mois=mois)

    def bascule(self) -> BasculePaie:
        return double_bascule.soumettre(self.agent_rem)

    def basculer(self) -> BasculePaie:
        bascule = self.bascule()
        services.valider(bascule.operation, self.chef_rem)
        services.valider(bascule.operation, self.directeur)
        return bascule

    def manques(self) -> str:
        return message(self.bascule)


class BasculeTests(BasculeBase):
    def test_k8_a3_janvier_est_paye_par_syrh(self):
        self.clore(NOV)
        self.assertIn("Mois clôturés : 1", self.manques())
        self.clore(DEC)
        reponse = self.api(self.agent_rem).post(f"{URL}bascule/")
        self.assertEqual(reponse.status_code, 201, reponse.content)
        bascule = BasculePaie.objects.get()
        self.assertEqual((bascule.mois, bascule.remplace), (JAN, False))
        self.assertEqual([m["mois"] for m in bascule.resume], ["2026-11", "2026-12"])
        self.assertTrue(double_paie.en_double(JAN))  # not before the approval
        services.valider(bascule.operation, self.chef_rem)
        bascule.operation.refresh_from_db()
        self.assertEqual(bascule.operation.statut, "a_approuver")
        self.assertTrue(double_paie.en_double(JAN))
        services.valider(bascule.operation, self.directeur)
        self.assertFalse(double_paie.en_double(JAN))
        self.assertTrue(double_paie.en_double(DEC))
        self.demarrer(JAN)
        self.approuver(self.soumettre(self.lire(JAN)))
        self.assertEqual(virements.empechement(self.lire(JAN)), "")
        self.assertIn("paie officielle", virements.empechement(self.lire(DEC)))
        self.assertNotIn("double", impression.imprimer(self.lire(JAN), self.a.pk).nom)
        self.assertIn("double-paie", impression.imprimer(self.lire(DEC), self.a.pk).nom)

    def test_la_regle_demande_la_direction(self):
        self.assertTrue(RegleApprobation.requise("bascule_paie"))

    def test_k9_un_ecart_a_expliquer(self):
        self.clore(NOV)
        self.clore(DEC, explique=False)
        self.assertEqual(self.manques(), "Décembre 2026 : 1 écart à expliquer.")

    def test_k10_les_deux_mois_se_suivent(self):
        self.clore(NOV)
        self.clore(DEC, importe=False)
        self.clore(JAN)
        self.assertEqual(
            self.manques(), "Décembre 2026 : importez les chiffres de la paie officielle."
        )

    def test_a10_rien_ne_change_pendant_ni_apres(self):
        self.clore(NOV)
        self.clore(DEC)
        poste = self.poste(self.a)
        explication = ExplicationDouble.objects.first()
        actions = (
            lambda: self.importer(),
            lambda: self.expliquer(self.a, poste=poste),
            lambda: double_comparaison.retirer(explication, self.agent_rem),
            lambda: double_paie.annuler(self.agent_rem),
            self.bascule,
        )
        bascule = self.bascule()
        for action in actions:
            self.assertIn("en cours de validation", message(action))
        services.rejeter(bascule.operation, self.chef_rem, MOTIF)
        corps = self.api(self.agent_rem).get(URL).json()
        self.assertEqual(corps["bascule"]["motif_rejet"], MOTIF)
        self.expliquer(self.a, poste=poste)
        self.importer({self.a.matricule: {"CNSS": "39.01"}})
        self.basculer()
        self.assertEqual(BasculePaie.objects.filter(remplace=True).count(), 1)
        for action in actions:
            self.assertIn("est approuvée", message(action))
        self.assertIn(
            "déjà enregistrée",
            message(lambda: double_paie.demarrer(self.demarrer(JAN).mois, self.agent_rem)),
        )

    def test_la_cloture_du_mois_suivant(self):
        """D19, D20: its figures would settle the months of the run."""
        self.clore(NOV)
        self.clore(DEC)
        bascule = self.bascule()
        self.demarrer(JAN)
        cloture = self.soumettre(self.lire(JAN))
        valider = lambda: services.valider(bascule.operation, self.chef_rem)  # noqa: E731
        self.assertIn("La clôture de janvier 2027 est en cours", message(valider))
        self.approuver(cloture)
        self.assertIn("a été clôturée depuis la soumission", message(valider))
        services.rejeter(bascule.operation, self.chef_rem, MOTIF)
        self.importer({}, JAN)
        self.assertEqual(self.basculer().mois, FEV)

    def test_qui_decide(self):
        """Access table: Rémunération submits, its chef validates, the DRH approves."""
        self.clore(NOV)
        self.clore(DEC)
        self.assertEqual(self.api(self.directeur).post(f"{URL}bascule/").status_code, 403)
        bascule = self.bascule()
        with self.assertRaises(PermissionDenied):
            services.valider(bascule.operation, self.agent_rem)
        corps = self.api(self.chef_rem).get("/api/validations/?boite=a_valider")
        (ligne,) = corps.json()
        self.assertEqual((ligne["type_operation"], ligne["mois"]), ("bascule_paie", "2027-01"))
        services.valider(bascule.operation, self.chef_rem)
        with self.assertRaises(PermissionDenied):
            services.valider(bascule.operation, self.chef_rem)

    def test_a13_le_journal(self):
        self.clore(NOV)
        self.clore(DEC)
        self.basculer()
        self.assertTrue(EntreeAudit.objects.filter(table__model="basculepaie").exists())

    def test_elle_ne_change_ni_ne_se_supprime(self):
        self.clore(NOV)
        self.clore(DEC)
        bascule = self.bascule()
        with self.assertRaises(PermissionError):
            bascule.save()
        with self.assertRaises(PermissionError):
            bascule.delete()

    def test_l_etat_de_la_page(self):
        self.clore(NOV)
        self.clore(DEC, explique=False)
        corps = self.api(self.directeur).get(URL).json()
        self.assertEqual(corps["manques"], ["Décembre 2026 : 1 écart à expliquer."])
        self.assertEqual([m["comparaison"]["a_expliquer"] for m in corps["mois"]], [0, 1])
        self.assertIsNone(corps["bascule"])


class ApresTests(BasculeBase, RappelsBase):
    """D20: what SyRH finds for the months the official payroll paid is named, never paid."""

    EN_COURS = NOV

    def jusqu_a(self, mois):
        self.clore(NOV)
        self.clore(DEC)
        self.basculer()
        self.periode = self.demarrer(mois)

    def signales(self, mois=JAN) -> list[tuple]:
        return [
            (r["agent"], r["mois"], r["net"]) for r in PaieDuMois.calculer(mois).rappels_double_paie
        ]

    def test_k11_une_promotion_de_decembre_saisie_apres(self):
        self.jusqu_a(JAN)
        self.assertEqual(self.signales(), [])
        self.promouvoir(self.a, DEC)
        p = self.paie(self.a)
        self.assertEqual((p.rappels, p.trop_percu, str(p.net)), ([], None, "1180.00"))
        self.assertEqual(self.signales(), [(self.a.pk, "2026-12", "158.20")])
        self.assertEqual(self.calcul(mois="2027-01")["rappels_double_paie"][0]["net"], "158.20")
        rapport = controle(self.lire(JAN)).rapport
        self.assertEqual([r["agent"] for r in rapport["rappels_double_paie"]], [self.a.pk])
        self.approuver(self.soumettre())
        self.assertEqual(self.calcul(mois="2027-01")["rappels_double_paie"][0]["net"], "158.20")
        rapport = controle(self.lire(JAN)).rapport
        self.assertEqual(len(rapport["rappels_double_paie"]), 1)
        self.assertFalse(LigneBulletin.objects.filter(rappel__isnull=False).exists())

    def test_pendant_la_double_paie_ils_sont_calcules(self):
        self.clore(NOV)
        self.periode = self.demarrer(DEC)
        self.promouvoir(self.a, NOV)
        self.assertEqual([str(r.net) for r in self.paie(self.a).rappels], ["158.20"])
        self.assertEqual(self.signales(DEC), [])

    def test_k12_une_promotion_de_janvier_saisie_en_fevrier(self):
        self.jusqu_a(JAN)
        self.approuver(self.soumettre())
        self.periode = self.demarrer(FEV)
        self.promouvoir(self.a, JAN)
        self.assertEqual([(r.mois, str(r.net)) for r in self.paie(self.a).rappels],
                         [(JAN, "158.20")])  # fmt: skip
        self.assertEqual(self.signales(FEV), [])

    def test_un_trop_percu_de_la_double_paie(self):
        """November paid in full, the agent gone in October: December owes it, January drops it."""
        self.clore(NOV)
        self.periode = self.demarrer(DEC)
        self.absent(self.b, date(2026, 11, 2), date(2026, 11, 30))
        self.absent(self.b, date(2026, 12, 1), date(2026, 12, 31))
        self.transmettre(DEC)
        p = self.paie(self.b)
        self.assertIsNotNone(p.trop_percu)
        reporte = p.trop_percu.reporte
        self.assertGreater(reporte, 0)
        rapport = controle(self.lire(DEC)).rapport
        for ligne, cause in a_justifier(rapport):
            justifications.justifier(
                self.lire(DEC), Agent.objects.get(pk=ligne["agent"]), cause["code"],
                "Absences vérifiées", self.agent_rem,
            )  # fmt: skip
        cloture = periodes.soumettre(self.lire(DEC), self.agent_rem)
        self.approuver(cloture)
        self.importer({self.a.matricule: {"CNSS": "39.00"}}, DEC)
        self.basculer()
        self.periode = self.demarrer(JAN)
        self.assertIsNone(self.paie(self.b).trop_percu)
        self.assertIn((self.b.pk, "2026-12", f"{-reporte:.2f}"), self.signales())
        self.approuver(self.soumettre())
        self.periode = self.demarrer(FEV)
        self.assertEqual(self.signales(FEV), [])  # said once
        self.assertIsNone(self.paie(self.b).trop_percu)

    def test_a12_la_cnss_en_attente_continue(self):
        """D21."""
        c = self.engager(affilie=False)
        self.jusqu_a(JAN)
        with le(JAN):
            self.affilier(c, JAN)
        p = self.paie(c)
        self.assertEqual([r.mois for r in p.rattrapages], [NOV, DEC])
        self.assertEqual(p.rappels, [])


class ApresPretTests(BasculeBase, PretsBase):
    EN_COURS = NOV

    def test_a12_le_pret_continue(self):
        self.preter(self.a, "1200", 12, NOV)
        self.clore(NOV)
        self.clore(DEC)
        self.basculer()
        self.periode = self.demarrer(JAN)
        (echeance,) = self.paie(self.a).prets
        self.assertEqual(str(echeance.montant), "100.00")
        self.assertEqual(str(echeance.reste), "900.00")


class RequetesTests(ComparaisonBase):
    def compter(self, action) -> int:
        with CaptureQueriesContext(connection) as requetes:
            action()
        return len(requetes)

    def test_a14_le_nombre_de_requetes(self):
        """D24: the same for 2 agents as for 8, live and closed."""

        def mesurer(cnss):
            """Other amounts each time: an import without a change has no audit entry."""
            contenu = exemple(self.lire(), {x.matricule: {"CNSS": cnss} for x in self.agents})
            lecture = self.compter(
                lambda: double_paie.importer(self.lire(), contenu, self.agent_rem)
            )
            return lecture, self.compter(self.comparer)

        self.agents = [self.a, self.b]
        mesurer("39.01")
        peu = mesurer("39.02")
        self.agents += [self.engager() for _ in range(6)]
        self.assertEqual(peu, mesurer("39.03"))
        self.approuver(self.soumettre())
        clos = self.compter(self.comparer)
        self.assertLessEqual(clos, 15)
