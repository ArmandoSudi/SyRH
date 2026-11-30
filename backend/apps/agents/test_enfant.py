"""An agent's child. See specs/2026-11-27-children (D1 to D5)."""

from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from apps.audit.models import EntreeAudit
from apps.referentiels.models import Cle, Parametre

from .models import (
    BIRTH_FUTURE,
    ENFANT_AGE_LIMITE,
    ENFANT_AGENT_FIXED,
    ENFANT_AVANT_AGENT,
    ENFANT_DOUBLON,
    ENFANT_NEVER_DELETED,
    Enfant,
)
from .test_access import member
from .test_affectations import errors_of
from .test_conjoint import agent


def enfant(agent_, **values):
    data = {
        "nom": " Mbuyi ", "postnom": "Kanku", "prenom": "Grâce", "sexe": "F",
        "lieu_naissance": "Kinshasa", "date_naissance": date(2012, 3, 4), **values,
    }  # fmt: skip
    return Enfant(agent=agent_, **data)


def limite_age(valeur=25):
    return Parametre.objects.create(
        cle=Cle.AGE_LIMITE_ENFANT, valeur=valeur, date_ouverture=date(2000, 1, 1)
    )


class EnfantTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.homme = agent("A/1")
        cls.femme = agent("A/2", sexe="F")
        cls.user = member("personnel", "Administration du personnel")

    def test_saved_with_its_label_and_audited(self):
        row = enfant(self.homme, cree_par=self.user)
        row.save()
        self.assertEqual(row.nom, "Mbuyi")
        self.assertEqual(str(row), "Mbuyi Kanku Grâce, enfant de A/1")
        self.assertEqual(row.evenement, "naissance")
        self.assertEqual(row.date_evenement, date(2012, 3, 4))
        entry = EntreeAudit.objects.get(table__model="enfant", objet_id=row.pk)
        self.assertEqual((entry.auteur, entry.module), (self.user, "agents"))

    def test_for_a_female_agent_too_and_without_maximum(self):
        for i in range(8):
            enfant(self.femme, prenom=f"Enfant {i}").save()
        self.assertEqual(self.femme.enfants.count(), 8)

    def test_recorded_once_whatever_the_parent(self):
        enfant(self.homme).save()
        message = ENFANT_DOUBLON.format(matricule="A/1")
        self.assertEqual(errors_of(enfant(self.homme).save), {"nom": [message]})
        same = enfant(self.femme, nom="MBUYI", postnom=" kanku ", prenom="grâce")
        self.assertEqual(errors_of(same.save), {"nom": [message]})
        enfant(self.femme, date_naissance=date(2012, 3, 5)).save()  # another birth date

    def test_dates(self):
        demain = timezone.localdate() + timedelta(days=1)
        self.assertEqual(errors_of(enfant(self.homme, date_naissance=demain).save),
                         {"date_naissance": [BIRTH_FUTURE]})  # fmt: skip
        self.assertEqual(errors_of(enfant(self.homme, date_naissance=date(1979, 1, 1)).save),
                         {"date_naissance": [ENFANT_AVANT_AGENT]})  # fmt: skip
        with self.assertRaises(IntegrityError), transaction.atomic():
            Enfant._base_manager.bulk_create([enfant(self.homme, date_naissance=date(1899, 1, 1))])

    def test_age_limit(self):
        today = timezone.localdate()
        vingt_cinq = date(today.year - 25, today.month, 1)
        enfant(self.homme, prenom="Sans limite", date_naissance=vingt_cinq).save()
        limite_age(25)
        self.assertEqual(
            errors_of(enfant(self.homme, prenom="Trop âgé", date_naissance=vingt_cinq).save),
            {"date_naissance": [ENFANT_AGE_LIMITE.format(n=25)]},
        )
        enfant(self.homme, prenom="Plus jeune", date_naissance=date(today.year - 24, 1, 1)).save()

    def test_agent_fixed_and_never_deleted(self):
        row = enfant(self.homme)
        row.save()
        row.agent = agent("A/3")
        self.assertEqual(errors_of(row.save), {"agent": [ENFANT_AGENT_FIXED]})
        with self.assertRaisesMessage(PermissionError, ENFANT_NEVER_DELETED):
            Enfant.objects.get(pk=row.pk).delete()

    def test_full_clean_reports_the_rules(self):
        enfant(self.homme).save()
        with self.assertRaises(ValidationError) as caught:
            enfant(self.femme).full_clean()
        self.assertIn("nom", caught.exception.message_dict)
