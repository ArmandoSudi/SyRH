"""Exclusions and the agent's share. The criteria A are those of
specs/2026-12-28-exclusions-agent-share/validation.md."""

from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.paie import saisies
from apps.paie.models import PeriodePaie, RubriquePaie, SaisiePaie
from apps.referentiels.models import Cle, Parametre
from apps.referentiels.test_access import member
from apps.validations import services
from apps.validations.testing import D2015

from . import bons, exclusions, factures, quotes_parts, tarifs
from .exclusions import CHEVAUCHE, FIN_PLUS_TARD, PAS_VALIDEE
from .models import EXCLUSION_FIGEE, Exclusion, OrigineGrille, QuotePart
from .test_bons import JOUR
from .test_circuit_facture import AVRIL, MOTIF, SANS, Base
from .test_controle import acte

URL = "/api/social/exclusions/"
PAIE = "/api/paie/quotes-parts/"


class ExclusionBase(Base):
    def exclure(self, dependant=None, famille=False, debut=JOUR, fin=None, validee=True):
        e = exclusions.saisir(self.social, self.agent, dependant, famille, debut, fin, "Abus")
        if validee:
            services.valider(e.operation, self.chef_bureau)
            services.valider(e.operation, self.directeur)
        return Exclusion.objects.get(pk=e.pk)

    def refus(self, dependant=None, jour=JOUR):
        return exclusions.refus(bons.charger(self.agent.pk), dependant, jour)

    def erreur(self, faire):
        with self.assertRaises(ValidationError) as ctx:
            faire()
        return ctx.exception.message_dict


class ExclusionTests(ExclusionBase):
    def setUp(self):
        self.paul = self.enfant(self.agent)
        self.aline = self.enfant(self.agent, date(2014, 2, 2), prenom="Aline")

    def test_who(self):  # A1
        self.exclure(self.paul)
        self.refuse("beneficiaire", "Exclusion de la prise en charge depuis le", self.agent,
                    self.paul)  # fmt: skip
        self.emettre(self.agent)
        self.emettre(self.agent, self.aline)
        lue = bons.couverture(bons.charger(self.agent.pk), JOUR)
        self.assertEqual([bool(p.refus) for p in lue.personnes], [False, True, False])

    def test_the_family(self):  # A1
        self.exclure(famille=True)
        for qui in (None, self.paul, self.aline):
            self.refuse("beneficiaire", "Exclusion", self.agent, qui)

    def test_the_agent_alone(self):
        self.exclure()
        self.assertTrue(self.refus())
        self.assertEqual(self.refus(self.paul), "")

    def test_when(self):  # A2
        debut, fin = date(2026, 12, 1), date(2026, 12, 31)
        e = self.exclure(debut=debut, fin=fin, validee=False)
        self.assertEqual(self.refus(jour=debut), "")
        services.valider(e.operation, self.chef_bureau)
        self.assertEqual(self.refus(jour=debut), "")
        services.valider(e.operation, self.directeur)
        for jour, exclu in ((date(2026, 11, 30), False), (debut, True), (fin, True),
                            (date(2027, 1, 1), False)):  # fmt: skip
            self.assertIs(bool(self.refus(jour=jour)), exclu, jour)

    def test_the_vouchers(self):  # A3
        avant = self.emettre(self.agent)
        self.assertNotIn(avant.pk, bons.a_revoir(JOUR))
        self.exclure(debut=date.fromordinal(JOUR.toordinal() + 5))
        self.assertNotIn(avant.pk, bons.a_revoir(JOUR))
        bon = self.emettre(self.agent)
        self.assertEqual((bon.date_fin - JOUR).days, 4)
        self.assertIn(avant.pk, bons.a_revoir(date.fromordinal(JOUR.toordinal() + 5)))

    def test_only_its_end_comes_earlier(self):  # A4
        e = self.exclure(validee=False)
        with self.assertRaisesMessage(ValidationError, PAS_VALIDEE):
            exclusions.mettre_fin(e, JOUR, self.social)
        services.valider(e.operation, self.chef_bureau)
        services.valider(e.operation, self.directeur)
        e = exclusions.mettre_fin(e, date(2027, 1, 31), self.social)
        self.assertEqual(self.erreur(lambda: exclusions.mettre_fin(e, date(2027, 2, 1), None)),
                         {"date_fin": [FIN_PLUS_TARD.format(fin="31/01/2027")]})  # fmt: skip
        exclusions.mettre_fin(e, JOUR, self.social)
        for champ, valeur in (("date_fin", None), ("motif", "x"), ("famille", True)):
            e = Exclusion.objects.get(pk=e.pk)
            setattr(e, champ, valeur)
            with self.assertRaisesMessage(PermissionError, EXCLUSION_FIGEE):
                e.save()

    def test_no_overlap(self):  # A5
        e = self.exclure(self.paul, fin=date(2026, 12, 31), validee=False)
        message = {"date_debut": [CHEVAUCHE.format(debut=f"{JOUR:%d/%m/%Y}")]}
        self.assertEqual(self.erreur(lambda: self.exclure(self.paul, debut=date(2026, 12, 31))),
                         message)  # fmt: skip
        self.exclure(self.aline)
        self.exclure(self.paul, debut=date(2027, 1, 1), validee=False)
        services.rejeter(e.operation, self.chef_bureau, "Motif insuffisant")
        self.exclure(self.paul, fin=date(2026, 12, 31))

    def test_the_api(self):  # A12
        client = self.api()
        corps = {"agent": self.agent.pk, "enfant": self.paul.pk, "date_debut": f"{JOUR}",
                 "motif": "Abus"}  # fmt: skip
        self.assertEqual(self.api(self.directeur).post(URL, corps, format="json").status_code, 403)
        self.assertEqual(set(client.post(URL, {"agent": self.agent.pk}, format="json").json()),
                         {"date_debut", "motif"})  # fmt: skip
        lue = client.post(URL, corps, format="json")
        self.assertEqual((lue.status_code, lue.json()["statut"]), (201, "soumise"))
        e = Exclusion.objects.get()
        vue = self.api(self.chef_bureau).get(f"/api/validations/{e.operation_id}/").json()
        self.assertEqual(vue["exclusion"]["motif"], "Abus")
        self.assertEqual(
            self.api(member("r", "Rémunération"))
            .get(f"/api/validations/{e.operation_id}/").status_code, 404
        )  # fmt: skip
        services.valider(e.operation, self.chef_bureau)
        services.valider(e.operation, self.directeur)
        for q, n in (("paul", 1), ("inconnu", 0)):
            self.assertEqual(client.get(f"{URL}?q={q}").json()["count"], n)
        self.assertEqual(self.api(self.directeur).get(URL).json()["count"], 1)
        self.assertEqual(client.post(f"{URL}{e.pk}/fin/", {}, format="json").status_code, 400)
        lue = client.post(f"{URL}{e.pk}/fin/", {"date_fin": f"{JOUR}"}, format="json")
        self.assertEqual(lue.json()["date_fin"], f"{JOUR}")


