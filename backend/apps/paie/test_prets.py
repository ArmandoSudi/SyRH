"""The advances and the internal loans (specs/2026-12-16-advances-and-loans). The expected amounts
of CasTests are the hand-worked ones of validation.md, written as they are there and never computed
here."""

from datetime import date, timedelta
from decimal import Decimal
from io import StringIO
from unittest.mock import patch

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.accounts.roles import GROUPS
from apps.audit.models import EntreeAudit
from apps.validations import services
from apps.validations.models import Operation
from apps.validations.models import StatutOperation as S

from . import controle, impression, periodes, prets, saisies
from .models import (
    CHANGEMENT_FIGE,
    MONTANT_POSITIF,
    PRET_FIGE,
    ChangementPret,
    GenreChangement,
    LigneBulletin,
    Pret,
    RubriquePaie,
)
from .test_periodes import MOTIF, message
from .test_prestation import DEC, NOV
from .test_rappels import OCT, RappelsBase
from .testing import rangees

JAN, FEV, MARS = date(2027, 1, 1), date(2027, 2, 1), date(2027, 3, 1)
RAISON = "Frais de logement, accord de la Direction."


class PretsBase(RappelsBase):
    """December is the month in progress; November is closed first when a test needs it."""

    def saisir(self, agent, montant="1200", nombre=12, mois=DEC, nature="pret", **extra):
        donnees = {"nature": nature, "montant": montant, "nombre_mois": nombre,
                   "premier_mois": mois, "motif": RAISON}  # fmt: skip
        return prets.saisir(agent, donnees | extra, self.agent_rem)

    def preter(self, agent, *args, **extra) -> Pret:
        pret = self.saisir(agent, *args, **extra)
        services.valider(pret.operation, self.chef_rem)
        return Pret.objects.get(pk=pret.pk)

    def demander(self, pret, genre, **donnees) -> ChangementPret:
        return prets.changer(pret, {"genre": genre, "motif": RAISON, **donnees}, self.agent_rem)

    def changer(self, pret, genre, **donnees) -> ChangementPret:
        changement = self.demander(pret, genre, **donnees)
        services.valider(changement.operation, self.chef_rem)
        return changement

    def rembourser(self, pret, montant):
        return self.changer(pret, "remboursement", montant=montant, recu_le=timezone.localdate())

    @staticmethod
    def reste(pret) -> str:
        return str(prets.comptes([pret])[pret.pk].reste)

    def refus(self, faire) -> dict:
        with self.assertRaises(ValidationError) as contexte:
            faire()
        erreur = contexte.exception
        return erreur.message_dict if hasattr(erreur, "error_dict") else {"": erreur.messages}


