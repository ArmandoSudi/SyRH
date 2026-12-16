"""The advances and the internal loans (specs/2026-12-16-advances-and-loans). The expected amounts
of CasTests are the hand-worked ones of validation.md, written as they are there and never computed
here."""

from datetime import date, timedelta
from decimal import Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from apps.audit.models import EntreeAudit
from apps.validations import services
from apps.validations.models import Operation
from apps.validations.models import StatutOperation as S

from . import prets
from .models import CHANGEMENT_FIGE, MONTANT_POSITIF, PRET_FIGE, ChangementPret, Pret
from .test_periodes import MOTIF, message
from .test_prestation import DEC, NOV
from .test_rappels import RappelsBase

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
