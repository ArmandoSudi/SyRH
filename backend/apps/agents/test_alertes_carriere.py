"""The career alert kinds. See specs/2026-12-03-career-alerts (D1 to D11; validation C1 to C4,
T1, K1 to K6, L1)."""

from datetime import date, timedelta

from django.db import connection, transaction
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from apps.alertes import moteur
from apps.alertes.models import Alerte
from apps.audit.models import EntreeAudit
from apps.referentiels.models import (
    Cle,
    MotifSortie,
    Parametre,
    Site,
    TypeAlerte,
    TypeDocument,
    TypeSuspension,
)
from apps.validations.models import StatutOperation
from apps.validations.testing import N, fonction, unite

from .alertes import (
    CARRIERE,
    FIN_CONTRAT,
    FIN_INTERIM,
    FIN_PERIODE_ESSAI,
    FIN_SUSPENSION,
    RETRAITE,
    SANS_SEUILS,
    libelle_contrat,
    libelle_interim,
    libelle_retraite,
    libelle_suspension,
)
from .models import Agent, Contrat, Interim, Reprise, Sortie, Suspension
from .test_contrats import type_contrat
from .test_fin_dependance import valider

J = date(2026, 12, 3)


def jours(n: int) -> date:
    return J + timedelta(days=n)


def nouvel_agent(matricule: str, naissance=date(1985, 3, 14)) -> Agent:
    return Agent.objects.create(matricule=matricule, nom="Mukendi", sexe="M",
                                date_naissance=naissance, lieu_naissance="Kinshasa")  # fmt: skip


class Base(TestCase):
    """Common helpers: rows are saved without the model checks, which read today's date."""

    code: str

    @classmethod
    def setUpTestData(cls):
        cls.type = TypeAlerte.objects.get(code=cls.code)
        cls.cdi = type_contrat("CDI", False, True)
        cls.cdd = type_contrat("CDD", True, True)
        cls.agent = nouvel_agent("A/1")
        dec = TypeDocument.objects.create(code="DEC", nom="Décision",
                                          date_ouverture=date(2000, 1, 1))  # fmt: skip
        cls.motif = MotifSortie.objects.create(code="DEM", nom="Démission", type_document=dec,
                                               date_ouverture=date(2000, 1, 1))  # fmt: skip
        cls.dispo = TypeSuspension.objects.create(
            code="DISPO", nom="Mise en disponibilité", evenement="disponibilite",
            type_document=dec, compte_anciennete=False, date_ouverture=date(2000, 1, 1),
        )  # fmt: skip

    def contrat(self, type_contrat, debut, fin=None, essai=None, agent=None) -> Contrat:
        row = Contrat(agent=agent or self.agent, type_contrat=type_contrat, date_debut=debut,
                      date_fin=fin, fin_periode_essai=essai)  # fmt: skip
        Contrat._base_manager.bulk_create([row])
        return row

    def sortie(self, jour, agent=None) -> Sortie:
        row = Sortie(agent=agent or self.agent, motif=self.motif, date_sortie=jour)
        Sortie._base_manager.bulk_create([row])
        return row

    def suspension(self, debut, fin, renouvelle=None, agent=None) -> Suspension:
        row = Suspension(agent=agent or self.agent, type_suspension=self.dispo, date_debut=debut,
                         date_fin=fin, renouvelle=renouvelle)  # fmt: skip
        Suspension._base_manager.bulk_create([row])
        return row

    def reprise(self, suspension, jour) -> Reprise:
        row = Reprise(agent=suspension.agent, suspension=suspension, date_reprise=jour)
        Reprise._base_manager.bulk_create([row])
        return row

    def alertes(self, **filtre):
        rows = Alerte.objects.filter(type=self.type, **filtre)
        return sorted((a.objet_id, a.delai_jours, a.etat) for a in rows)

    def compter(self, n: int, creer) -> int:
        """The queries of a second run over n agents, each given a deadline by `creer`."""
        with transaction.atomic():
            agents = Agent.objects.bulk_create(
                Agent(matricule=f"Q/{n}/{i}", nom="Q", sexe="M", date_naissance=date(1975, 1, 1),
                      lieu_naissance="K") for i in range(n)
            )  # fmt: skip
            for i, agent in enumerate(agents):
                creer(agent, i)
            moteur.calculer(J)
            with CaptureQueriesContext(connection) as context:
                moteur.calculer(jours(1))
            transaction.set_rollback(True)
        return len(context.captured_queries)