class SaisieTests(PretsBase):
    """B3, B6, B7, B8."""

    def test_b3_counts_once_validated_by_someone_else(self):
        agent = self.engager()
        pret = self.saisir(agent)
        self.assertEqual(pret.operation.statut, S.SOUMISE)
        self.assertFalse(pret.operation.approbation_requise)
        with self.assertRaises(PermissionDenied):
            services.valider(pret.operation, self.agent_rem)
        services.valider(pret.operation, self.chef_rem)
        self.assertEqual(Operation.objects.get(pk=pret.operation_id).statut, S.VALIDEE)
        trace = EntreeAudit.objects.filter(module="paie", objet_libelle__startswith="Prêt de 1200")
        self.assertTrue(trace.exists())

    def test_d4_the_instalment(self):
        for montant, nombre, attendu in (
            ("1200", 12, "100.00"), ("1000", 3, "333.34"), ("500", 1, "500.00"),
            ("0.05", 2, "0.03"),
        ):  # fmt: skip
            pret = Pret(montant=Decimal(montant), nombre_mois=nombre)
            self.assertEqual(str(pret.mensualite), attendu)

    def test_b6_refused_with_its_reason(self):
        agent = self.engager()
        self.fermer(NOV)
        for valeurs, champ, texte in (
            ({"montant": "0"}, "montant", MONTANT_POSITIF),
            ({"montant": "-5"}, "montant", MONTANT_POSITIF),
            ({"montant": "10.005"}, "montant", prets.CENTIMES),
            ({"montant": "abc"}, "montant", prets.CENTIMES),
            ({"montant": ""}, "montant", prets.REQUIS),
            ({"montant": "99999999999"}, "montant", prets.TROP_GRAND),
            ({"montant": "0.05", "nombre": 12}, "montant", prets.TROP_PETIT),
            ({"nombre": 0}, "nombre_mois", "de 1 à 120"),
            ({"nombre": 121}, "nombre_mois", "de 1 à 120"),
            ({"nombre": None}, "nombre_mois", "de 1 à 120"),
            ({"mois": None}, "premier_mois", "Choisissez un mois"),
            ({"mois": date(2026, 12, 5)}, "premier_mois", "Choisissez un mois"),
            ({"mois": NOV}, "premier_mois", "La paie de novembre 2026 est déjà"),
            ({"nature": "don"}, "nature", prets.REQUIS),
            ({"motif": "  court  "}, "motif", prets.MOTIF_COURT),
            ({"motif": "x" * 256}, "motif", prets.MOTIF_LONG),
        ):
            with self.subTest(valeurs):
                erreurs = self.refus(lambda v=valeurs: self.saisir(agent, **v))
                self.assertEqual(list(erreurs), [champ])
                self.assertIn(texte, erreurs[champ][0])
        self.assertFalse(Operation.objects.filter(agent=agent, type_operation="pret").exists())

    def test_b6_an_agent_gone(self):
        agent = self.engager()
        self.sortir(agent, timezone.localdate() - timedelta(days=2))
        self.assertEqual(self.refus(lambda: self.saisir(agent, mois=JAN)), {
            "agent": [prets.PAS_PAYE]
        })  # fmt: skip

    def test_b3_rejected_then_corrected_or_withdrawn(self):
        agent = self.engager()
        pret = self.saisir(agent)
        with self.assertRaisesMessage(ValidationError, prets.PAS_REJETE):
            prets.retirer(pret, self.agent_rem)
        services.rejeter(pret.operation, self.chef_rem, MOTIF)
        donnees = {"nature": "avance", "montant": "600", "nombre_mois": 6, "premier_mois": DEC,
                   "motif": RAISON}  # fmt: skip
        corrige = prets.corriger(pret, donnees, self.chef_rem)
        self.assertEqual((str(corrige.mensualite), corrige.nature), ("100.00", "avance"))
        with self.assertRaises(PermissionDenied):  # who corrects cannot validate
            services.valider(corrige.operation, self.chef_rem)
        services.rejeter(corrige.operation, self.directeur, MOTIF)
        prets.retirer(corrige, self.agent_rem)
        with self.assertRaisesMessage(ValidationError, "retirée"):
            services.soumettre(corrige.operation, self.chef_rem)
        with self.assertRaisesMessage(ValidationError, prets.PAS_REJETE):
            prets.corriger(corrige, donnees, self.agent_rem)

    def test_b8_frozen(self):
        pret = self.saisir(self.engager())
        pret.montant = Decimal(5)
        with self.assertRaisesMessage(ValidationError, "en cours de validation"):
            pret.save()
        services.valider(pret.operation, self.chef_rem)
        with self.assertRaisesMessage(ValidationError, PRET_FIGE):
            pret.save()
        changement = self.changer(pret, "arret")
        changement.motif = "Un autre motif."
        with self.assertRaisesMessage(ValidationError, CHANGEMENT_FIGE):
            changement.save()
        for row in (pret, changement):
            with self.assertRaises(PermissionError):
                row.delete()

    def test_b7_a_change_is_refused_at_its_entry(self):
        agent = self.engager()
        self.fermer(NOV)
        attente = self.saisir(agent)
        with self.assertRaisesMessage(ValidationError, prets.PAS_VALIDE):
            self.demander(attente, "arret")
        pret = self.preter(agent)
        demain = timezone.localdate() + timedelta(days=1)
        for donnees, champ, texte in (
            ({"genre": "don"}, "genre", prets.REQUIS),
            ({"genre": "arret", "motif": ""}, "motif", prets.MOTIF_COURT),
            ({"genre": "suspension", "premier_mois": DEC, "nombre_mois": 25}, "nombre_mois",
             "de 1 à 24"),
            ({"genre": "suspension", "premier_mois": NOV, "nombre_mois": 2}, "premier_mois",
             "déjà soumise ou clôturée"),
            ({"genre": "remboursement", "montant": "1200.01", "recu_le": DEC}, "montant",
             "Il ne reste que 1200,00 USD"),
            ({"genre": "remboursement", "montant": "10"}, "recu_le", prets.REQUIS),
            ({"genre": "remboursement", "montant": "10", "recu_le": demain}, "recu_le",
             prets.DATE_FUTURE),
        ):  # fmt: skip
            with self.subTest(donnees):
                genre = donnees.pop("genre")
                erreurs = self.refus(lambda g=genre, d=donnees: self.demander(pret, g, **d))
                self.assertEqual(list(erreurs), [champ])
                self.assertIn(texte, erreurs[champ][0])

    def test_b7_one_at_a_time_then_nothing_left(self):
        pret = self.preter(self.engager())
        demande = self.demander(pret, "remboursement", montant="1200", recu_le=DEC)
        with self.assertRaisesMessage(ValidationError, prets.SAISIE_OUVERTE[True]):
            self.demander(pret, "arret")
        services.rejeter(demande.operation, self.chef_rem, MOTIF)
        with self.assertRaisesMessage(ValidationError, prets.SAISIE_OUVERTE[False]):
            self.demander(pret, "arret")
        self.assertEqual(self.reste(pret), "1200.00")
        donnees = {"genre": "remboursement", "montant": "1200", "recu_le": DEC, "motif": RAISON}
        corrige = prets.corriger(demande, donnees, self.agent_rem)
        services.valider(corrige.operation, self.chef_rem)
        self.assertEqual(self.reste(pret), "0.00")
        self.assertEqual(message(lambda: self.demander(pret, "arret")), prets.DEJA_SOLDE)

    def test_d15_the_month_it_should_end(self):
        pret = self.preter(self.engager(), "300", 3)

        def fin():
            return prets.comptes([pret])[pret.pk].fin_prevue(DEC)

        self.assertEqual(fin(), FEV)
        self.changer(pret, "suspension", premier_mois=JAN, nombre_mois=1)
        self.assertEqual(fin(), MARS)
        self.rembourser(pret, "150")
        self.assertEqual(fin(), FEV)
        self.changer(pret, "arret")
        self.assertIsNone(fin())


