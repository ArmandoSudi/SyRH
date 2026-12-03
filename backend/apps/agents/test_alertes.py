"""The child-reaching-the-age-limit alert kind. See specs/2026-12-03-alert-engine (D7, D16)."""

from datetime import date, timedelta

from django.db import connection, transaction
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from apps.alertes import moteur
from apps.alertes.defauts import lier_groupes_par_defaut
from apps.alertes.models import Alerte
from apps.audit.models import EntreeAudit
from apps.referentiels.models import MotifSortie, TypeAlerte, TypeDocument
from apps.validations.models import StatutOperation

from .alertes import ENFANT_LIMITE_AGE, SANS_LIMITE
from .dependants import echeances_enfants
from .models import Agent, Enfant, FinDependance, Sortie
from .test_conjoint import agent
from .test_enfant import enfant, limite_age
from .test_fin_dependance import fin, valider

J = date(2026, 12, 3)
M = FinDependance.Motif


def ne_pour(jours: int) -> date:
    """The birth date of a child reaching 25 in `jours` days from J."""
    return date(2001, 12, 3) + timedelta(days=jours)


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        limite_age()
        cls.type = TypeAlerte.objects.get(code=ENFANT_LIMITE_AGE)
        cls.parent = agent("A/1")

    def child(self, jours, parent=None, **values):
        # Entered before the workflow, so validated; saved without the age check, which
        # reads today's date.
        row = enfant(parent or self.parent, date_naissance=ne_pour(jours), **values)
        Enfant._base_manager.bulk_create([row])
        return row

    def alertes(self, **filtre):
        return sorted((a.objet_id, a.delai_jours, a.etat) for a in Alerte.objects.filter(**filtre))


class TypeTests(Base):
    def test_the_migration_creates_the_type(self):
        self.assertEqual((self.type.nom, self.type.delais_jours, self.type.actif),
                         ("Enfant atteignant la limite d'âge", [90, 30], True))  # fmt: skip
        self.assertEqual(sorted(self.type.groupes.values_list("name", flat=True)), [
            "Administration du personnel",
            "Chef de service — Administration du personnel",
            "Direction RH",
        ])  # fmt: skip

    def test_default_groups_are_linked_after_migrate_with_an_audit_entry(self):
        entries = self.audit_groupes()

        self.assertEqual(entries.count(), 1)
        self.assertIsNone(entries.get().auteur)

    def test_linking_again_writes_nothing(self):
        lier_groupes_par_defaut()

        self.assertEqual(self.audit_groupes().count(), 1)

    def test_groups_an_administrator_removed_stay_removed(self):
        self.type.set_groupes([])

        lier_groupes_par_defaut()

        self.assertFalse(self.type.groupes.exists())

    def audit_groupes(self):
        return EntreeAudit.objects.filter(
            table__model="typealerte",
            objet_id=self.type.pk,
            changements__contains=[{"champ": "groupes"}],
        )


class KindTests(Base):
    def test_children_at_100_60_20_days_and_past_the_limit(self):
        far, mid, near, past = self.child(100), self.child(60), self.child(20), self.child(-5)
        moteur.calculer(J)
        self.assertEqual(self.alertes(), [
            (mid.pk, 90, "ouverte"), (near.pk, 30, "ouverte"), (near.pk, 90, "ouverte"),
        ])  # fmt: skip
        alerte = Alerte.objects.get(objet_id=mid.pk)
        self.assertEqual((alerte.agent, alerte.objet, alerte.echeance),
                         (self.parent, mid, J + timedelta(days=60)))  # fmt: skip
        self.assertNotIn(far.pk, [a[0] for a in self.alertes()])
        self.assertNotIn(past.pk, [a[0] for a in self.alertes()])

    def test_the_alert_stays_open_on_the_birthday_then_is_past_due(self):
        near = self.child(20)
        moteur.calculer(J)
        moteur.calculer(J + timedelta(days=20))  # the 25th birthday
        self.assertEqual({a[2] for a in self.alertes(objet_id=near.pk)}, {"ouverte"})
        moteur.calculer(J + timedelta(days=21))
        self.assertEqual({a[2] for a in self.alertes(objet_id=near.pk)}, {"echue"})

    def test_a_validated_end_resolves_a_pending_one_does_not(self):
        a, b = self.child(60), self.child(60, prenom="Paul")
        moteur.calculer(J)
        validated, pending = fin(a, M.MARIAGE_ENFANT, J), fin(b, M.MARIAGE_ENFANT, J)
        validated.save()
        pending.save()
        valider(validated)
        valider(pending, StatutOperation.SOUMISE)
        moteur.calculer(J)
        self.assertEqual(self.alertes(), [(a.pk, 90, "resolue"), (b.pk, 90, "ouverte")])

    def test_a_corrected_birth_date_moves_the_alert(self):
        row = self.child(60)
        moteur.calculer(J)
        Enfant._base_manager.filter(pk=row.pk).update(date_naissance=ne_pour(20))
        moteur.calculer(J)
        self.assertEqual(self.alertes(), [
            (row.pk, 30, "ouverte"), (row.pk, 90, "ouverte"), (row.pk, 90, "resolue"),
        ])  # fmt: skip

    def test_an_exited_parent_s_child_has_no_alert(self):
        other = agent("A/2")
        self.child(60, parent=other, prenom="Paul")
        dec = TypeDocument.objects.create(code="DEC", nom="Décision", date_ouverture=date(2000, 1,
                                          1))  # fmt: skip
        motif = MotifSortie.objects.create(code="DEM", nom="Démission", type_document=dec,
                                           date_ouverture=date(2000, 1, 1))  # fmt: skip
        Sortie._base_manager.bulk_create(
            [Sortie(agent=other, motif=motif, date_sortie=J - timedelta(days=10))]
        )
        moteur.calculer(J)
        self.assertFalse(Alerte.objects.filter(agent=other).exists())

    def test_without_the_parameter_nothing_and_a_warning(self):
        from apps.referentiels.models import Parametre

        Parametre._base_manager.all()._raw_delete(Parametre._base_manager.db)
        self.child(20)
        run = moteur.calculer(J)
        self.assertFalse(Alerte.objects.exists())
        self.assertEqual(run.avertissements, [SANS_LIMITE.format(jour="03/12/2026")])

    def test_the_dashboard_list_still_leaves_out_the_birthday(self):
        today, soon = self.child(0), self.child(10, prenom="Paul")
        self.assertEqual([row for row, _ in echeances_enfants(J, 30)], [soon])
        self.assertNotIn(today, [row for row, _ in echeances_enfants(J, 30)])


class QueryCountTests(Base):
    def count(self, n: int) -> int:
        with transaction.atomic():
            result = self.measure(n)
            transaction.set_rollback(True)
        return result

    def measure(self, n: int) -> int:
        parents = Agent.objects.bulk_create(
            Agent(matricule=f"Q/{n}/{i}", nom="Q", sexe="M", date_naissance=date(1975, 1, 1),
                  lieu_naissance="K") for i in range(n)
        )  # fmt: skip
        Enfant._base_manager.bulk_create(
            enfant(p, date_naissance=ne_pour(25 + i % 10)) for i, p in enumerate(parents)
        )
        moteur.calculer(J)
        with CaptureQueriesContext(connection) as context:
            moteur.calculer(J + timedelta(days=1))
        return len(context.captured_queries)

    def test_the_query_count_does_not_grow_with_the_children(self):
        self.assertEqual(self.count(10), self.count(200))