class TypesTests(TestCase):
    def test_the_migrations_create_the_types_with_their_default_groups(self):
        for code, nom, delais in (
            (FIN_CONTRAT, "Fin de contrat", [90, 30]),
            (FIN_PERIODE_ESSAI, "Fin de période d'essai", [30, 15]),
            (FIN_SUSPENSION, "Fin de suspension", [30, 15]),
            (FIN_INTERIM, "Fin d'intérim", [30, 7]),
            (RETRAITE, "Départ à la retraite", [365, 180, 90]),
        ):
            with self.subTest(code):
                type_ = TypeAlerte.objects.get(code=code)
                self.assertEqual((type_.nom, type_.delais_jours, type_.actif), (nom, delais, True))
                self.assertEqual(set(type_.groupes.values_list("name", flat=True)), set(CARRIERE))
                self.assertTrue(
                    EntreeAudit.objects.filter(
                        table__model="typealerte",
                        objet_id=type_.pk,
                        changements__contains=[{"champ": "groupes"}],
                        auteur=None,
                    ).exists()
                )


class FinContratTests(Base):
    code = FIN_CONTRAT

    def test_opens_each_lead_time_reached(self):
        loin = self.contrat(self.cdd, date(2026, 1, 1), jours(100), agent=nouvel_agent("A/2"))
        milieu = self.contrat(self.cdd, date(2026, 1, 1), jours(60), agent=nouvel_agent("A/3"))
        proche = self.contrat(self.cdd, date(2026, 1, 1), jours(20), agent=nouvel_agent("A/4"))
        jour_meme = self.contrat(self.cdd, date(2026, 1, 1), J, agent=nouvel_agent("A/5"))
        moteur.calculer(J)
        self.assertEqual(self.alertes(), sorted([
            (milieu.pk, 90, "ouverte"), (proche.pk, 30, "ouverte"), (proche.pk, 90, "ouverte"),
            (jour_meme.pk, 30, "ouverte"), (jour_meme.pk, 90, "ouverte"),
        ]))  # fmt: skip
        self.assertNotIn(loin.pk, [a[0] for a in self.alertes()])
        alerte = Alerte.objects.get(type=self.type, objet_id=milieu.pk)
        self.assertEqual((alerte.objet, alerte.echeance), (milieu, jours(60)))

    def test_a_cdi_raises_nothing(self):
        self.contrat(self.cdi, date(2026, 1, 1), essai=date(2026, 3, 31))
        moteur.calculer(J)
        self.assertEqual(self.alertes(), [])

    def test_a_validated_renewal_resolves_a_pending_one_does_not(self):
        a = self.contrat(self.cdd, date(2026, 1, 1), jours(60))
        other = nouvel_agent("A/2")
        b = self.contrat(self.cdd, date(2026, 1, 1), jours(60), agent=other)
        moteur.calculer(J)
        self.contrat(self.cdd, jours(61), jours(400))
        valider(self.contrat(self.cdd, jours(61), jours(400), agent=other),
                StatutOperation.SOUMISE)  # fmt: skip
        moteur.calculer(J)
        self.assertEqual(self.alertes(), sorted([(a.pk, 90, "resolue"), (b.pk, 90, "ouverte")]))

    def test_a_pending_contract_raises_nothing(self):
        valider(self.contrat(self.cdd, date(2026, 1, 1), jours(20)), StatutOperation.SOUMISE)
        moteur.calculer(J)
        self.assertEqual(self.alertes(), [])

    def test_a_corrected_end_moves_the_alert(self):
        row = self.contrat(self.cdd, date(2026, 1, 1), jours(60))
        moteur.calculer(J)
        Contrat._base_manager.filter(pk=row.pk).update(date_fin=jours(20))
        moteur.calculer(J)
        self.assertEqual(self.alertes(), [
            (row.pk, 30, "ouverte"), (row.pk, 90, "ouverte"), (row.pk, 90, "resolue"),
        ])  # fmt: skip

    def test_an_exit_on_or_before_the_end_settles_it(self):
        row = self.contrat(self.cdd, date(2026, 1, 1), jours(60))
        moteur.calculer(J)
        self.sortie(jours(60))
        moteur.calculer(J)
        self.assertEqual(self.alertes(), [(row.pk, 90, "resolue")])

    def test_an_exit_after_the_end_does_not(self):
        row = self.contrat(self.cdd, date(2026, 1, 1), jours(60))
        self.sortie(jours(90))
        moteur.calculer(J)
        self.assertEqual(self.alertes(), [(row.pk, 90, "ouverte")])

    def test_past_its_end_the_alert_is_past_due(self):
        row = self.contrat(self.cdd, date(2026, 1, 1), jours(10))
        moteur.calculer(J)
        moteur.calculer(jours(11))
        self.assertEqual({a[2] for a in self.alertes(objet_id=row.pk)}, {"echue"})

    def test_the_label(self):
        row = self.contrat(self.cdd, date(2026, 2, 1), date(2027, 1, 31), essai=date(2026, 4, 30))
        attendu = "Contrat CDD du 01/02/2026 au 31/01/2027 — essai jusqu'au 30/04/2026"
        self.assertEqual(libelle_contrat(row), attendu)

    def test_the_query_count_does_not_grow_with_the_agents(self):
        def creer(agent, i):
            self.contrat(self.cdd, date(2026, 1, 1), jours(20 + i % 10), agent=agent)

        self.assertEqual(self.compter(10, creer), self.compter(200, creer))


