"""An agent's wife. See specs/2026-11-27-wife (D1 to D4)."""

from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from apps.audit.models import EntreeAudit

from .models import (
    CONJOINT_AGENT_FIXED,
    CONJOINT_NEVER_DELETED,
    CONJOINT_UNIQUE,
    EPOUX_EXCLU,
    MARIAGE_FUTUR,
    Agent,
    Conjoint,
)
from .test_access import member
from .test_affectations import errors_of


def agent(matricule, sexe="M", naissance=date(1980, 1, 1)):
    return Agent.objects.create(matricule=matricule, nom="Agent", sexe=sexe,
                                date_naissance=naissance, lieu_naissance="Kinshasa")  # fmt: skip


def epouse(agent_, **values):
    data = {
        "nom": " Mbuyi ", "postnom": "Kanku", "prenom": "Ruth", "lieu_naissance": "Kananga",
        "date_naissance": date(1985, 5, 2), "date_mariage": date(2010, 8, 14), **values,
    }  # fmt: skip
    return Conjoint(agent=agent_, **data)


class ConjointTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.homme = agent("A/1")
        cls.femme = agent("A/2", sexe="F")
        cls.user = member("personnel", "Administration du personnel")

    def test_saved_with_her_label_and_audited(self):
        row = epouse(self.homme, cree_par=self.user)
        row.save()
        self.assertEqual(row.nom, "Mbuyi")
        self.assertEqual(str(row), "Mbuyi Kanku Ruth, épouse de A/1")
        self.assertEqual(row.evenement, "mariage")
        self.assertEqual(row.date_evenement, date(2010, 8, 14))
        entry = EntreeAudit.objects.get(table__model="conjoint", objet_id=row.pk)
        self.assertEqual((entry.auteur, entry.module), (self.user, "agents"))

    def test_never_for_a_female_agent(self):
        self.assertEqual(errors_of(epouse(self.femme).save), {"agent": [EPOUX_EXCLU]})

    def test_one_wife_per_agent(self):
        epouse(self.homme).save()
        self.assertEqual(errors_of(epouse(self.homme, nom="Autre").save),
                         {"agent": [CONJOINT_UNIQUE]})  # fmt: skip
        with self.assertRaises(IntegrityError), transaction.atomic():
            Conjoint._base_manager.bulk_create([epouse(self.homme, nom="Autre")])

    def test_dates(self):
        demain = timezone.localdate() + timedelta(days=1)
        self.assertEqual(errors_of(epouse(self.homme, date_mariage=demain).save),
                         {"date_mariage": [MARIAGE_FUTUR]})  # fmt: skip
        errors = errors_of(
            epouse(self.homme, date_naissance=demain, date_mariage=date(2010, 1, 1)).save
        )
        self.assertIn("date_naissance", errors)
        self.assertIn("date_mariage", errors)
        self.assertIn("l'épouse", errors_of(
            epouse(self.homme, date_naissance=date(2000, 1, 1), date_mariage=date(1999, 1, 1)).save
        )["date_mariage"][0])  # fmt: skip
        self.assertIn("l'agent", errors_of(
            epouse(self.homme, date_naissance=date(1970, 1, 1), date_mariage=date(1975, 1, 1)).save
        )["date_mariage"][0])  # fmt: skip

    def test_marriage_before_her_birth_refused_by_the_database(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Conjoint._base_manager.bulk_create(
                [epouse(self.homme, date_naissance=date(2000, 1, 1), date_mariage=date(1999, 1, 1))]
            )

    def test_agent_fixed_and_never_deleted(self):
        row = epouse(self.homme)
        row.save()
        row.agent = agent("A/3")
        self.assertEqual(errors_of(row.save), {"agent": [CONJOINT_AGENT_FIXED]})
        with self.assertRaisesMessage(PermissionError, CONJOINT_NEVER_DELETED):
            Conjoint.objects.get(pk=row.pk).delete()

    def test_full_clean_reports_the_rules(self):
        with self.assertRaises(ValidationError) as caught:
            epouse(self.femme).full_clean()
        self.assertEqual(caught.exception.message_dict["agent"], [EPOUX_EXCLU])
