"""The alert engine. See specs/2026-12-03-alert-engine (D3, D8 to D13, D15)."""

from datetime import date, timedelta
from io import StringIO

from django.core.management import CommandError, call_command
from django.db import connection, connections
from django.test import TestCase, TransactionTestCase
from django.test.utils import CaptureQueriesContext

from apps.agents.models import Agent
from apps.referentiels.models import TypeAlerte

from . import moteur, registre
from .models import Alerte, EtatExecution, ExecutionAlertes
from .tasks import calculer_alertes

J = date(2026, 12, 3)
CODE = "TEST"


def agent(n: int) -> Agent:
    return Agent.objects.create(matricule=f"T/{n}", nom=f"Agent {n}", sexe="M",
                                date_naissance=date(1980, 1, 1), lieu_naissance="K")  # fmt: skip


class Calcul:
    """A test calculator: returns the deadlines it is given, or raises."""

    def __init__(self):
        self.echeances: list[registre.Echeance] = []
        self.erreur: Exception | None = None
        self.avertissement: str | None = None

    def __call__(self, contexte):
        if self.erreur:
            raise self.erreur
        if self.avertissement:
            contexte.avertir(self.avertissement)
        return list(self.echeances)

    def mettre(self, *couples):
        """(agent, days from J) pairs: each agent's deadline, the agent being the object."""
        self.echeances = [registre.Echeance(a.pk, a, J + timedelta(days=d)) for a, d in couples]


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        # Only the test type: the migrated kinds stay out of these runs.
        for type_ in TypeAlerte.objects.all():
            type_.actif = False
            type_.save()
        cls.type = TypeAlerte.objects.create(code=CODE, nom="Échéance de test",
                                             delais_jours=[90, 30])  # fmt: skip
        cls.a, cls.b = agent(1), agent(2)

    def setUp(self):
        self.calcul = Calcul()
        contexte = registre.temporaire(CODE, self.calcul)
        contexte.__enter__()
        self.addCleanup(contexte.__exit__, None, None, None)

    def lignes(self, **filtre):
        return sorted(
            (a.agent_id, a.echeance, a.delai_jours, a.etat) for a in Alerte.objects.filter(**filtre)
        )


class OpeningTests(Base):
    def test_a_deadline_at_60_days_opens_the_90_day_alert_only(self):
        self.calcul.mettre((self.a, 60))
        execution = moteur.calculer(J)
        self.assertEqual(self.lignes(), [(self.a.pk, J + timedelta(60), 90, "ouverte")])
        alerte = Alerte.objects.get()
        self.assertEqual((alerte.ouverte_le, alerte.execution_ouverture), (J, execution))
        self.assertEqual(alerte.objet, self.a)
        self.assertEqual(execution.etat, EtatExecution.REUSSIE)
        self.assertEqual(execution.bilan[CODE], {"ouvertes": 1, "echues": 0, "resolues": 0})

    def test_crossing_the_second_lead_time_adds_its_alert(self):
        self.calcul.mettre((self.a, 60))
        moteur.calculer(J)
        moteur.calculer(J + timedelta(days=30))  # 30 days left now
        self.assertEqual([r[2:] for r in self.lignes()], [(30, "ouverte"), (90, "ouverte")])

    def test_a_deadline_first_seen_inside_both_lead_times_opens_both(self):
        self.calcul.mettre((self.a, 20))
        moteur.calculer(J)
        self.assertEqual([r[2] for r in self.lignes()], [30, 90])

    def test_due_today_is_open_beyond_the_horizon_or_past_is_ignored(self):
        self.calcul.mettre((self.a, 0), (self.b, 91))
        moteur.calculer(J)
        self.assertEqual([r[0] for r in self.lignes()], [self.a.pk, self.a.pk])
        self.calcul.mettre((self.b, -1))
        moteur.calculer(J)
        self.assertFalse(Alerte.objects.filter(agent=self.b).exists())


class IdempotenceTests(Base):
    def test_a_second_run_the_same_day_changes_nothing(self):
        self.calcul.mettre((self.a, 20), (self.b, 80))
        moteur.calculer(J)
        before = list(Alerte.objects.values())
        second = moteur.calculer(J)
        self.assertEqual(list(Alerte.objects.values()), before)
        self.assertEqual(second.totaux, {"ouvertes": 0, "echues": 0, "resolues": 0})