class FinPeriodeEssaiTests(Base):
    code = FIN_PERIODE_ESSAI

    def test_opens_each_lead_time_reached(self):
        loin = self.contrat(self.cdi, date(2026, 6, 1), essai=jours(40))
        proche = self.contrat(self.cdd, date(2026, 6, 1), jours(300), jours(20),
                              agent=nouvel_agent("A/2"))  # fmt: skip
        tres_proche = self.contrat(self.cdi, date(2026, 6, 1), essai=jours(10),
                                   agent=nouvel_agent("A/3"))  # fmt: skip
        moteur.calculer(J)
        self.assertEqual(self.alertes(), sorted([
            (proche.pk, 30, "ouverte"),
            (tres_proche.pk, 15, "ouverte"), (tres_proche.pk, 30, "ouverte"),
        ]))  # fmt: skip
        self.assertNotIn(loin.pk, [a[0] for a in self.alertes()])
        moteur.calculer(jours(5))
        self.assertIn((proche.pk, 15, "ouverte"), self.alertes())

    def test_a_corrected_date_moves_the_alert(self):
        row = self.contrat(self.cdi, date(2026, 6, 1), essai=jours(20))
        moteur.calculer(J)
        Contrat._base_manager.filter(pk=row.pk).update(fin_periode_essai=jours(25))
        moteur.calculer(J)
        self.assertEqual(self.alertes(), [(row.pk, 30, "ouverte"), (row.pk, 30, "resolue")])

    def test_a_pending_contract_raises_nothing(self):
        valider(self.contrat(self.cdi, date(2026, 6, 1), essai=jours(20)),
                StatutOperation.SOUMISE)  # fmt: skip
        moteur.calculer(J)
        self.assertEqual(self.alertes(), [])

    def test_an_exited_agent_gets_none(self):
        self.contrat(self.cdi, date(2026, 6, 1), essai=jours(20))
        self.sortie(J - timedelta(days=1))
        moteur.calculer(J)
        self.assertEqual(self.alertes(), [])

    def test_the_label_without_an_end(self):
        row = self.contrat(self.cdi, date(2026, 6, 1), essai=date(2026, 8, 31))
        attendu = "Contrat CDI depuis le 01/06/2026 — essai jusqu'au 31/08/2026"
        self.assertEqual(libelle_contrat(row), attendu)

    def test_the_query_count_does_not_grow_with_the_agents(self):
        def creer(agent, i):
            self.contrat(self.cdi, date(2026, 6, 1), essai=jours(5 + i % 10), agent=agent)

        self.assertEqual(self.compter(10, creer), self.compter(200, creer))


