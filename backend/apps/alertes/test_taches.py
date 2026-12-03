"""The background job stack (alert engine D1): tasks run at once in tests."""

from django.conf import settings
from django.tasks import TaskResultStatus, task
from django.test import SimpleTestCase


@task
def double(valeur: int) -> int:
    return valeur * 2


class TachesTests(SimpleTestCase):
    def test_tests_run_tasks_at_once(self):
        result = double.enqueue(21)

        self.assertEqual(result.status, TaskResultStatus.SUCCESSFUL)
        self.assertEqual(result.return_value, 42)

    def test_production_queues_in_postgresql(self):
        # Outside tests the backend is django-tasks-db; this run swaps it for ImmediateBackend.
        self.assertIn("django_tasks_db", settings.INSTALLED_APPS)
        self.assertEqual(
            settings.TASKS["default"]["BACKEND"],
            "django.tasks.backends.immediate.ImmediateBackend",
        )