class LifecycleTests(Base):
    def test_past_its_due_date_an_alert_is_past_due(self):
        self.calcul.mettre((self.a, 10))
        moteur.calculer(J)
        later = moteur.calculer(J + timedelta(days=11))
        self.assertEqual({r[3] for r in self.lignes()}, {"echue"})
        self.assertEqual(set(Alerte.objects.values_list("fermee_le", flat=True)),
                         {J + timedelta(days=11)})  # fmt: skip
        self.assertEqual(later.bilan[CODE]["echues"], 2)

    def test_a_vanished_deadline_is_resolved_and_kept(self):
        self.calcul.mettre((self.a, 60), (self.b, 60))
        moteur.calculer(J)
        self.calcul.mettre((self.b, 60))
        run = moteur.calculer(J + timedelta(days=1))
        resolue = Alerte.objects.get(agent=self.a)
        self.assertEqual((resolue.etat, resolue.fermee_le), ("resolue", J + timedelta(days=1)))
        self.assertEqual(resolue.execution_fermeture, run)
        self.assertEqual(Alerte.objects.get(agent=self.b).etat, "ouverte")

    def test_a_moved_deadline_resolves_the_old_rows_and_opens_new_ones(self):
        self.calcul.mettre((self.a, 60))
        moteur.calculer(J)
        self.calcul.mettre((self.a, 20))
        moteur.calculer(J)
        self.assertEqual(self.lignes(), [
            (self.a.pk, J + timedelta(20), 30, "ouverte"),
            (self.a.pk, J + timedelta(20), 90, "ouverte"),
            (self.a.pk, J + timedelta(60), 90, "resolue"),
        ])  # fmt: skip

    def test_a_deadline_coming_back_after_its_resolution_reopens(self):
        self.calcul.mettre((self.a, 60))
        moteur.calculer(J)
        self.calcul.mettre()
        moteur.calculer(J)
        self.calcul.mettre((self.a, 60))
        moteur.calculer(J)
        self.assertEqual([r[3] for r in self.lignes()], ["ouverte", "resolue"])

    def test_deactivating_a_type_resolves_its_alerts(self):
        self.calcul.mettre((self.a, 60))
        moteur.calculer(J)
        self.type.actif = False
        self.type.save()
        moteur.calculer(J)
        self.assertEqual([r[3] for r in self.lignes()], ["resolue"])

    def test_a_type_without_calculator_is_warned_about_and_resolved(self):
        self.calcul.mettre((self.a, 60))
        moteur.calculer(J)
        self.type.code = "SANS_CALCUL"
        self.type.save()
        run = moteur.calculer(J)
        self.assertEqual([r[3] for r in self.lignes()], ["resolue"])
        self.assertEqual(run.avertissements, [moteur.SANS_CALCUL.format(
            nom="Échéance de test", code="SANS_CALCUL")])  # fmt: skip

    def test_calculator_warnings_reach_the_journal(self):
        self.calcul.avertissement = "Paramètre manquant."
        self.assertEqual(moteur.calculer(J).avertissements, ["Paramètre manquant."])

    def test_alerts_are_never_deleted(self):
        self.calcul.mettre((self.a, 60))
        execution = moteur.calculer(J)
        with self.assertRaises(RuntimeError):
            Alerte.objects.all().delete()
        with self.assertRaises(RuntimeError):
            Alerte.objects.get().delete()
        with self.assertRaises(RuntimeError):
            execution.delete()


class FailureTests(Base):
    def test_a_failure_rolls_back_is_journalled_and_the_next_run_succeeds(self):
        other = TypeAlerte.objects.create(code="AAA", nom="Autre", delais_jours=[10])
        with registre.temporaire("AAA", lambda contexte: [registre.Echeance(
                self.b.pk, self.b, J + timedelta(days=5))]):  # fmt: skip
            self.calcul.erreur = ValueError("calcul impossible")
            with self.assertRaises(moteur.CalculEchoue) as caught:
                moteur.calculer(J)
            self.assertFalse(Alerte.objects.filter(type=other).exists())  # rolled back
            failed = caught.exception.execution
            failed.refresh_from_db()
            self.assertEqual(failed.etat, EtatExecution.ECHOUEE)
            self.assertIn("ValueError: calcul impossible", failed.erreur)
            self.assertIsNotNone(failed.fin)

            self.calcul.erreur = None
            self.assertEqual(moteur.calculer(J).etat, EtatExecution.REUSSIE)
            self.assertTrue(Alerte.objects.filter(type=other).exists())

    def test_the_command_reports_the_failure_in_french(self):
        self.calcul.erreur = ValueError("calcul impossible")
        with self.assertRaisesMessage(CommandError, "Le calcul des alertes a échoué"):
            call_command("calculer_alertes", "--jour", "2026-12-03", stdout=StringIO())


class QueryCountTests(Base):
    def run_with(self, n: int) -> int:
        agents = Agent.objects.bulk_create(
            Agent(matricule=f"Q/{n}/{i}", nom=f"Q {i}", sexe="F", date_naissance=date(1980, 1, 1),
                  lieu_naissance="K") for i in range(n)
        )  # fmt: skip
        self.calcul.mettre(*((a, 20 if i % 2 else 60) for i, a in enumerate(agents)))
        moteur.calculer(J)  # warms the content type cache
        self.calcul.mettre(*((a, 19) for a in agents))  # every deadline moves
        with CaptureQueriesContext(connection) as context:
            moteur.calculer(J)
        return len(context.captured_queries)

    def test_the_query_count_does_not_grow_with_the_deadlines(self):
        small = self.run_with(10)
        self.assertEqual(self.run_with(100), small)
        self.assertLessEqual(small, 12)


class TaskTests(Base):
    def test_the_task_runs_the_engine(self):
        self.calcul.mettre((self.a, 20))
        result = calculer_alertes.enqueue("2026-12-03")
        self.assertEqual(result.return_value["etat"], "reussie")
        self.assertEqual(result.return_value["ouvertes"], 2)
        self.assertEqual(ExecutionAlertes.objects.get().jour, J)

    def test_planifier_enqueues_the_task(self):
        out = StringIO()
        call_command("planifier_alertes", "--jour", "2026-12-03", stdout=out)
        self.assertIn("Calcul des alertes mis en file", out.getvalue())
        self.assertFalse(Alerte.objects.exists())  # no deadline given
        self.assertEqual(ExecutionAlertes.objects.get().etat, "reussie")


class LockTests(TransactionTestCase):
    """A run started while another holds the lock does nothing (D3)."""

    def test_a_second_concurrent_run_is_skipped(self):
        TypeAlerte.objects.create(code=CODE, nom="Test", delais_jours=[30])
        a = agent(1)
        autre = connections.create_connection("default")
        try:
            with autre.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_lock(%s)", [moteur.VERROU])
            with registre.temporaire(CODE, lambda c: [registre.Echeance(a.pk, a, J)]):
                run = moteur.calculer(J)
            self.assertEqual(run.etat, EtatExecution.IGNOREE)
            self.assertEqual(run.avertissements, [moteur.DEJA_EN_COURS])
            self.assertFalse(Alerte.objects.exists())
        finally:
            autre.close()