class FinSuspensionTests(Base):
    code = FIN_SUSPENSION
    DEBUT = date(2026, 6, 1)

    def test_opens_each_lead_time_reached(self):
        loin = self.suspension(self.DEBUT, jours(40))
        proche = self.suspension(self.DEBUT, jours(20), agent=nouvel_agent("A/2"))
        tres_proche = self.suspension(self.DEBUT, jours(10), agent=nouvel_agent("A/3"))
        moteur.calculer(J)
        self.assertEqual(self.alertes(), sorted([
            (proche.pk, 30, "ouverte"),
            (tres_proche.pk, 15, "ouverte"), (tres_proche.pk, 30, "ouverte"),
        ]))  # fmt: skip
        self.assertNotIn(loin.pk, [a[0] for a in self.alertes()])
        alerte = Alerte.objects.get(type=self.type, objet_id=proche.pk)
        self.assertEqual((alerte.agent_id, alerte.echeance), (proche.agent_id, jours(20)))

    def test_a_validated_renewal_moves_the_deadline_a_pending_one_does_not(self):
        premiere = self.suspension(self.DEBUT, jours(20))
        moteur.calculer(J)
        renouvellement = self.suspension(jours(21), jours(25), renouvelle=premiere)
        valider(renouvellement, StatutOperation.SOUMISE)
        moteur.calculer(J)
        self.assertEqual(self.alertes(), [(premiere.pk, 30, "ouverte")])

        valider(renouvellement)
        moteur.calculer(J)
        self.assertEqual(self.alertes(), sorted([
            (premiere.pk, 30, "resolue"), (renouvellement.pk, 30, "ouverte"),
        ]))  # fmt: skip

    def test_a_validated_reprise_settles_it(self):
        row = self.suspension(self.DEBUT, jours(20))
        moteur.calculer(J)
        self.reprise(row, jours(5))
        moteur.calculer(J)
        self.assertEqual(self.alertes(), [(row.pk, 30, "resolue")])

    def test_a_pending_reprise_does_not(self):
        row = self.suspension(self.DEBUT, jours(20))
        valider(self.reprise(row, jours(5)), StatutOperation.SOUMISE)
        moteur.calculer(J)
        self.assertEqual(self.alertes(), [(row.pk, 30, "ouverte")])

    def test_a_pending_suspension_raises_nothing(self):
        valider(self.suspension(self.DEBUT, jours(20)), StatutOperation.SOUMISE)
        moteur.calculer(J)
        self.assertEqual(self.alertes(), [])

    def test_a_corrected_end_moves_the_alert(self):
        row = self.suspension(self.DEBUT, jours(20))
        moteur.calculer(J)
        Suspension._base_manager.filter(pk=row.pk).update(date_fin=jours(10))
        moteur.calculer(J)
        self.assertEqual(self.alertes(), [
            (row.pk, 15, "ouverte"), (row.pk, 30, "ouverte"), (row.pk, 30, "resolue"),
        ])  # fmt: skip

    def test_an_exited_agent_gets_none(self):
        row = self.suspension(self.DEBUT, jours(20))
        moteur.calculer(J)
        self.sortie(jours(3))
        moteur.calculer(J)
        self.assertEqual(self.alertes(), [(row.pk, 30, "resolue")])

    def test_the_label(self):
        row = self.suspension(date(2026, 3, 1), date(2026, 8, 31))
        self.assertEqual(
            libelle_suspension(row), "Mise en disponibilité du 01/03/2026 au 31/08/2026"
        )

    def test_the_query_count_does_not_grow_with_the_agents(self):
        def creer(agent, i):
            self.suspension(self.DEBUT, jours(5 + i % 10), agent=agent)

        self.assertEqual(self.compter(10, creer), self.compter(200, creer))