class QuotePartTests(ExclusionBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.remuneration = member("remu", "Rémunération")
        cls.periode = cls.mois_demarre(date(2026, 11, 1))
        cls.retenue = cls.item("QPS", "retenue")
        cls.prime = cls.item("PRX", "gain")

    @staticmethod
    def mois_demarre(mois):
        return PeriodePaie.objects.create(mois=mois, demarree_le=timezone.now())

    @staticmethod
    def item(code, nature):
        return RubriquePaie.objects.create(
            code=code, libelle=f"Rubrique {code}", libelle_en=code, nature=nature,
            mode_calcul="montant_saisi", ordre=50, date_ouverture=D2015,
        )  # fmt: skip

    def taux(self, valeur=20):
        return Parametre.objects.create(
            cle=Cle.QUOTE_PART_SOINS, valeur=valeur, date_ouverture=D2015
        )

    def dues(self):
        return [(d.agent.pk, d.montant("USD"), d.montant("CDF")) for d in quotes_parts.dues()]

    def reprendre(self, periode=None, rubrique=None, taux=None):
        return quotes_parts.reprendre(
            periode or self.periode, rubrique or self.retenue, taux, self.remuneration
        )

    def test_the_rate(self):  # A6
        self.valider(self.soumise({}, numero="A"))
        self.assertEqual(self.dues(), [])
        parametre = self.taux()
        bon = {"numero_bon": self.emettre(self.agent).numero}
        facture = self.soumise(bon, bon | {"date_soins": AVRIL}, numero="B")
        self.assertEqual((facture.quote_part, self.dues()), (20, []))
        self.valider(facture)
        self.assertEqual(self.dues(), [(self.agent.pk, 8, 0)])
        parametre.valeur = 50
        brut_update(parametre)
        self.assertEqual(self.dues(), [(self.agent.pk, 8, 0)])

    def test_the_family_adds_up(self):  # A7
        self.taux()
        paul = self.enfant(self.agent)
        bon = self.emettre(self.agent, paul)
        facture = self.recue({}, {"numero_bon": bon.numero, "patient": bon.beneficiaire_nom}, SANS)
        for ligne in facture.lignes.all():
            factures.decider_ligne(ligne, Decimal(20), MOTIF, self.social)
        self.valider(factures.soumettre(facture, self.social))
        self.assertEqual(self.dues(), [(self.agent.pk, 8, 0)])

    def test_taken_once(self):  # A9
        self.taux()
        self.valider(self.soumise({}))
        faite = self.reprendre()
        [saisie] = faite.saisies
        self.assertEqual((saisie.montant, saisie.motif),
                         (4, "Quote-part des soins, factures de 11/2026"))  # fmt: skip
        self.assertEqual(self.dues(), [])
        decembre = self.mois_demarre(date(2026, 12, 1))
        with self.assertRaisesMessage(ValidationError, quotes_parts.RIEN):
            self.reprendre(decembre)
        saisies.retirer(saisie, self.remuneration)
        self.assertIsNone(QuotePart.objects.get().saisie)
        self.assertEqual(self.dues(), [(self.agent.pk, 4, 0)])
        self.reprendre(decembre)
        self.assertEqual(QuotePart.objects.get().saisie.periode, decembre)

    def test_in_francs(self):  # A10
        self.taux()
        tarifs.creer(self.php, date(2026, 1, 1), OrigineGrille.VIDE, None,
                     [acte("P1", "140000", "CDF")])  # fmt: skip
        bon = self.emettre(self.agent, chez=self.php)
        self.valider(self.soumise(
            {"numero_bon": bon.numero, "code": "P1", "prix_unitaire": 140000,
             "montant": Decimal(140000)}, prestataire=self.php, devise="CDF",
        ))  # fmt: skip
        self.assertEqual(self.dues(), [(self.agent.pk, 0, 28000)])
        for taux, message in ((None, quotes_parts.TAUX_REQUIS), (Decimal(3), quotes_parts.TAUX_BORNES)):  # fmt: skip  # noqa: E501
            self.assertEqual(self.erreur(lambda t=taux: self.reprendre(taux=t)),
                             {"taux": [message]})  # fmt: skip
        [saisie] = self.reprendre(taux=Decimal(2800)).saisies
        self.assertEqual(saisie.montant, 10)
        self.assertIn(
            "1 USD = 2 800,00 CDF", saisie.motif.replace("\u202f", " ").replace("\xa0", " ")
        )

    def test_those_left_for_later(self):  # A11
        self.taux()
        self.valider(self.soumise({}))
        self.assertEqual(self.erreur(lambda: self.reprendre(rubrique=self.prime)),
                         {"rubrique": [quotes_parts.RETENUE]})  # fmt: skip
        autre = self.emettre(self.engager("Ngoy"))
        self.valider(self.soumise({"numero_bon": autre.numero, "patient": autre.beneficiaire_nom},
                                  numero="Z"))  # fmt: skip
        saisies.enregistrer(self.periode, self.retenue, [self.agent],
        motif = saisie.motif.replace("\u202f", " ").replace("\xa0", " ")
        self.assertIn("1 USD = 2 800,00 CDF", motif)
        faite = self.reprendre()
        self.assertEqual([s.agent for s in faite.saisies], [autre.agent])
        self.assertEqual(faite.deja, [self.agent])
        ancien = self.mois_demarre(date(2014, 1, 1))
        self.retenue.date_ouverture = date(2010, 1, 1)
        brut_update(self.retenue)
        with self.assertRaisesMessage(ValidationError, quotes_parts.RIEN):
            self.reprendre(ancien)
        self.assertEqual(quotes_parts.absents(ancien.mois, [self.agent.pk]), {self.agent.pk})

    def test_what_remuneration_reads(self):  # A8
        self.taux()
        self.valider(self.soumise({}))
        client = self.api(self.remuneration)
        lue = client.get(f"{PAIE}?mois=2026-11")
        [due] = lue.json()["agents"]
        self.assertEqual((due["usd"], due["en_service"]), ("4.00", True))
        codes = {r["code"] for r in lue.json()["rubriques"]}
        self.assertIn("QPS", codes)
        self.assertNotIn("PRX", codes)
        for tu in ("F-12", "Fleuve", "Consultation", self.bon.numero):
            self.assertNotIn(tu, lue.content.decode())
        corps = {"mois": "2026-11", "rubrique": self.retenue.pk}
        for user in (self.social, self.directeur):
            self.assertEqual(self.api(user).post(PAIE, corps, format="json").status_code, 403)
        self.assertEqual(self.api().get(f"{PAIE}?mois=2026-11").status_code, 403)
        self.assertEqual(client.post(PAIE, corps, format="json").json()["saisies"], 1)
        self.assertEqual(SaisiePaie.objects.count(), 1)


def brut_update(row):
    """Past the rules of the row: what a later correction could write."""
    from django.db import models

    champs = {f.attname: getattr(row, f.attname) for f in row._meta.fields if not f.primary_key}
    models.QuerySet(type(row)).filter(pk=row.pk).update(**champs)
