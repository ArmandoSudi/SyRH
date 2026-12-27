"""Care vouchers: who may receive one, until when, the numbers, the API. The cases K and the
criteria A are those of specs/2026-12-23-care-vouchers/validation.md; the dates of CasTests are
written as they are there, never computed."""

from datetime import date, timedelta
from threading import Barrier, Thread
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, TransactionTestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from apps.agents.models import Agent, Conjoint, Contrat, Enfant, FinDependance, Sortie, Suspension
from apps.audit.models import EntreeAudit
from apps.referentiels.models import (
    Cle,
    MotifSortie,
    Parametre,
    Site,
    TypeContrat,
    TypeDocument,
    TypeSuspension,
)
from apps.referentiels.test_access import member
from apps.validations.models import Operation, StatutOperation

from . import bons
from .models import (
    PAS_SON_DEPENDANT,
    TYPE_SOIN_PRIS,
    UN_BENEFICIAIRE,
    BonDeSoins,
    Lien,
    TypeSoin,
)
from .tests import convention, prestataire

URL = "/api/social/bons/"
TYPES = "/api/social/types-soin/"
JOUR = date(2026, 3, 10)
D2015 = date(2015, 1, 1)
UN_JOUR = timedelta(days=1)


def brut(row):
    """Saved without the rules of the module that owns it."""
    type(row)._base_manager.bulk_create([row])
    return row


def au(jour):
    """The day it is, for the API and the services."""
    return patch("django.utils.timezone.localdate", side_effect=lambda *a, **k: jour)


class Donnees:
    """Agents, dependants and providers, made without the circuit."""

    numero = 0

    @classmethod
    def donnees(cls):
        cls.cdi, _ = TypeContrat.objects.get_or_create(
            code="CDI", defaults={"nom": "CDI", "duree_determinee": False, "periode_essai": True,
                                  "date_ouverture": D2015},
        )  # fmt: skip
        Parametre.objects.get_or_create(
            cle=Cle.AGE_LIMITE_ENFANT, defaults={"valeur": 25, "date_ouverture": D2015}
        )
        cls.hdf = prestataire("HDF", "Hôpital du Fleuve")
        convention(cls.hdf, date(2020, 1, 1))
        cls.soin = TypeSoin.objects.get(nom="Consultation")
        cls.decision, _ = TypeDocument.objects.get_or_create(
            code="DECX", defaults={"nom": "Décision d'essai", "date_ouverture": D2015}
        )

    @classmethod
    def engager(cls, nom="Kabongo", contrat=True, fin=None):
        Donnees.numero += 1
        agent = Agent.objects.create(
            matricule=f"B/{Donnees.numero:04d}", nom=nom, prenom="Jean", sexe="M",
            date_naissance=date(1980, 5, 5), lieu_naissance="Kinshasa",
        )  # fmt: skip
        if contrat:
            brut(Contrat(agent=agent, type_contrat=cls.cdi, date_debut=D2015, date_fin=fin))
        return agent

    def attente(self, type_operation, agent, statut=StatutOperation.SOUMISE):
        return Operation.objects.create(type_operation=type_operation, agent=agent, statut=statut)

    def epouse(self, agent, **autres):
        valeurs = {"nom": "Mbuyi", "prenom": "Anne", "date_naissance": date(1985, 2, 2),
                   "lieu_naissance": "Kananga", "date_mariage": date(2012, 6, 6)}  # fmt: skip
        return brut(Conjoint(agent=agent, **{**valeurs, **autres}))

    def enfant(self, agent, naissance=date(2012, 1, 1), **autres):
        valeurs = {"nom": "Kabongo", "prenom": "Paul", "sexe": "M", "lieu_naissance": "Kinshasa"}
        return brut(Enfant(agent=agent, date_naissance=naissance, **{**valeurs, **autres}))

    def suspendre(self, agent, debut, fin=date(2027, 12, 31), genre="detachement", **autres):
        type_, _ = TypeSuspension.objects.get_or_create(
            code=genre[:5].upper(), defaults={
                "nom": genre, "evenement": genre, "type_document": self.decision,
                "compte_anciennete": True, "date_ouverture": D2015},
        )  # fmt: skip
        return brut(Suspension(agent=agent, type_suspension=type_, date_debut=debut,
                               date_fin=fin, **autres))  # fmt: skip

    def sortir(self, agent, jour, **autres):
        motif, _ = MotifSortie.objects.get_or_create(
            code="DEMX", defaults={"nom": "Démission", "type_document": self.decision,
                                   "date_ouverture": D2015},
        )  # fmt: skip
        return brut(Sortie(agent=agent, motif=motif, date_sortie=jour, **autres))

    def emettre(self, agent, dependant=None, jour=JOUR, chez=None, soin=None, auteur=None):
        return bons.emettre(agent, dependant, chez or self.hdf, soin or self.soin, auteur, jour)

    def refuse(self, champ, texte, agent, dependant=None, **options):
        avant = BonDeSoins.objects.count()
        with self.assertRaises(ValidationError) as ctx:
            self.emettre(agent, dependant, **options)
        self.assertEqual(set(ctx.exception.message_dict), {champ})
        self.assertIn(texte, ctx.exception.message_dict[champ][0])
        self.assertEqual(BonDeSoins.objects.count(), avant)