class FinInterimTests(Base):
    code = FIN_INTERIM
    DEBUT = date(2026, 6, 1)

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        Site.objects.get_or_create(code="KIN", defaults={"nom": "Kinshasa", "ville": "Kinshasa",
                                                         "siege": True})  # fmt: skip
        cls.service = unite("SPAI", "service", unite("DRH", "direction"))
        cls.chef = fonction("CB", N.CHEF_BUREAU)

    def interim(self, debut, fin, agent=None, code=None) -> Interim:
        # One interim per post at a time: each row gets its own bureau.
        code = code or f"B{Interim.objects.count() + 1}"
        bureau = unite(code, "bureau", self.service)
        row = Interim(agent=agent or self.agent, unite=bureau, fonction=self.chef,
                      date_debut=debut, date_fin=fin)  # fmt: skip
        Interim._base_manager.bulk_create([row])
        return row

    def test_opens_each_lead_time_reached(self):
        loin = self.interim(self.DEBUT, jours(40))
        proche = self.interim(self.DEBUT, jours(20), agent=nouvel_agent("A/2"))
        tres_proche = self.interim(self.DEBUT, jours(5), agent=nouvel_agent("A/3"))
        moteur.calculer(J)
        self.assertEqual(self.alertes(), sorted([
            (proche.pk, 30, "ouverte"),
            (tres_proche.pk, 7, "ouverte"), (tres_proche.pk, 30, "ouverte"),
        ]))  # fmt: skip
        self.assertNotIn(loin.pk, [a[0] for a in self.alertes()])
        alerte = Alerte.objects.get(type=self.type, objet_id=proche.pk)
        self.assertEqual((alerte.agent_id, alerte.echeance), (proche.agent_id, jours(20)))

    def test_a_pending_interim_raises_nothing(self):
        valider(self.interim(self.DEBUT, jours(20)), StatutOperation.SOUMISE)
        moteur.calculer(J)
        self.assertEqual(self.alertes(), [])

    def test_a_corrected_end_moves_the_alert(self):
        row = self.interim(self.DEBUT, jours(20))
        moteur.calculer(J)
        Interim._base_manager.filter(pk=row.pk).update(date_fin=jours(60))
        moteur.calculer(J)
        self.assertEqual(self.alertes(), [(row.pk, 30, "resolue")])

    def test_an_exited_agent_gets_none(self):
        row = self.interim(self.DEBUT, jours(20))
        moteur.calculer(J)
        self.sortie(jours(10))
        moteur.calculer(J)
        self.assertEqual(self.alertes(), [(row.pk, 30, "resolue")])

    def test_the_label(self):
        row = self.interim(date(2026, 12, 1), date(2026, 12, 31), code="BPAI")
        self.assertEqual(libelle_interim(row),
                         "Intérim Fonction CB · BPAI du 01/12/2026 au 31/12/2026")  # fmt: skip

    def test_the_query_count_does_not_grow_with_the_agents(self):
        def creer(agent, i):
            self.interim(self.DEBUT, jours(3 + i % 10), agent=agent)

        self.assertEqual(self.compter(10, creer), self.compter(200, creer))


def ne_le(echeance: date, age: int = 65) -> date:
    """The birth date whose `age`-th birthday falls the day after `echeance`."""
    lendemain = echeance + timedelta(days=1)
    return lendemain.replace(year=lendemain.year - age)


