"""A user's agent. See specs/2026-11-26-validation-workflow (D2)."""

from datetime import date

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.agents.models import Agent


class UserAgentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.agent = Agent.objects.create(
            matricule="AR/0001/26",
            nom="Mbala",
            sexe="F",
            date_naissance=date(1990, 1, 1),
            lieu_naissance="K",
        )

    def test_optional(self):
        user = get_user_model().objects.create_user("sans-agent")
        self.assertIsNone(user.agent)

    def test_one_agent_per_user_and_back(self):
        user = get_user_model().objects.create_user("mbala", agent=self.agent)
        self.assertEqual(self.agent.utilisateur, user)
        with self.assertRaises(IntegrityError), transaction.atomic():
            get_user_model().objects.create_user("autre", agent=self.agent)

    def test_set_in_the_user_admin(self):
        admin = get_user_model().objects.create_superuser("root", password="x")
        user = get_user_model().objects.create_user("mbala")
        self.client.force_login(admin)
        page = self.client.get(f"/admin/accounts/user/{user.pk}/change/")
        self.assertContains(page, "Circuit de validation")
        self.assertContains(page, 'name="agent"')