class Base(Donnees, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.donnees()


class CasTests(Base):
    def test_k1_k2_the_agent_then_his_wife(self):
        agent = self.engager()
        bon = self.emettre(agent)
        self.assertEqual((bon.numero, bon.date_fin), ("BS/26/00001", date(2026, 4, 8)))
        bon = self.emettre(agent, self.epouse(agent))
        self.assertEqual((bon.numero, bon.agent, bon.lien), ("BS/26/00002", agent, Lien.CONJOINT))

    def test_k3_marriage_waiting(self):
        agent = self.engager()
        epouse = self.epouse(agent, operation=self.attente("mariage", agent))
        self.refuse("beneficiaire", "pas encore validé", agent, epouse)

    def test_k4_divorced(self):
        agent = self.engager()
        epouse = self.epouse(agent)
        brut(FinDependance(agent=agent, conjoint=epouse, motif="divorce",
                           date_fin=date(2026, 3, 1)))  # fmt: skip
        self.refuse("beneficiaire", "Fin de la qualité de dépendant : 01/03/2026", agent, epouse)

    def test_k5_k6_the_age_limit(self):
        agent = self.engager()
        bon = self.emettre(agent, self.enfant(agent, date(2001, 3, 20)))
        self.assertEqual(bon.date_fin, date(2026, 3, 19))
        lu = bons.charger(agent.pk)
        validite = bons.fin_de_validite(lu, lu.enfants.all()[0], self.hdf, JOUR)
        self.assertEqual(validite.raison, "Limite de 25 ans atteinte le 20/03/2026.")
        aine = self.enfant(agent, date(2001, 3, 10))
        self.refuse("beneficiaire", "Limite de 25 ans atteinte le 10/03/2026", agent, aine)

    def test_k7_on_detachement(self):
        agent = self.engager()
        self.suspendre(agent, date(2026, 2, 1))
        for dependant in (None, self.enfant(agent)):
            self.refuse("beneficiaire", "Agent en détachement à partir du 01/02/2026",
                        agent, dependant)  # fmt: skip

    def test_k8_k9_the_exit(self):
        agent, autre = self.engager(), self.engager()
        self.sortir(agent, date(2026, 3, 9))
        for dependant in (None, self.enfant(agent)):
            self.refuse("beneficiaire", "Dernier jour de service", agent, dependant)
        self.sortir(autre, date(2026, 3, 20))
        self.assertEqual(self.emettre(autre).date_fin, date(2026, 3, 20))

    def test_k10_the_agreement(self):
        agent = self.engager()
        accord = self.hdf.conventions.get()
        accord.date_fin = date(2026, 3, 31)
        accord.save()
        self.assertEqual(self.emettre(agent).date_fin, date(2026, 3, 31))
        accord.date_fin = date(2026, 2, 28)
        accord.save()
        self.refuse("prestataire", "aucune convention en vigueur le 10/03/2026", agent)

    def test_k14_the_parameter_changes(self):
        agent = self.engager()
        premier = self.emettre(agent)
        row = Parametre.objects.get(cle=Cle.VALIDITE_BON)
        row.date_fermeture = date(2026, 4, 1)
        row.save()
        Parametre.objects.create(cle=Cle.VALIDITE_BON, valeur=15, date_ouverture=date(2026, 4, 1))
        premier.refresh_from_db()
        self.assertEqual(premier.date_fin, date(2026, 4, 8))
        self.assertEqual(self.emettre(agent, jour=date(2026, 4, 1)).date_fin, date(2026, 4, 15))

    def test_k15_the_sequence_restarts(self):
        agent = self.engager()
        self.emettre(agent)
        self.assertEqual(self.emettre(agent, jour=date(2027, 1, 4)).numero, "BS/27/00001")
        self.assertEqual(self.emettre(agent).numero, "BS/26/00002")


class ReglesTests(Base):
    def test_each_other_refusal(self):  # A6
        cas = [
            ("Aucun contrat", self.engager(contrat=False)),
            ("Aucun contrat", self.engager(fin=date(2026, 3, 9))),
        ]
        attente = self.engager(contrat=False)
        operation = self.attente("engagement", attente)
        brut(Contrat(agent=attente, type_contrat=self.cdi, date_debut=D2015, operation=operation))
        cas.append(("engagement de l'agent n'est pas encore validé", attente))
        dispo = self.engager()
        self.suspendre(dispo, JOUR, genre="disponibilite")
        cas.append(("Agent en disponibilité", dispo))
        for texte, agent in cas:
            with self.subTest(texte):
                self.refuse("beneficiaire", texte, agent)
        agent = self.engager()
        ne_demain = self.enfant(agent, JOUR + UN_JOUR)
        self.refuse("beneficiaire", "Dépendant à partir du 11/03/2026", agent, ne_demain)

    def test_a_pending_event_changes_nothing(self):  # D6, D7
        agent = self.engager()
        epouse = self.epouse(agent)
        self.suspendre(agent, JOUR, operation=self.attente("detachement", agent))
        self.sortir(agent, JOUR, operation=self.attente("sortie", agent))
        brut(FinDependance(agent=agent, conjoint=epouse, motif="divorce", date_fin=JOUR,
                           operation=self.attente("fin_dependance", agent)))  # fmt: skip
        self.assertEqual(self.emettre(agent, epouse).date_fin, date(2026, 4, 8))

    def test_ends_already_known(self):  # A9
        fin = date(2026, 3, 25)
        contrat = self.engager(fin=fin)
        suspendu = self.engager()
        self.suspendre(suspendu, fin + UN_JOUR)
        for agent in (contrat, suspendu):
            self.assertEqual(self.emettre(agent).date_fin, fin)
        parent = self.engager()
        enfant = self.enfant(parent)
        brut(FinDependance(agent=parent, enfant=enfant, motif="mariage_enfant",
                           date_fin=fin + UN_JOUR))  # fmt: skip
        self.assertEqual(self.emettre(parent, enfant).date_fin, fin)
        # The earliest of several: the contract ends before the agreement.
        accord = self.hdf.conventions.get()
        accord.date_fin = date(2026, 3, 28)
        accord.save()
        self.assertEqual(self.emettre(contrat).date_fin, fin)
        self.assertEqual(self.emettre(self.engager()).date_fin, date(2026, 3, 28))

    def test_a_right_renewed_the_next_day_goes_on(self):  # D13
        agent = self.engager(fin=date(2026, 3, 25))
        brut(Contrat(agent=agent, type_contrat=self.cdi, date_debut=date(2026, 3, 26)))
        accord = self.hdf.conventions.get()
        accord.date_fin = date(2026, 3, 31)
        accord.save()
        convention(self.hdf, date(2026, 4, 1))
        self.assertEqual(self.emettre(agent).date_fin, date(2026, 4, 8))

    def test_valid_on_its_last_covered_day(self):
        agent = self.engager()
        self.sortir(agent, JOUR)
        self.assertEqual(self.emettre(agent).date_fin, JOUR)

    def test_what_is_offered_is_what_is_accepted(self):  # A7
        agent = self.engager()
        self.epouse(agent, operation=self.attente("mariage", agent))
        self.enfant(agent)
        self.enfant(agent, date(2000, 1, 1))
        lue = bons.couverture(bons.charger(agent.pk), JOUR)
        self.assertEqual([p.lien for p in lue.personnes],
                         ["agent", "conjoint", "enfant", "enfant"])  # fmt: skip
        modeles = {Lien.CONJOINT: Conjoint, Lien.ENFANT: Enfant}
        for p in lue.personnes:
            dependant = modeles[p.lien].objects.get(pk=p.id) if p.lien in modeles else None
            with self.subTest(p.nom, lien=p.lien):
                if p.refus:
                    self.refuse("beneficiaire", p.refus, agent, dependant)
                else:
                    self.emettre(agent, dependant)

    def test_several_reasons_come_together(self):
        agent = self.engager(contrat=False)
        self.soin.propose = False
        with self.assertRaises(ValidationError) as ctx:
            self.emettre(agent, chez=prestataire("SANS", "Sans convention"))
        self.assertEqual(set(ctx.exception.message_dict),
                         {"beneficiaire", "prestataire", "type_soin"})  # fmt: skip


class BonTests(Base):
    def base(self, **valeurs):
        agent = valeurs.pop("agent", None) or self.engager()
        return BonDeSoins(**{
            "annee": 2026, "rang": 9, "numero": "BS/26/00009", "agent": agent,
            "prestataire": self.hdf, "type_soin": self.soin, "agent_matricule": "X",
            "agent_nom": "X", "beneficiaire_nom": "X", "beneficiaire_naissance": D2015,
            "prestataire_nom": "X", "type_soin_nom": "X", "date_emission": JOUR,
            "date_fin": JOUR, **valeurs,
        })  # fmt: skip

    def test_the_database_refuses(self):  # A2, A3
        agent = self.engager()
        self.emettre(agent)
        cas = {
            "bon_rang_unique": {"rang": 1},
            "numero": {"numero": "BS/26/00001"},
            "bon_numero_valide": {"numero": "26/00009"},
            "bon_un_beneficiaire": {"agent": agent, "conjoint": self.epouse(agent),
                                    "enfant": self.enfant(agent)},
            "bon_dates_coherentes": {"date_fin": JOUR - UN_JOUR},
            "bon_noms_gardes": {"beneficiaire_nom": " "},
        }  # fmt: skip
        for contrainte, valeurs in cas.items():
            with (
                self.subTest(contrainte),
                self.assertRaisesMessage(IntegrityError, contrainte),
                transaction.atomic(),
            ):
                brut(self.base(**valeurs))

    def test_another_agents_dependant(self):  # A3
        agent, autre = self.engager(), self.engager()
        enfant = self.enfant(autre)
        self.refuse("beneficiaire", PAS_SON_DEPENDANT, agent, enfant)
        with self.assertRaises(ValidationError) as ctx:
            self.base(agent=agent, enfant=enfant).full_clean()
        self.assertEqual(ctx.exception.message_dict["beneficiaire"], [PAS_SON_DEPENDANT])

    def test_it_keeps_its_names(self):  # A4
        agent = self.engager()
        bon = self.emettre(agent, self.epouse(agent))
        Agent._base_manager.filter(pk=agent.pk).update(nom="Autre")
        Conjoint._base_manager.filter(agent=agent).update(nom="Autre")
        self.hdf.nom = "Hôpital Neuf"
        self.hdf.save()
        self.soin.nom = "Visite"
        self.soin.save()
        bon.refresh_from_db()
        self.assertEqual(
            (bon.agent_nom, bon.beneficiaire_nom, bon.prestataire_nom, bon.type_soin_nom),
            ("Kabongo Jean", "Mbuyi Anne", "Hôpital du Fleuve", "Consultation"),
        )

    def test_never_changed_nor_deleted(self):  # A5
        bon = self.emettre(self.engager())
        bon.date_fin = date(2026, 12, 31)
        for faire in (bon.save, bon.delete):
            with self.assertRaises(PermissionError):
                faire()

    def test_care_types(self):  # D11
        double = TypeSoin(nom=" consultation ")
        with self.assertRaises(ValidationError) as ctx:
            double.full_clean()
        self.assertEqual(ctx.exception.message_dict["nom"], [TYPE_SOIN_PRIS])
        with self.assertRaisesMessage(IntegrityError, "type_soin_unique"), transaction.atomic():
            brut(double_brut := TypeSoin(nom="CONSULTATION"))
            self.fail(double_brut)
        with self.assertRaisesMessage(IntegrityError, "type_soin_rens"), transaction.atomic():
            brut(TypeSoin(nom=" "))
        with self.assertRaises(PermissionError):
            self.soin.delete()


class NumerosSimultanesTests(Donnees, TransactionTestCase):
    """A1: two vouchers issued at the same moment, in two real transactions."""

    def test_two_numbers(self):
        Site.objects.get_or_create(code="KIN", defaults={"nom": "Kinshasa", "ville": "Kinshasa"})
        TypeSoin.objects.get_or_create(nom="Consultation")
        Parametre.objects.get_or_create(
            cle=Cle.VALIDITE_BON, defaults={"valeur": 30, "date_ouverture": D2015}
        )
        self.donnees()
        agents = [self.engager() for _ in range(4)]
        depart, numeros = Barrier(4, timeout=10), []

        def emettre(agent):
            try:
                depart.wait()
                numeros.append(self.emettre(agent).numero)
            except Exception as error:  # noqa: BLE001 - reported by the assertion
                numeros.append(repr(error))
            finally:
                connection.close()

        fils = [Thread(target=emettre, args=(agent,)) for agent in agents]
        for fil in fils:
            fil.start()
        for fil in fils:
            fil.join(timeout=20)
        self.assertCountEqual(numeros, [f"BS/26/0000{i}" for i in range(1, 5)])


class ApiTests(Base):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.social = member("social", "Social")
        cls.chef = member("chef", "Chef de service — Social")
        cls.drh = member("drh", "Direction RH")
        cls.auditeur = member("auditeur", "Auditeur")

    def setUp(self):
        self.enterContext(au(JOUR))

    def api(self, user=None):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client

    def corps(self, agent=None, **autres):
        return {"agent": (agent or self.engager()).pk, "prestataire": self.hdf.pk,
                "type_soin": self.soin.pk, **autres}  # fmt: skip

    def test_who_reads_and_writes(self):  # section 4
        autres = [
            member(f"autre{i}", groupe)
            for i, groupe in enumerate(
                ("Gestion de carrière", "Administration du personnel", "Rémunération", "Formation",
                 "Chef de service — Rémunération", "Administrateur système")
            )
        ]  # fmt: skip
        agent = self.engager()
        bon = self.emettre(agent)
        cas = [(None, 401, 401, 401), (self.social, 200, 201, 200), (self.chef, 200, 201, 200),
               (self.drh, 200, 403, 403), (self.auditeur, 403, 403, 403),
               (member("personne"), 403, 403, 403),
               *((a, 403, 403, 403) for a in autres)]  # fmt: skip
        params = f"?agent={agent.pk}&prestataire={self.hdf.pk}"
        for i, (user, lit, cree, corrige) in enumerate(cas):
            with self.subTest(user=user):
                api = self.api(user)
                for url in (URL, f"{URL}{bon.pk}/", f"{URL}couverture/{params}",
                            f"{URL}validite/{params}", TYPES):  # fmt: skip
                    self.assertEqual(api.get(url).status_code, lit, url)
                self.assertEqual(api.post(URL, self.corps(agent), format="json").status_code, cree)
                self.assertEqual(
                    api.post(TYPES, {"nom": f"Soin {i}"}, format="json").status_code, cree
                )
                self.assertEqual(
                    api.patch(f"{TYPES}{self.soin.pk}/", {"propose": True}, format="json")
                    .status_code, corrige,
                )  # fmt: skip

    def test_issued_with_its_number_and_author(self):  # A2, K1
        agent = self.engager()
        enfant = self.enfant(agent)
        corps = self.corps(agent, enfant=enfant.pk, numero="BS/26/99999", rang=99999,
                           date_fin="2030-01-01")  # fmt: skip
        reponse = self.api(self.social).post(URL, corps, format="json")
        self.assertEqual(reponse.status_code, 201, reponse.content)
        lu = reponse.json()
        attendu = {"numero": "BS/26/00001", "lien_libelle": "Enfant", "date_fin": "2026-04-08",
                   "date_emission": "2026-03-10", "beneficiaire_nom": "Kabongo Paul",
                   "emetteur": "social", "type_soin_nom": "Consultation"}  # fmt: skip
        self.assertEqual({c: lu[c] for c in attendu}, attendu)
        self.assertEqual(BonDeSoins.objects.get().cree_par, self.social)

    def test_no_change_nor_deletion(self):  # A5
        url = f"{URL}{self.emettre(self.engager()).pk}/"
        for methode in ("put", "delete"):
            with self.subTest(methode):
                reponse = getattr(self.api(self.social), methode)(url, {}, format="json")
                self.assertEqual(reponse.status_code, 405)
        corps = self.corps(date_soins="2026-03-01", motif="Malaise")
        reponse = self.api(self.social).patch(url, corps, format="json")
        self.assertEqual(reponse.json(), {"non_field_errors": [bons.PAS_REJETE]})

    def test_refusals_beside_their_field(self):  # A6
        api = self.api(self.social)
        self.assertEqual(set(api.post(URL, {}, format="json").json()),
                         {"agent", "prestataire", "type_soin"})  # fmt: skip
        agent = self.engager()
        deux = self.corps(agent, conjoint=self.epouse(agent).pk, enfant=self.enfant(agent).pk)
        self.assertEqual(api.post(URL, deux, format="json").json(),
                         {"beneficiaire": [UN_BENEFICIAIRE]})  # fmt: skip
        sorti = self.engager()
        self.sortir(sorti, JOUR - UN_JOUR)
        self.assertEqual(
            api.post(URL, self.corps(sorti), format="json").json(),
            {"beneficiaire": ["Dernier jour de service de l'agent : 09/03/2026."]},
        )

    def test_the_last_day_before_issuing(self):  # D13, D24
        agent = self.engager()
        enfant = self.enfant(agent, date(2001, 3, 20))
        api = self.api(self.social)
        base = f"{URL}validite/?agent={agent.pk}&prestataire={self.hdf.pk}"
        self.assertEqual(api.get(base).json(), {"fin": "2026-04-08", "raison": ""})
        self.assertEqual(
            api.get(f"{base}&enfant={enfant.pk}").json(),
            {"fin": "2026-03-19", "raison": "Limite de 25 ans atteinte le 20/03/2026."},
        )

    def test_who_is_covered(self):
        agent = self.engager()
        self.enfant(agent, date(2000, 1, 1))
        url = f"{URL}couverture/?agent={agent.pk}"
        lu = self.api(self.social).get(url).json()
        self.assertEqual((lu["refus"], [bool(p["refus"]) for p in lu["personnes"]]),
                         ("", [False, True]))  # fmt: skip
        lu = self.api(self.social).get(f"{url}&jour=2020-01-01").json()
        self.assertEqual([p["refus"] for p in lu["personnes"]], ["", ""])

    def test_a_closed_care_type(self):  # A8
        api = self.api(self.social)
        bon = api.post(URL, self.corps(), format="json").json()
        api.patch(f"{TYPES}{self.soin.pk}/", {"propose": False}, format="json")
        self.assertEqual(set(api.post(URL, self.corps(), format="json").json()), {"type_soin"})
        self.assertEqual(api.get(f"{URL}{bon['id']}/").json()["type_soin_nom"], "Consultation")
        double = api.post(TYPES, {"nom": "imagerie"}, format="json")
        self.assertEqual(double.json(), {"nom": [TYPE_SOIN_PRIS]})

    def test_filters(self):  # D23
        kasa, ilunga = self.engager("Kasà"), self.engager("Ilunga")
        autre = prestataire("PHA", "Pharmacie", "pharmacie")
        convention(autre, D2015)
        optique = TypeSoin.objects.get(nom="Optique")
        self.emettre(kasa)
        self.emettre(ilunga, self.epouse(ilunga), jour=JOUR + UN_JOUR, chez=autre, soin=optique)
        un, deux = "BS/26/00001", "BS/26/00002"
        cas = {"": [deux, un], "q=kasa": [un], "q=mbuyi": [deux], "q=ilunga anne": [deux],
               "q=26/00001": [un], f"q={kasa.matricule}": [un], "q=rien": [],
               "debut=2026-03-11": [deux], "fin=2026-03-10": [un],
               f"prestataire={autre.pk}": [deux], f"type_soin={optique.pk}": [deux]}  # fmt: skip
        for params, attendu in cas.items():
            with self.subTest(params):
                lus = self.api(self.drh).get(f"{URL}?{params}").json()
                self.assertEqual([b["numero"] for b in lus["results"]], attendu)
        self.assertEqual(self.api(self.drh).get(f"{URL}?debut=hier").status_code, 400)

    def test_audit(self):  # A16
        self.api(self.social).post(URL, self.corps(), format="json")
        entree = EntreeAudit.objects.get(table__model="bondesoins")
        self.assertEqual((entree.module, entree.auteur), ("social", self.social))
        journal = "/api/audit/entrees/"
        self.assertIn("BS/26/00001", self.api(self.drh).get(journal).content.decode())
        self.assertNotIn("BS/26/00001", self.api(self.auditeur).get(journal).content.decode())

    def test_queries_do_not_grow(self):  # A17
        api = self.api(self.drh)
        self.emettre(self.engager(), auteur=self.social)
        api.get(URL)  # the reader's rights are read once
        with CaptureQueriesContext(connection) as avant:
            api.get(URL)
        for i in range(8):
            agent = self.engager()
            auteur = member(f"s{i}", "Social")
            self.emettre(agent, self.enfant(agent), auteur=auteur)
        with self.assertNumQueries(len(avant)):
            self.assertEqual(api.get(URL).json()["count"], 9)
