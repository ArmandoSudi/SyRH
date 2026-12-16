"""The transfer orders (specs/2026-12-16-bank-transfer). The amounts of CasTests are those of
validation.md, written as they are there and never computed here."""

import io
from datetime import date, timedelta
from decimal import Decimal
from io import StringIO
from threading import Barrier, Thread
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.db import IntegrityError, connection, transaction
from django.db.models import QuerySet
from django.test import TestCase, TransactionTestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from openpyxl import load_workbook

from apps.accounts.roles import GROUPS
from apps.agents import comptes
from apps.agents.models import Agent, CompteBancaire
from apps.audit.models import EntreeAudit
from apps.referentiels.models import Banque, Categorie, Grade
from apps.validations import services
from apps.validations.models import Operation, StatutOperation, TypeOperation

from . import calcul_mois, periodes, virements
from .models import (
    BulletinPaie,
    CloturePaie,
    EtatPeriode,
    LigneVirement,
    OrdreVirement,
    PeriodePaie,
)
from .test_comptes import ComptesBase
from .test_prestation import D2015, DEC, NOV

URL = "/api/paie/virements/"
REFUS = "Compte clôturé selon l'avis de la banque."


class VirementsBase(ComptesBase):
    """November pays the agents of the test only, not the staff that closes it."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        personnel = set(Agent.objects.values_list("pk", flat=True))
        calculer = calcul_mois.calculer
        cls.enterClassContext(patch(
            "apps.paie.calcul_mois.calculer",
            lambda *a, **k: [p for p in calculer(*a, **k) if p.agent.pk not in personnel],
        ))  # fmt: skip

    def nommer(self, nom, ech=None):
        agent = self.engager(ech)
        agent.nom = nom
        agent.save()
        return agent

    def clore(self):
        self.approuver(self.soumettre())
        self.cloture = self.periode.clotures.get(remplace=False)
        return self.cloture

    def ordre(self) -> OrdreVirement:
        v = virements.lire(self.cloture)
        attendu = (len(v.a_payer), virements.somme(v.a_payer))
        return virements.creer(self.periode, attendu, self.agent_rem)

    def motifs(self) -> dict:
        return {p.bulletin.agent_id: str(p.motif) for p in virements.lire(self.cloture).ecartes}

    def ligne(self, agent, ordre=None) -> LigneVirement:
        return LigneVirement.objects.filter(
            bulletin__agent=agent, **({"ordre": ordre} if ordre else {})
        ).latest("pk")

    def get(self, url=f"{URL}?mois=2026-11", user=None):
        return self.api(user or self.agent_rem).get(url)

    def fichier(self, ordre, banque):
        reponse = self.get(f"{URL}{ordre.pk}/fichiers/{banque.pk}/")
        self.assertEqual(reponse.status_code, 200)
        self.entetes = reponse.headers
        return load_workbook(io.BytesIO(reponse.content)).active

    def rangs(self, ordre, banque) -> list[tuple]:
        feuille = self.fichier(ordre, banque)
        return [(n, c, f"{m:.2f}") for n, c, m in feuille.iter_rows(min_row=2, values_only=True)]


class CasTests(VirementsBase):
    """B1: T1 to T4."""

    def etat(self) -> tuple:
        etat = self.get().data["etat_du_mois"]
        self.assertEqual(etat["net"], {"agents": 5, "montant": "5425.40"})
        reste = Decimal(etat["a_payer"]["montant"]) + Decimal(etat["ecarte"]["montant"])
        return etat["vire"]["montant"], f"{reste:.2f}"

    def test_t1_to_t4(self):
        ann, ben, cam, dan, eve = (
            self.nommer(nom, ech)
            for nom, ech in (
                ("Ann", self.ea), ("Ben", self.eb), ("Cam", self.ea), ("Dan", self.ea),
                ("Eve", self.eb),
            )
        )  # fmt: skip
        self.valide(ann, "00012-01")
        self.valide(ben, "00012-02")
        self.saisir(ben, "777-02", self.bik, date(2026, 2, 1))
        self.valide(cam, "777-03", self.bik)
        attente = self.saisir(eve, "777-05", self.bik)
        self.clore()

        # T1
        etat = self.get().data["etat_du_mois"]
        self.assertEqual(
            [(b["code"], b["agents"], b["montant"]) for b in etat["banques"]],
            [("BCF", 2, "2201.80"), ("BIK", 1, "1021.80")],
        )
        self.assertEqual(etat["a_payer"], {"agents": 3, "montant": "3223.60"})
        avis = {v["agent"]: v["avis"] for v in etat["virements"]}
        self.assertEqual((avis[ann.pk], avis[cam.pk]), ("", ""))
        self.assertIn("BIK, à partir du 01/02/2026", avis[ben.pk])
        self.assertEqual(self.motifs(), {dan.pk: "sans_compte", eve.pk: "en_validation"})
        premier = self.ordre()
        self.assertEqual((premier.numero, premier.agents, str(premier.montant)),
                         (1, 3, "3223.60"))  # fmt: skip
        self.assertEqual(
            self.rangs(premier, self.bcf),
            [("Ann", "00012-01", "1021.80"), ("Ben", "00012-02", "1180.00")],
        )
        self.assertIn("virement-BCF-2026-11.xlsx", self.entetes["Content-Disposition"])
        self.assertEqual(self.rangs(premier, self.bik), [("Cam", "777-03", "1021.80")])
        self.assertEqual(self.etat(), ("3223.60", "2201.80"))

        # T2
        services.valider(attente.operation, self.chef_rem)
        second = self.ordre()
        self.assertEqual(self.rangs(second, self.bik), [("Eve", "777-05", "1180.00")])
        self.assertIn("virement-BIK-2026-11-ordre-2.xlsx", self.entetes["Content-Disposition"])
        self.assertEqual(self.get(f"{URL}{second.pk}/fichiers/{self.bcf.pk}/").status_code, 404)
        self.assertEqual(self.etat(), ("4403.60", "1021.80"))

        # T3: she waits for a new account, the old one would be refused again.
        virements.signaler_retour(self.ligne(ann), REFUS, self.chef_rem)
        self.assertEqual(self.etat(), ("3381.80", "2043.60"))
        self.assertEqual(self.motifs(), {ann.pk: "retour", dan.pk: "sans_compte"})
        with self.assertRaisesMessage(ValidationError, virements.PERSONNE):
            self.ordre()
        # The file as sent.
        self.assertEqual(len(self.rangs(premier, self.bcf)), 2)

        # T4
        self.valide(ann, "777-01", self.bik, timezone.localdate())
        troisieme = self.ordre()
        self.assertEqual(self.rangs(troisieme, self.bik), [("Ann", "777-01", "1021.80")])
        self.assertEqual(self.etat(), ("4403.60", "1021.80"))
        self.assertEqual(self.motifs(), {dan.pk: "sans_compte"})


class OrdreTests(VirementsBase):
    def test_b6_refused_until_closed(self):
        agent = self.nommer("Ann")
        self.valide(agent)
        with self.assertRaisesMessage(ValidationError, "n'est pas clôturé"):
            virements.creer(self.periode, (1, Decimal("1021.80")), self.agent_rem)
        self.assertIsNone(self.get().data["etat_du_mois"])
        self.cloture = self.soumettre()
        corps = self.get().data  # submitted: what the order would hold
        self.assertEqual(corps["etat_du_mois"]["a_payer"]["agents"], 1)
        self.assertIn("n'est pas clôturé", corps["empechement"])
        with self.assertRaisesMessage(ValidationError, "n'est pas clôturé"):
            self.ordre()
        self.approuver(self.cloture)
        self.assertEqual(self.get().data["empechement"], "")
        self.ordre()
        with self.assertRaisesMessage(ValidationError, virements.PERSONNE):
            self.ordre()

    def test_b6_refused_without_saved_figures(self):
        self.nommer("Ann")
        cloture = self.clore()
        QuerySet(CloturePaie).filter(pk=cloture.pk).update(calcul=None)
        with self.assertRaisesMessage(ValidationError, "n'ont pas été enregistrés"):
            virements.creer(self.periode, (1, Decimal("1021.80")), self.agent_rem)
        self.assertIsNone(self.get().data["etat_du_mois"])

    def test_refused_when_it_changed_since_it_was_read(self):
        self.valide(self.nommer("Ann"))
        ben = self.nommer("Ben")
        self.clore()
        lu = self.get().data["etat_du_mois"]["a_payer"]
        self.valide(ben, "222-22")
        client = self.api(self.agent_rem)
        reponse = client.post(URL, {"mois": "2026-11", **lu}, format="json")
        self.assertEqual((reponse.status_code, reponse.data["non_field_errors"]),
                         (400, [virements.A_CHANGE]))  # fmt: skip
        lu = self.get().data["etat_du_mois"]["a_payer"]
        reponse = client.post(URL, {"mois": "2026-11", **lu}, format="json")
        self.assertEqual((reponse.status_code, reponse.data["numero"]), (201, 1))
        self.assertEqual(OrdreVirement.objects.get().cree_par, self.agent_rem)

    def test_b7_the_file_stays_as_sent(self):
        ann = self.nommer("Ann")
        self.valide(ann)
        self.clore()
        ordre = self.ordre()
        avant = self.rangs(ordre, self.bcf)
        ann.nom = "Zoé"
        ann.save()
        self.classer(ann, self.eb, timezone.localdate())
        self.valide(ann, "888-88", self.bik, timezone.localdate())
        self.bcf.code = "BCX"
        self.bcf.save()
        self.assertEqual(self.rangs(ordre, self.bcf), avant)
        self.assertIn("virement-BCF-", self.entetes["Content-Disposition"])
        for faire in (ordre.save, ordre.delete, self.ligne(ann).save, self.ligne(ann).delete):
            with self.assertRaises(PermissionError):
                faire()

    def test_b8_the_database_pays_an_agent_once(self):
        ann = self.nommer("Ann")
        self.valide(ann)
        self.clore()
        self.ordre()
        ligne = self.ligne(ann)
        ligne.pk = None
        with self.assertRaises(IntegrityError), transaction.atomic():
            LigneVirement.objects.bulk_create([ligne])

    def test_b9_closed_bank_and_zero_pay(self):
        ann, ben, cam = self.nommer("Ann"), self.nommer("Ben"), self.nommer("Cam")
        for numero, (agent, banque) in enumerate(((ann, self.bcf), (ben, self.bik),
                                                  (cam, self.bcf))):  # fmt: skip
            self.valide(agent, f"1111{numero}", banque)
        self.bik.date_fermeture = timezone.localdate()
        self.bik.save()
        self.clore()
        QuerySet(BulletinPaie).filter(agent=cam).update(
            net=0, total_brut=0, avantages=0, total_retenues=0
        )
        etat = self.get().data["etat_du_mois"]
        self.assertEqual((etat["nuls"], etat["a_payer"]["agents"]), (1, 1))
        (ecarte,) = etat["ecartes"]
        self.assertEqual((ecarte["agent"], ecarte["motif"], ecarte["detail"]),
                         (ben.pk, "banque_fermee", "Banque de Kinshasa"))  # fmt: skip
        self.assertEqual([r[0] for r in self.rangs(self.ordre(), self.bcf)], ["Ann"])

    def test_the_other_reasons(self):
        ann, ben = self.nommer("Ann"), self.nommer("Ben")
        demain = timezone.localdate() + timedelta(days=1)
        self.valide(ann, jour=demain)
        rejete = self.rejete(ben, "222-22")
        self.clore()
        ecartes = {e["agent"]: e for e in self.get().data["etat_du_mois"]["ecartes"]}
        self.assertEqual((ecartes[ann.pk]["motif"], ecartes[ann.pk]["detail"]),
                         ("a_venir", f"à partir du {demain:%d/%m/%Y}"))  # fmt: skip
        self.assertEqual(ecartes[ben.pk]["motif"], "rejete")
        comptes.retirer(CompteBancaire.objects.get(pk=rejete.pk), self.agent_rem)
        self.assertEqual(self.motifs()[ben.pk], "sans_compte")

    def test_b10_the_file_for_the_bank(self):
        agent = self.nommer("=1+1")
        self.valide(agent, "000123")
        self.clore()
        feuille = self.fichier(self.ordre(), self.bcf)
        self.assertEqual(
            [c.value for c in feuille[1]], ["Nom", "Numéro de compte", "Montant (USD)"]
        )
        nom, numero, montant = feuille[2]
        self.assertEqual((nom.value, nom.data_type), ("=1+1", "s"))
        self.assertEqual((numero.value, numero.data_type, numero.number_format),
                         ("000123", "s", "@"))  # fmt: skip
        self.assertEqual((montant.data_type, f"{montant.value:.2f}"), ("n", "1021.80"))
        self.assertEqual((feuille.max_row, feuille.max_column), (2, 3))
        self.assertEqual(self.entetes["Cache-Control"], "private, no-store")


class RetourTests(VirementsBase):
    def setUp(self):
        self.ann = self.nommer("Ann")
        self.valide(self.ann)
        self.clore()
        self.premier = self.ordre()

    def retour(self, motif=REFUS):
        return virements.signaler_retour(self.ligne(self.ann), motif, self.chef_rem)

    def test_the_reason_is_required(self):
        for motif, message in (("court", virements.TROP_COURT), ("x" * 501, virements.TROP_LONG)):
            with self.assertRaisesMessage(ValidationError, message):
                self.retour(motif)
        self.retour()
        with self.assertRaisesMessage(ValidationError, virements.DEJA_RETOURNE):
            self.retour()

    def test_the_same_number_validated_again(self):
        self.retour()
        self.assertEqual(self.motifs(), {self.ann.pk: "retour"})
        self.valide(self.ann, jour=timezone.localdate())
        self.assertEqual(self.ordre().numero, 2)

    def test_undone_until_paid_again(self):
        ligne = self.retour()
        self.assertTrue(self.lignes(self.premier)[0]["retour"]["annulable"])
        ligne = virements.annuler_retour(ligne, self.chef_rem)
        self.assertEqual((ligne.retour_le, ligne.retour_motif), (None, ""))
        with self.assertRaisesMessage(ValidationError, virements.PAS_RETOURNE):
            virements.annuler_retour(ligne, self.chef_rem)
        self.assertEqual(self.motifs(), {})
        self.retour()
        self.valide(self.ann, "222-22", jour=timezone.localdate())
        self.ordre()
        self.assertFalse(self.lignes(self.premier)[0]["retour"]["annulable"])
        with self.assertRaisesMessage(ValidationError, virements.PAYE_DEPUIS):
            virements.annuler_retour(self.ligne(self.ann, self.premier), self.chef_rem)

    def test_the_next_month_waits_too(self):
        self.periode = self.demarrer(DEC)
        self.clore()
        self.assertEqual(self.motifs(), {})
        self.retour()
        self.assertEqual(self.motifs(), {self.ann.pk: "retour"})

    def lignes(self, ordre) -> list:
        return self.get(f"{URL}{ordre.pk}/").data["lignes"]

    def test_p1_p2_p3_access(self):
        ligne = self.ligne(self.ann)
        fichier = f"{URL}{self.premier.pk}/fichiers/{self.bcf.pk}/"
        retour = f"{URL}retours/{ligne.pk}/"
        corps = {"mois": "2026-11", "agents": 0, "montant": "0.00"}
        chef = "Chef de service — Rémunération"
        for groupe in GROUPS:
            with self.subTest(groupe):
                client = self.api(self.compte(groupe))
                lit = groupe in ("Rémunération", chef, "Direction RH")
                for url in (f"{URL}?mois=2026-11", f"{URL}{self.premier.pk}/", fichier):
                    self.assertEqual(client.get(url).status_code, 200 if lit else 403)
                # Allowed, then refused since there is nobody to pay.
                cree = groupe in ("Rémunération", chef)
                self.assertEqual(client.post(URL, corps, format="json").status_code,
                                 400 if cree else 403)  # fmt: skip
                marque = groupe == chef
                self.assertEqual(client.post(retour, {"motif": REFUS}).status_code,
                                 204 if marque else 403)  # fmt: skip
                self.assertEqual(client.delete(retour).status_code, 204 if marque else 403)
        for url in (f"{URL}?mois=2026-11", f"{URL}{self.premier.pk}/", fichier):
            self.assertEqual(self.api().get(url).status_code, 401)

    def test_p5_audited(self):
        self.retour()
        ordre = EntreeAudit.objects.get(table__model="ordrevirement")
        self.assertEqual((ordre.action, ordre.module, ordre.auteur),
                         ("creation", "paie", self.agent_rem))  # fmt: skip
        ligne = EntreeAudit.objects.get(table__model="lignevirement")
        self.assertEqual((ligne.action, ligne.module, ligne.auteur),
                         ("modification", "paie", self.chef_rem))  # fmt: skip
        self.assertIn(REFUS, str(ligne.changements))


class VolumeTests(VirementsBase):
    def peupler(self, prefixe, nombre, debut):
        for n in range(nombre):
            self.valide(self.engager(debut=debut), f"{prefixe}-00{n:02d}")
            self.saisir(self.engager(debut=debut), f"{prefixe}-11{n:02d}")

    def mesurer(self, mois, agents) -> int:
        with CaptureQueriesContext(connection) as ctx:
            reponse = self.get(f"{URL}?mois={mois}")
        self.assertEqual(reponse.data["etat_du_mois"]["a_payer"]["agents"], agents)
        return len(ctx)

    def test_b11_the_number_of_queries_is_fixed(self):
        self.peupler("NOV", 2, date(2026, 6, 1))
        self.clore()
        self.periode = self.demarrer(DEC)
        self.peupler("DEC", 8, DEC)
        self.clore()
        self.mesurer("2026-11", 2)  # reads the rights of the profile, once
        self.assertEqual(self.mesurer("2026-12", 10), self.mesurer("2026-11", 2))


class ConcurrentOrderTests(TransactionTestCase):
    """B8: of two orders at the same time, one is refused."""

    def test_one_of_two_is_refused(self):
        auteur = get_user_model().objects.create_user("remuneration", password="x")
        agent = Agent.objects.create(
            matricule="T/0001", nom="Ann", sexe="F", date_naissance=date(1985, 1, 1),
            lieu_naissance="K",
        )  # fmt: skip
        banque = Banque.objects.create(code="BCF", nom="Banque du Fleuve", date_ouverture=D2015)
        CompteBancaire.objects.create(
            agent=agent, banque=banque, numero="12345", date_effet=date(2026, 1, 1)
        )
        categorie = Categorie.objects.create(
            code="CA", nom="Catégorie", rang=1, date_ouverture=D2015
        )
        grade = Grade.objects.create(
            categorie=categorie, code="GA", nom="Grade A", rang=1, date_ouverture=D2015
        )
        periode = periodes.demarrer(periodes.ouvrir(NOV, auteur), auteur)
        operation = Operation.objects.create(
            type_operation=TypeOperation.CLOTURE_PAIE, statut=StatutOperation.VALIDEE
        )
        cloture = CloturePaie.objects.create(periode=periode, operation=operation, calcul={})
        BulletinPaie._base_manager.bulk_create([BulletinPaie(
            cloture=cloture, agent=agent, matricule="T/0001", nom="Ann", annees=1, grade=grade,
            grade_code="GA", grade_nom="Grade A", echelon=1, epouse=False, enfants=0, jours_dus=26,
            base_cotisations=0, total_brut=100, avantages=0, total_retenues=0, net=100, detail={},
        )])  # fmt: skip
        depart = Barrier(2, timeout=10)
        resultats = []

        def creer():
            try:
                depart.wait()
                virements.creer(periode, (1, Decimal(100)), auteur)
                resultats.append("créé")
            except ValidationError as error:
                resultats.append(error.messages[0])
            finally:
                connection.close()

        fils = [Thread(target=creer) for _ in range(2)]
        for fil in fils:
            fil.start()
        for fil in fils:
            fil.join(timeout=20)
        self.assertCountEqual(resultats, ["créé", virements.PERSONNE])
        self.assertEqual(LigneVirement.objects.count(), 1)


@override_settings(DEBUG=True)
class DemoTests(TestCase):
    """Plan 4.1."""

    def lancer(self, commande="create_demo_virements", **options) -> str:
        out = StringIO()
        call_command(commande, stdout=out, **options)
        return out.getvalue()

    def test_loaded_once(self):
        with override_settings(DEBUG=False), self.assertRaises(CommandError):
            self.lancer()
        self.lancer("create_demo_users", password="demo-test")
        self.lancer("create_demo_agents")
        with self.assertRaisesMessage(CommandError, "Lancez d'abord"):
            self.lancer()
        self.lancer("create_demo_periodes")
        self.assertIn("5 comptes saisis, 1 ordre", self.lancer())
        traces = EntreeAudit.objects.count()
        self.assertIn("0 comptes saisis, 0 ordre", self.lancer())
        self.assertEqual(EntreeAudit.objects.count(), traces)
        ancien, dernier = (
            p for p in PeriodePaie.objects.order_by("mois") if p.etat == EtatPeriode.CLOTUREE
        )
        motifs = {
            p.bulletin.matricule[6:10]: str(p.motif)
            for p in virements.lire(dernier.cloture).ecartes
        }
        self.assertEqual(
            motifs,
            {"0009": "retour", "0021": "sans_compte", "0022": "en_validation", "0023": "rejete"},
        )
        v = virements.lire(ancien.cloture)
        self.assertEqual((v.a_payer, v.vires), ([], OrdreVirement.objects.get().agents - 1))
        self.assertEqual(v.total, v.vire + virements.somme(v.ecartes))
