"""Going live. The criteria A are those of specs/2026-12-28-production/validation.md."""

from io import StringIO
from unittest import mock

from django.conf import settings
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.referentiels.test_access import member

from .production import manques

# As nginx passes them.
BACKEND = "apps.core.messagerie.Backend"
HTTPS = {
    "HTTP_HOST": "testserver", "HTTP_X_FORWARDED_PROTO": "https",
    "HTTP_ORIGIN": "https://testserver",
}  # fmt: skip
PRET = {
    "SYRH_ENVIRONNEMENT": "production", "SECURE_COOKIES": True,
    "SYRH_DOUBLE_AUTHENTIFICATION": True,
    "SYRH_URL": "https://syrh.example", "SESSION_COOKIE_SECURE": True, "CSRF_COOKIE_SECURE": True,
    "SECRET_KEY": "k9$2mfa@7q" * 6 + "zxcvbnmasdfghjkl", "ALLOWED_HOSTS": ["syrh.example"],
    "SILENCED_SYSTEM_CHECKS": ["security.W004", "security.W008"],
}  # fmt: skip


class ProductionTests(TestCase):
    @override_settings(
        SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO", "https"), CSRF_COOKIE_SECURE=True
    )
    def test_the_sign_in_behind_https(self):  # A1
        user = member("agent", "Formation")
        user.set_password("Kinshasa-2026-rh")
        user.save()
        client = APIClient(enforce_csrf_checks=True)
        client.get("/api/auth/csrf/", **HTTPS)
        cookie = client.cookies["csrftoken"]
        self.assertTrue(cookie["secure"])
        acces = {"username": "agent", "password": "Kinshasa-2026-rh"}
        for entetes, statut in ((HTTPS, 200), (HTTPS | {"HTTP_X_FORWARDED_PROTO": "http"}, 403)):
            reponse = client.post("/api/auth/login/", acces, format="json",
                                  HTTP_X_CSRFTOKEN=cookie.value, **entetes)  # fmt: skip
            self.assertEqual(reponse.status_code, statut, reponse.content)

    def test_the_environment(self):  # A3
        with override_settings(SYRH_ENVIRONNEMENT="formation"):
            self.assertEqual(self.client.get("/api/health/").json()["environnement"], "formation")

    def test_what_is_missing(self):  # A4
        member("demo.social", "Social")
        with override_settings(SYRH_URL="http://ici", SECURE_COOKIES=False):
            with self.assertRaises(CommandError) as levee:
                call_command("verifier_production")
        for attendu in ("https", "double authentification est désactivée", "1 compte(s) de démo",
                        "deux administrateurs", "Sauvegardes :", "messagerie"):  # fmt: skip
            self.assertIn(attendu, str(levee.exception))

    @override_settings(**PRET)
    def test_ready(self):  # A4
        for nom in ("un", "deux"):
            user = member(nom, "Administrateur système")
            user.double_depuis, user.email = timezone.now(), f"{nom}@syrh.example"
            user.save()
        with (
            mock.patch("apps.core.sauvegarde.problemes", return_value=[]),
            mock.patch("apps.core.messagerie.source", return_value="syrh"),
            # The tests write their emails in memory.
            self.settings(MAILERS=settings.MAILERS | {"default": {"BACKEND": BACKEND}}),
        ):
            self.assertEqual(manques(), [])
            sortie = StringIO()
            call_command("verifier_production", stdout=sortie)
        self.assertIn("prêt", sortie.getvalue())
