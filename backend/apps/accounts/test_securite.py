"""The second factor, the lock and the inactivity. The criteria A are those of
specs/2026-12-28-hardening/validation.md."""

import base64
import time
from datetime import timedelta
from unittest import mock

from django.contrib.auth.models import Group
from django.core.management import CommandError, call_command
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import EntreeAudit

from . import securite
from .models import EchecConnexion, User
from .tests import PASSWORD, AuthTestCase
from .views import CODE_FAUX, ETAPE_EXPIREE, LOGIN_ERROR, VERROUILLE

ACTIF = override_settings(SYRH_DOUBLE_AUTHENTIFICATION=True)


def plus_tard(**delai):
    return mock.patch("django.utils.timezone.now", return_value=timezone.now() + timedelta(**delai))


class Base(AuthTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.user.groups.add(Group.objects.get(name="Rémunération"))

    def erreur(self, response) -> str:
        self.assertEqual(response.status_code, 400, response.content)
        return response.json()["non_field_errors"][0]

    def coder(self, client, code):
        return self.post(client, "auth-login-code", {"code": code})

    def code(self, secret, decalage=0):
        return securite.code_totp(secret, int(timezone.now().timestamp()) // 30 + decalage)

    def activer(self) -> str:
        client = self.new_client()
        secret = self.login(client).json()["secret"]
        self.assertEqual(self.coder(client, self.code(secret, -1)).status_code, 200)
        return secret

    def connecte(self, client) -> bool:
        return client.get(reverse("auth-me")).status_code == 200


@ACTIF
class DoubleTests(Base):
    def setUp(self):
        super().setUp()
        # A test must not begin in an interval and end in the next.
        horloge = mock.patch("django.utils.timezone.now", return_value=timezone.now())
        horloge.start()
        self.addCleanup(horloge.stop)

    def test_the_codes_of_the_standard(self):  # A1
        secret = base64.b32encode(b"12345678901234567890").decode()
        for instant, attendu in ((59, "287082"), (1111111109, "081804"), (20000000000, "353130")):
            self.assertEqual(securite.code_totp(secret, instant // 30), attendu)

    def test_the_set_up_then_the_code(self):  # A2
        reponse = self.login(self.client)
        self.assertEqual(reponse.json()["etape"], "activation")
        self.assertGreater(len(reponse.json()["qr"]["trace"]), 1000)
        self.assertFalse(self.connecte(self.client))
        secret = reponse.json()["secret"]
        lu = self.coder(self.client, f"{self.code(secret)[:3]} {self.code(secret)[3:]}")
        self.assertEqual((lu.status_code, lu.json()["username"]), (200, "mkabila"))
        self.assertTrue(self.connecte(self.client))
        autre = self.new_client()
        self.assertEqual(self.login(autre).json(), {"etape": "code"})
        self.assertFalse(self.connecte(autre))
        self.assertEqual(self.coder(autre, self.code(secret, 1)).status_code, 200)
        self.assertTrue(self.connecte(autre))

    def test_who_needs_it(self):  # A2
        for groupe, attendu in (("Direction RH", True), ("Chef de service — Social", True),
                                ("Administrateur système", True), ("Formation", False),
                                ("Gestion de carrière", False), ("Auditeur", False)):  # fmt: skip
            user = User.objects.create_user(f"u{len(groupe)}")
            user.groups.add(Group.objects.get(name=groupe))
            self.assertEqual(securite.double_requise(user), attendu, groupe)
        with override_settings(SYRH_DOUBLE_AUTHENTIFICATION=False):
            self.assertFalse(securite.double_requise(self.user))

    def test_the_codes_refused(self):  # A3
        secret = self.activer()  # with the code of the interval before
        self.login(self.client)
        for mauvais in (self.code(secret, -1), self.code(secret, -3), "é12345",
                        self.code(securite.nouveau_secret())):  # fmt: skip
            self.assertEqual(self.erreur(self.coder(self.client, mauvais)), CODE_FAUX)
        self.assertEqual(self.coder(self.client, self.code(secret)).status_code, 200)
        autre = self.new_client()
        self.login(autre)
        self.assertEqual(self.erreur(self.coder(autre, self.code(secret))), CODE_FAUX)

    def test_the_step_ends(self):  # D3
        client = self.new_client()
        self.assertEqual(self.erreur(self.coder(client, "000000")), ETAPE_EXPIREE)
        secret = self.activer()
        self.login(client)
        with mock.patch("apps.accounts.views.time.time", return_value=time.time() + 601):
            reponse = self.coder(client, self.code(secret))
        self.assertEqual((self.erreur(reponse), reponse.json()["etape"]),
                         (ETAPE_EXPIREE, "identifiants"))  # fmt: skip
        self.login(client)
        self.user.refresh_from_db()
        self.user.set_password("Autre-mot-2026-x")
        self.user.save()
        self.assertEqual(self.erreur(self.coder(client, self.code(secret))), ETAPE_EXPIREE)

    def test_the_reset(self):  # A4, A9
        secret = self.activer()
        call_command("reinitialiser_double_authentification", "mkabila", verbosity=0,
                     stdout=mock.Mock())  # fmt: skip
        self.assertEqual(self.login(self.new_client()).json()["etape"], "activation")
        with self.assertRaises(CommandError):
            call_command("reinitialiser_double_authentification", "inconnu")
        self.activer()
        chef = User.objects.create_superuser("chef", password=PASSWORD)
        self.client.force_login(chef)
        self.agir("reinitialiser_double")
        self.user.refresh_from_db()
        self.assertEqual((self.user.double_secret, self.user.double_depuis), ("", None))
        entree = EntreeAudit.objects.latest("pk")
        self.assertEqual((entree.auteur, entree.objet_id), (chef, self.user.pk))
        self.assertNotIn(secret, str(list(EntreeAudit.objects.values_list("changements"))))
        self.assertIn("••••", str(entree.changements))

    def agir(self, action):
        page = reverse("admin:accounts_user_changelist")
        client = self.client_class()
        client.force_login(User.objects.get(username="chef"))
        reponse = client.post(page, {"action": action, "_selected_action": [self.user.pk]})
        self.assertEqual(reponse.status_code, 302)

    def test_a_code_does_not_escape_the_lock(self):  # A5
        secret = self.activer()
        for n in range(4):
            self.login(self.client)
            self.assertEqual(self.erreur(self.coder(self.client, "000000")), CODE_FAUX, n)
        self.login(self.client)
        self.assertEqual(self.erreur(self.coder(self.client, "000000")), VERROUILLE)
        self.assertEqual(self.erreur(self.coder(self.client, self.code(secret))), VERROUILLE)
        self.assertEqual(self.erreur(self.login(self.client)), VERROUILLE)


class VerrouTests(Base):
    def test_the_fifth_failure(self):  # A5, A6, A9
        for nom in ("mkabila", "inconnu"):
            reponses = [self.erreur(self.login(self.client, nom, "x")) for _ in range(6)]
            self.assertEqual(reponses, [LOGIN_ERROR] * 4 + [VERROUILLE] * 2, nom)
        self.assertEqual(self.erreur(self.login(self.client, "MKABILA ")), VERROUILLE)
        entree = EntreeAudit.objects.filter(changements__0__champ="verrouillage").get()
        self.assertEqual(entree.objet_id, self.user.pk)
        with plus_tard(minutes=16):
            self.assertEqual(self.login(self.client).status_code, 200)
        self.assertFalse(EchecConnexion.objects.filter(identifiant="mkabila").exists())

    def test_a_success_forgets_the_failures(self):
        for _ in range(3):
            for _ in range(4):
                self.login(self.client, password="x")
            self.assertEqual(self.login(self.client).status_code, 200)

    def test_the_administrator_unlocks(self):
        User.objects.create_superuser("chef", password=PASSWORD)
        for _ in range(5):
            self.login(self.client, password="x")
        DoubleTests.agir(self, "deverrouiller")
        self.assertEqual(self.login(self.new_client()).status_code, 200)


class SessionTests(Base):
    def test_the_inactivity(self):  # A8
        self.login(self.client)
        self.assertTrue(self.connecte(self.client))
        debut = time.time()

        def a(minutes):
            with mock.patch("apps.accounts.middleware.time.time",
                            return_value=debut + minutes * 60):  # fmt: skip
                return self.connecte(self.client)

        self.assertEqual([a(29), a(58), a(90)], [True, True, False])
        self.login(self.client)
        self.connecte(self.client)
        self.assertTrue(all(a(m) for m in range(20, 720, 20)))
        self.assertFalse(a(721))

    def test_django_admin_has_one_door(self):  # A7
        client = self.client_class()
        chef = User.objects.create_superuser("chef", password=PASSWORD)
        page = "/admin/accounts/user/"
        reponse = client.post(f"/admin/login/?next={page}",
                              {"username": "chef", "password": PASSWORD})  # fmt: skip
        self.assertRedirects(reponse, "/connexion?redirect=%2Fadmin%2Faccounts%2Fuser%2F",
                             fetch_redirect_response=False)  # fmt: skip
        self.assertNotIn("_auth_user_id", client.session)
        client.force_login(chef)
        for suite, attendu in ((page, page), ("//ailleurs.example/", "/admin/")):
            self.assertRedirects(client.get("/admin/login/", {"next": suite}), attendu,
                                 fetch_redirect_response=False)  # fmt: skip
        client.force_login(self.user)
        self.assertEqual(client.get("/admin/login/").status_code, 403)