class RetraiteTests(Base):
    code = RETRAITE

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        Agent._base_manager.filter(pk=cls.agent.pk).update(date_naissance=date(1990, 1, 1))
        D2000 = date(2000, 1, 1)
        Parametre.objects.create(cle=Cle.AGE_RETRAITE, valeur=65, date_ouverture=D2000)
        Parametre.objects.create(cle=Cle.DUREE_CARRIERE, valeur=30, date_ouverture=D2000)
        cls.dispo_sans = TypeSuspension.objects.create(
            code="DISPO2", nom="Mise en disponibilité", evenement="disponibilite",
            type_document=cls.dispo.type_document, compte_anciennete=False,
            date_ouverture=date(2000, 1, 1),
        )  # fmt: skip

    def test_opens_each_lead_time_reached_for_the_age(self):
        loin = nouvel_agent("R/1", ne_le(jours(400)))
        an = nouvel_agent("R/2", ne_le(jours(200)))
        proche = nouvel_agent("R/3", ne_le(jours(60)))
        moteur.calculer(J)
        self.assertEqual(self.alertes(), sorted([
            (an.pk, 365, "ouverte"),
            (proche.pk, 90, "ouverte"), (proche.pk, 180, "ouverte"), (proche.pk, 365, "ouverte"),
        ]))  # fmt: skip
        self.assertNotIn(loin.pk, [a[0] for a in self.alertes()])
        alerte = Alerte.objects.get(type=self.type, objet_id=an.pk)
        self.assertEqual((alerte.agent, alerte.objet, alerte.echeance), (an, an, jours(200)))

    def test_the_career_date_wins_when_earlier(self):
        row = nouvel_agent("R/1", date(1970, 5, 5))
        debut = (jours(101)).replace(year=jours(101).year - 30)
        self.contrat(self.cdi, debut, agent=row)
        moteur.calculer(J)
        alerte = Alerte.objects.get(type=self.type, objet_id=row.pk, delai_jours=180)
        self.assertEqual(alerte.echeance, jours(100))
        self.assertEqual(libelle_retraite(row, alerte.echeance), "Retraite : 30 ans de carrière")

    def test_a_suspension_not_counted_moves_the_date(self):
        row = nouvel_agent("R/1", date(1970, 5, 5))
        debut = (jours(101)).replace(year=jours(101).year - 30)
        self.contrat(self.cdi, debut, agent=row)
        moteur.calculer(J)
        periode = Suspension(agent=row, type_suspension=self.dispo_sans,
                             date_debut=date(2020, 1, 1), date_fin=date(2020, 1, 10))  # fmt: skip
        Suspension._base_manager.bulk_create([periode])
        self.reprise(periode, date(2020, 1, 11))
        moteur.calculer(J)
        self.assertEqual(self.alertes(objet_id=row.pk), [
            (row.pk, 180, "ouverte"), (row.pk, 180, "resolue"),
            (row.pk, 365, "ouverte"), (row.pk, 365, "resolue"),
        ])  # fmt: skip
        nouvelle = Alerte.objects.get(type=self.type, objet_id=row.pk, etat="ouverte",
                                      delai_jours=365)  # fmt: skip
        self.assertEqual(nouvelle.echeance, jours(110))

    def test_past_its_day_an_open_alert_is_past_due(self):
        row = nouvel_agent("R/1", ne_le(jours(10)))
        moteur.calculer(J)
        moteur.calculer(jours(11))
        self.assertEqual({a[2] for a in self.alertes(objet_id=row.pk)}, {"echue"})

    def test_an_exit_on_or_before_the_day_settles_it(self):
        row = nouvel_agent("R/1", ne_le(jours(60)))
        moteur.calculer(J)
        self.sortie(jours(60), agent=row)
        moteur.calculer(J)
        self.assertEqual({a[2] for a in self.alertes(objet_id=row.pk)}, {"resolue"})

    def test_an_agent_already_out_of_service_gets_none(self):
        row = nouvel_agent("R/1", ne_le(jours(60)))
        self.sortie(J - timedelta(days=1), agent=row)
        moteur.calculer(J)
        self.assertEqual(self.alertes(objet_id=row.pk), [])

    def test_without_a_parameter_nothing_and_a_warning(self):
        Parametre._base_manager.filter(cle=Cle.DUREE_CARRIERE)._raw_delete(
            Parametre._base_manager.db
        )
        nouvel_agent("R/1", ne_le(jours(60)))
        run = moteur.calculer(J)
        self.assertEqual(self.alertes(), [])
        cle = "« Durée de carrière avant la retraite »"
        attendu = SANS_SEUILS.format(erreur=f"Aucune valeur du paramètre {cle} au 03/12/2026.")
        self.assertIn(attendu, run.avertissements)

    def test_the_label_for_the_age(self):
        row = nouvel_agent("R/1", date(1962, 6, 22))
        self.assertEqual(
            libelle_retraite(row, date(2027, 6, 21)), "Retraite : limite d'âge, 65 ans"
        )

    def test_the_label_for_a_29_february_birth(self):
        row = nouvel_agent("R/1", date(1964, 2, 29))
        self.assertEqual(
            libelle_retraite(row, date(2029, 2, 28)), "Retraite : limite d'âge, 65 ans"
        )

    def test_the_query_count_does_not_grow_with_the_agents(self):
        def creer(agent, i):
            Agent._base_manager.filter(pk=agent.pk).update(date_naissance=ne_le(jours(30 + i % 10)))
            self.contrat(self.cdi, date(2010, 1, 1), agent=agent)

        self.assertEqual(self.compter(10, creer), self.compter(200, creer))