class CasTests(PretsBase):
    """B1: L1 to L12."""

    def suivre(self, agent, pret, *mois):
        """Each month: what is withheld, what is left, the net pay. The months are then closed."""
        obtenus = []
        for m in mois:
            self.ouvrir(m)
            p = self.paie(agent)
            self.assertEqual(p.problemes, [])
            (retenue,) = [r for r in p.prets if r.pret == pret] or [None]
            self.clore()
            obtenus.append(
                (str(retenue.montant) if retenue else None, self.reste(pret), str(p.net))
            )
        return obtenus

    def test_l1_l9_a_late_promotion_ignores_the_loan(self):
        agent = self.engager()
        pret = self.preter(agent, mois=NOV)
        self.assertEqual(self.suivre(agent, pret, NOV), [("100.00", "1100.00", "921.80")])
        self.ouvrir()
        self.promouvoir(agent)
        p = self.verifier(agent, ["158.20"], "1238.20")
        self.assertNotIn("PRET", self.montants(p.rappels[0]))
        self.clore()
        self.assertEqual(self.reste(pret), "1000.00")
        self.ouvrir(JAN)  # settled once, and the loan goes on
        self.verifier(agent, [], "1080.00")

    def test_l2_the_last_instalment_is_what_is_left(self):
        agent = self.engager()
        pret = self.preter(agent, "1000", 3)
        self.assertEqual(
            self.suivre(agent, pret, DEC, JAN, FEV, MARS),
            [("333.34", "666.66", "688.46"), ("333.34", "333.32", "688.46"),
             ("333.32", "0.00", "688.48"), (None, "0.00", "1021.80")],
        )  # fmt: skip

    def test_l3_cut_to_the_net_pay(self):
        agent = self.engager()
        pret = self.preter(agent, "2500", 2)
        self.assertEqual(
            self.suivre(agent, pret, DEC, JAN, FEV),
            [("1021.80", "1478.20", "0.00"), ("1021.80", "456.40", "0.00"),
             ("456.40", "0.00", "565.40")],
        )  # fmt: skip

    def test_l4_a_month_suspended(self):
        agent = self.engager()
        pret = self.preter(agent, "300", 3)
        self.changer(pret, "suspension", premier_mois=JAN, nombre_mois=1)
        self.assertEqual(
            self.suivre(agent, pret, DEC, JAN, FEV, MARS),
            [("100.00", "200.00", "921.80"), ("0.00", "200.00", "1021.80"),
             ("100.00", "100.00", "921.80"), ("100.00", "0.00", "921.80")],
        )  # fmt: skip

    def test_l5_repaid_early(self):
        agent = self.engager()
        pret = self.preter(agent)
        self.suivre(agent, pret, DEC)
        self.rembourser(pret, "950")
        self.assertEqual(self.reste(pret), "150.00")
        self.assertEqual(
            self.suivre(agent, pret, JAN, FEV, MARS),
            [("100.00", "50.00", "921.80"), ("50.00", "0.00", "971.80"), (None, "0.00", "1021.80")],
        )

    def test_l6_repaid_in_full(self):
        agent = self.engager()
        pret = self.preter(agent)
        self.suivre(agent, pret, DEC)
        self.rembourser(pret, "1100")
        self.assertEqual(self.suivre(agent, pret, JAN), [(None, "0.00", "1021.80")])

    def test_l7_stopped(self):
        agent = self.engager()
        pret = self.preter(agent)
        self.suivre(agent, pret, DEC)
        self.changer(pret, "arret")
        self.assertEqual(self.suivre(agent, pret, JAN), [(None, "0.00", "1021.80")])
        self.assertEqual(str(prets.comptes([pret])[pret.pk].solde), "1100.00")

    def test_l8_the_advance_first(self):
        agent = self.engager()
        self.preter(agent, "1000", 1)
        self.preter(agent, "500", 1, nature="avance")
        self.ouvrir()
        p = self.paie(agent)
        self.assertEqual(
            [(r.rubrique.code, str(r.montant), str(r.reste)) for r in p.prets],
            [("REM-AVA", "500.00", "0.00"), ("PRET", "521.80", "478.20")],
        )
        self.assertEqual(str(p.net), "0.00")

    def test_l10_absent_all_month(self):
        agent = self.engager()
        pret = self.preter(agent)
        self.absent(agent, DEC, date(2026, 12, 31))
        self.assertEqual(self.suivre(agent, pret, DEC), [("100.00", "1100.00", "160.00")])

    def test_l11_after_the_trop_percu(self):
        agent = self.engager()
        self.fermer(OCT, NOV)
        for debut, fin in ((OCT, date(2026, 10, 31)), (NOV, date(2026, 11, 30))):
            self.absent(agent, debut, fin)
        pret = self.preter(agent)
        self.ouvrir()
        self.transmettre(DEC)  # the two late absences count
        p = self.paie(agent)
        self.assertEqual((str(p.trop_percu.reste), str(p.net)), ("501.80", "0.00"))
        self.assertEqual((str(p.retenue_prets), p.prets[0].reduite), ("0.00", True))
        with patch.object(self, "transmettre"):
            self.clore()
        self.assertEqual(self.reste(pret), "1200.00")
        self.ouvrir(JAN)
        p = self.paie(agent)
        self.assertEqual(str(p.trop_percu.repris), "501.80")
        self.assertEqual((str(p.retenue_prets), str(p.net)), ("100.00", "420.00"))

    def test_l12_validated_after_its_first_month(self):
        agent = self.engager()
        pret = self.saisir(agent, mois=NOV)
        self.fermer(NOV)
        services.valider(pret.operation, self.chef_rem)
        self.assertEqual(self.suivre(agent, pret, DEC), [("100.00", "1100.00", "921.80")])


class RetenueTests(PretsBase):
    """B2 to B5, B9, B10."""

    def test_b2_what_is_withheld_adds_up_to_the_loan(self):
        agent = self.engager()
        pret = self.preter(agent, "2000", 3)  # 666.67
        self.changer(pret, "suspension", premier_mois=JAN, nombre_mois=1)
        for m in (DEC, JAN, FEV, MARS, date(2027, 4, 1), date(2027, 5, 1)):
            self.ouvrir(m)
            if m == FEV:
                self.absent(agent, FEV, date(2027, 2, 28))
            self.clore()
        lignes = LigneBulletin.objects.filter(pret=pret)
        self.assertEqual(
            [str(li.montant) for li in lignes], ["666.67", "260.00", "666.67", "406.66"]
        )
        self.assertEqual(sum(li.montant for li in lignes), pret.montant)
        self.assertEqual(self.reste(pret), "0.00")

    def test_b3_nothing_before_the_validation(self):
        agent = self.engager()
        self.ouvrir()
        pret = self.saisir(agent)
        self.assertEqual(self.paie(agent).prets, [])
        services.rejeter(pret.operation, self.chef_rem, MOTIF)
        self.assertEqual(self.paie(agent).prets, [])
        prets.retirer(pret, self.agent_rem)
        self.assertEqual(self.paie(agent).prets, [])
        self.preter(agent, mois=JAN)  # later
        self.assertEqual(self.paie(agent).prets, [])

    def test_b4_a_rejected_closing_gives_the_instalment_back(self):
        agent = self.engager()
        pret = self.preter(agent)
        self.ouvrir()
        cloture = self.soumettre()
        self.assertEqual(self.reste(pret), "1100.00")
        self.assertEqual(
            self.refus(lambda: self.demander(pret, "remboursement", montant="1150", recu_le=DEC)),
            {"montant": ["Il ne reste que 1100,00 USD à rembourser."]},
        )
        self.rejeter(cloture)
        self.assertEqual(self.reste(pret), "1200.00")
        self.approuver(periodes.soumettre(self.periode, self.agent_rem))
        self.assertEqual(self.reste(pret), "1100.00")

    def test_b7_a_change_is_checked_again_at_its_validation(self):
        agent = self.engager()
        pret = self.preter(agent, "1200", 12)
        remboursement = self.demander(pret, "remboursement", montant="1150", recu_le=DEC)
        autre = self.preter(agent, "1200", 12)
        suspension = self.demander(autre, "suspension", premier_mois=DEC, nombre_mois=1)
        self.ouvrir()
        self.clore()
        self.assertEqual(
            message(lambda: services.valider(remboursement.operation, self.chef_rem)),
            "Il ne reste que 1100,00 USD à rembourser.",
        )
        self.assertEqual(
            message(lambda: services.valider(suspension.operation, self.chef_rem)),
            prets.SUSPENSION_PASSEE,
        )

    def test_b5_the_other_deductions_still_stop_the_closing(self):
        agent = self.engager()
        self.preter(agent, "90000", 1)
        self.ouvrir()
        self.saisir_avance(agent, "5000")
        p = self.paie(agent)
        self.assertIn("dépassent la paie", p.problemes[0])
        self.assertEqual(p.prets, [])
        self.assertIsNone(p.retenue_prets)

    def saisir_avance(self, agent, montant):
        avance = RubriquePaie.objects.get(code="AVA")
        donnees = {"montant": montant, "motif": RAISON}
        saisies.enregistrer(self.periode, avance, [agent], donnees, self.agent_rem)

    def test_an_item_closed_is_told(self):
        agent = self.engager()
        self.preter(agent)
        item = RubriquePaie.objects.get(role="pret")
        item.date_fermeture = NOV
        item.save()
        self.ouvrir()
        self.assertIn("Remboursement de prêt", self.paie(agent).problemes[0])

    def test_d11_an_agent_not_paid_waits(self):
        agent = self.engager()
        pret = self.preter(agent, "300", 3)
        self.suspendre(agent, DEC, date(2026, 12, 31), detache=False)
        self.ouvrir()
        self.assertIsNone(self.paie(agent))
        self.assertEqual(self.reste(pret), "300.00")

    def test_b9_the_payslip_says_what_is_left(self):
        agent = self.engager()
        pret = self.preter(agent)
        self.ouvrir()
        self.clore()

        def lignes():
            return rangees(impression.imprimer(self.periode, agent.pk).contenu)

        avant = lignes()
        self.assertTrue(
            any("Remboursement de prêt / Loan repayment" in li and "reste / left 1 100,00" in li
                and li.endswith("100,00") for li in avant),
            avant,
        )  # fmt: skip
        self.assertTrue(any("Net à payer" in li and "921,80" in li for li in avant))
        self.rembourser(pret, "1100")
        self.assertEqual(lignes(), avant)

    def causes(self, agent) -> list[str]:
        rapport = controle.lire(self.periode).rapport
        ligne = next((li for li in rapport["agents"] if li["agent"] == agent.pk), None)
        if ligne is None:
            return []
        self.assertEqual({c["code"] for c in ligne["causes"]}, {"pret"})
        self.assertFalse(any(c["anomalie"] for c in ligne["causes"]))
        return [c["detail"] for c in ligne["causes"]]

    def test_b10_every_reason_has_its_cause(self):
        ann, ben = self.engager(), self.engager()
        self.fermer(NOV)
        petit, gros = self.preter(ann, "300", 3), self.preter(ben, "1100", 1)
        self.ouvrir()
        self.assertEqual(
            self.causes(ann), ["Prêt de 300,00 USD : nouvelle retenue, reste 200,00 USD"]
        )
        self.assertEqual(
            self.causes(ben),
            ["Prêt de 1 100,00 USD : 1 021,80 USD retenus au lieu de 1 100,00, limite du net à "
             "payer, reste 78,20 USD"],
        )  # fmt: skip
        self.clore()
        self.changer(petit, "suspension", premier_mois=JAN, nombre_mois=1)
        self.ouvrir(JAN)
        self.assertEqual(
            self.causes(ann), ["Prêt de 300,00 USD : retenue suspendue, reste 200,00 USD"]
        )
        self.assertEqual(self.causes(ben), ["Prêt de 1 100,00 USD : dernière retenue"])
        self.clore()
        self.ouvrir(FEV)
        self.assertEqual(
            self.causes(ann), ["Prêt de 300,00 USD : 0,00 → 100,00 USD, reste 100,00 USD"]
        )
        self.assertEqual(
            self.causes(ben), ["Prêt de 1 100,00 USD : remboursé avec la paie de janvier 2027"]
        )
        self.clore()
        self.changer(petit, "arret")
        self.ouvrir(MARS)
        self.assertEqual(self.causes(ann), ["Prêt de 300,00 USD : remboursé ou arrêté"])
        self.assertEqual(self.causes(ben), [])
        self.assertEqual(self.reste(gros), "0.00")


class ApiTests(PretsBase):
    """B11, P1 to P3 and the answers of the API."""

    URL = "/api/paie/prets/"
    SAISIE = {"nature": "pret", "montant": "1200", "nombre_mois": 12, "premier_mois": "2026-12",
              "motif": RAISON}  # fmt: skip

    def test_entered_validated_and_read(self):
        agent = self.engager()
        self.fermer(NOV)
        client = self.api(self.agent_rem)
        reponse = client.post(self.URL, {**self.SAISIE, "agent": agent.pk}, format="json")
        self.assertEqual((reponse.status_code, reponse.json()["statut"]), (201, "soumise"))
        pret = Pret.objects.get(pk=reponse.json()["id"])
        corps = client.get(self.URL).json()
        self.assertEqual(corps["prochain_mois"], "2026-12")
        (ligne,) = corps["prets"]
        self.assertEqual((ligne["etat"], ligne["mensualite"]), ("attente", "100.00"))
        choix = next(a for a in corps["agents"] if a["id"] == agent.pk)
        self.assertEqual(choix["dernier_net"], {"net": "1021.80", "mois": "2026-11"})
        services.valider(pret.operation, self.chef_rem)
        self.ouvrir()
        calcul = self.calcul(agent, mois="2026-12")
        self.assertEqual((calcul["retenue_prets"], calcul["net"]), ("100.00", "921.80"))
        self.assertEqual(
            calcul["prets"],
            [{"pret": pret.pk, "nature": "pret", "libelle": "Prêt", "total": "1200.00",
              "du": "100.00", "avant": "1200.00", "montant": "100.00", "reste": "1100.00",
              "suspendu": False, "reduite": False, "solde": False}],
        )  # fmt: skip
        self.assertEqual(self.calcul(mois="2026-12")["total"]["retenue_prets"], "100.00")
        self.clore()
        enregistre = self.calcul(agent, mois="2026-12")
        self.assertEqual((enregistre["prets"], enregistre["net"]), (calcul["prets"], "921.80"))
        (ligne,) = client.get(self.URL).json()["prets"]
        self.assertEqual(
            (ligne["etat"], ligne["retenu"], ligne["reste"], ligne["fin_prevue"]),
            ("en_cours", "100.00", "1100.00", "2027-11"),
        )
        self.assertEqual(
            client.get(f"{self.URL}{pret.pk}/").json()["retenues"],
            [{"mois": "2026-12", "montant": "100.00", "reste": "1100.00", "provisoire": False}],
        )

    def test_the_changes_and_the_states(self):
        agent = self.engager()
        client = self.api(self.agent_rem)
        self.ouvrir()

        def etat(pret):
            return next(p for p in client.get(self.URL).json()["prets"] if p["id"] == pret.pk)

        pret = self.preter(agent)
        self.assertEqual(etat(self.preter(agent, mois=JAN))["etat"], "a_venir")
        chemin = f"{self.URL}{pret.pk}/changements/"
        donnees = {"genre": "suspension", "premier_mois": "2026-12", "nombre_mois": 2,
                   "motif": RAISON}  # fmt: skip
        numero = client.post(chemin, donnees, format="json").json()["id"]
        (changement,) = etat(pret)["changements"]
        self.assertEqual((changement["genre"], changement["premier_mois"], changement["statut"]),
                         ("suspension", "2026-12", "soumise"))  # fmt: skip
        services.rejeter(ChangementPret.objects.get(pk=numero).operation, self.chef_rem, MOTIF)
        self.assertEqual(etat(pret)["changements"][0]["motif_rejet"], MOTIF)
        un = f"{self.URL}changements/{numero}/"
        self.assertEqual(client.patch(un, donnees, format="json").status_code, 200)
        services.valider(ChangementPret.objects.get(pk=numero).operation, self.chef_rem)
        self.assertEqual((etat(pret)["etat"], etat(pret)["fin_prevue"]), ("suspendu", "2028-01"))
        autre = client.post(chemin, {"genre": "arret", "motif": RAISON}, format="json").json()
        services.rejeter(ChangementPret.objects.get(pk=autre["id"]).operation, self.chef_rem, MOTIF)
        retirer = f"{self.URL}changements/{autre['id']}/retirer/"
        self.assertEqual(client.post(retirer).status_code, 204)
        self.assertEqual(len(etat(pret)["changements"]), 1)
        self.changer(pret, "arret")
        self.assertEqual((etat(pret)["etat"], etat(pret)["abandonne"]), ("arrete", "1200.00"))

    def test_a_refusal_is_keyed_by_field(self):
        agent = self.engager()
        client = self.api(self.agent_rem)
        for valeurs, champ in (
            ({"montant": ""}, "montant"), ({"premier_mois": "x"}, "premier_mois"),
            ({"nombre_mois": "x"}, "nombre_mois"), ({"agent": None}, "agent"),
        ):  # fmt: skip
            donnees = {**self.SAISIE, "agent": agent.pk, **valeurs}
            reponse = client.post(self.URL, donnees, format="json")
            self.assertEqual((reponse.status_code, list(reponse.json())), (400, [champ]))

    def test_p1_p2_who_may(self):
        agent = self.engager()
        pret = self.preter(agent)
        saisie = {**self.SAISIE, "agent": agent.pk}
        arret = {"genre": "arret", "motif": RAISON}
        ecrivent = {"Rémunération", "Chef de service — Rémunération"}
        for groupe in GROUPS:
            client = self.api(self.compte(groupe))
            lit = groupe in ecrivent | {"Direction RH"}
            with self.subTest(groupe):
                self.assertEqual(client.get(self.URL).status_code, 200 if lit else 403)
                self.assertEqual(
                    client.get(f"{self.URL}{pret.pk}/").status_code, 200 if lit else 403
                )
                if groupe in ecrivent:
                    continue
                for chemin, donnees in (
                    ("", saisie), (f"{pret.pk}/changements/", arret), (f"{pret.pk}/retirer/", {}),
                ):  # fmt: skip
                    reponse = client.post(f"{self.URL}{chemin}", donnees, format="json")
                    self.assertEqual(reponse.status_code, 403)
                self.assertEqual(
                    client.patch(f"{self.URL}{pret.pk}/", saisie, format="json").status_code, 403
                )
        self.assertEqual(self.api().get(self.URL).status_code, 401)
        self.assertEqual(Pret.objects.count(), 1)

    def test_p3_validations_shows_it_to_the_pay_profiles(self):
        agent = self.engager()
        self.fermer(NOV)
        pret = self.saisir(agent)
        URL = f"/api/validations/{pret.operation_id}/"
        vu = self.api(self.chef_rem).get(URL).json()["pret"]
        self.assertEqual(
            (vu["montant"], vu["mensualite"], vu["dernier_net"]["net"], vu["changement"]),
            ("1200.00", "100.00", "1021.80", None),
        )
        self.assertIsNone(self.api(self.compte("Gestion de carrière")).get(URL).json()["pret"])
        services.valider(pret.operation, self.chef_rem)
        demande = self.demander(pret, "arret")
        vu = self.api(self.chef_rem).get(f"/api/validations/{demande.operation_id}/").json()["pret"]
        self.assertEqual((vu["reste"], vu["changement"]["genre"]), ("1200.00", "arret"))

    def test_b11_the_queries_do_not_grow(self):
        client = self.api(self.agent_rem)
        agents = [self.engager() for _ in range(20)]
        self.ouvrir()

        def requetes(chemin):
            with CaptureQueriesContext(connection) as contexte:
                self.assertEqual(client.get(chemin).status_code, 200)
            return len(contexte)

        chemins = (self.URL, "/api/paie/calcul/?mois=2026-12")
        for agent in agents[:2]:
            self.changer(self.preter(agent), "suspension", premier_mois=JAN, nombre_mois=1)
        for chemin in chemins:
            requetes(chemin)  # the first call fills the caches
        avant = [requetes(c) for c in chemins]
        for agent in agents[2:]:
            self.changer(self.preter(agent), "suspension", premier_mois=JAN, nombre_mois=1)
        self.assertEqual([requetes(c) for c in chemins], avant)


@override_settings(DEBUG=True)
class DemoTests(TestCase):
    """Plan 4.1."""

    def lancer(self, commande="create_demo_prets", **options) -> str:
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
        self.assertIn("7 créés", self.lancer())
        traces = EntreeAudit.objects.count()
        self.assertIn("0 créés", self.lancer())
        self.assertEqual(EntreeAudit.objects.count(), traces)
        self.assertEqual(
            sorted(Pret.objects.values_list("operation__statut", flat=True)),
            ["rejetee", "soumise", "validee", "validee", "validee", "validee", "validee"],
        )
        bancaire = Pret.objects.get(nature="pret_bancaire")
        self.assertEqual((bancaire.banque.code, bancaire.cause), ("BIK", "changement_banque"))
        self.assertTrue(bancaire.courrier_taille)
        self.assertEqual(ChangementPret.objects.get().genre, GenreChangement.SUSPENSION)
