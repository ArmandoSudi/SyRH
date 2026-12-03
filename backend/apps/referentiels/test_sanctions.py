"""Sanction and distinction types. See specs/2026-12-03-sanctions-distinctions (D1 to D3, D6)."""

from datetime import date
from io import StringIO

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase, override_settings

from apps.accounts.roles import SORTIE_EDIT_PERMISSIONS

from .models import REGLE_FIXE, TypeDistinction, TypeDocument, TypeSanction
from .test_access import EDITORS
from .test_edition import EditionTestCase

D2015 = date(2015, 1, 1)
SANCTIONS = "/api/referentiels/types-sanction/"
DISTINCTIONS = "/api/referentiels/types-distinction/"


class Base(EditionTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.dec = TypeDocument.objects.create(code="DEC", nom="Décision", date_ouverture=D2015)
        cls.bla = TypeSanction.objects.create(code="BLA", nom="Blâme", type_document=cls.dec,
                                              date_ouverture=D2015)  # fmt: skip
        cls.fel = TypeDistinction.objects.create(code="FEL", nom="Lettre de félicitations",
                                                 type_document=cls.dec,
                                                 date_ouverture=D2015)  # fmt: skip

    def post(self, user, url, data):
        return self.client_for(user).post(url, data, format="json")


class RulesTests(Base):
    def test_dated_within_the_document_and_unique_per_period(self):
        early = TypeSanction(code="X", nom="X", type_document=self.dec, date_ouverture=date(2010,
                             1, 1))  # fmt: skip
        with self.assertRaises(ValidationError):
            early.full_clean()
        twin = TypeSanction(code="BLA", nom="Autre", type_document=self.dec, date_ouverture=D2015)
        with self.assertRaises(ValidationError):
            twin.full_clean()

    def test_flags_change_while_unused(self):
        self.bla.retenue = True
        self.bla.full_clean()
        self.bla.save()
        self.fel.montant = True
        self.fel.save()

    def test_flags_fixed_once_used(self):
        from apps.agents.models import Agent, Distinction, Sanction

        agent = Agent.objects.create(
            matricule="T/1", nom="A", sexe="M", date_naissance=date(1980, 1, 1), lieu_naissance="K"
        )
        Sanction._base_manager.bulk_create([Sanction(agent=agent, type=self.bla, date_effet=D2015)])
        Distinction._base_manager.bulk_create(
            [Distinction(agent=agent, type=self.fel, date_effet=D2015)]
        )
        self.bla.refresh_from_db()
        self.bla.datee = True
        with self.assertRaises(ValidationError) as caught:
            self.bla.save()
        self.assertEqual(caught.exception.message_dict["datee"],
                         [REGLE_FIXE.format(objets="sanctions", regle="la période")])  # fmt: skip
        self.bla.refresh_from_db()
        self.bla.nom = "Blâme écrit"
        self.bla.save()  # other fields may change
        self.fel.refresh_from_db()
        self.fel.montant = True
        with self.assertRaises(ValidationError):
            self.fel.full_clean()


class EditionTests(Base):
    def test_editors_create_and_correct_through_the_api(self):
        created = self.post(self.carriere, SANCTIONS, {
            "code": "map", "nom": "Mise à pied", "type_document": self.dec.pk, "retenue": True,
            "datee": True, "date_ouverture": "2015-01-01"})  # fmt: skip
        self.assertEqual(created.status_code, 201, created.json())
        self.assertEqual((created.json()["code"], created.json()["type_document_libelle"]),
                         ("MAP", "DEC — Décision"))  # fmt: skip
        prime = self.post(self.admin, DISTINCTIONS, {
            "code": "prx", "nom": "Prime", "type_document": self.dec.pk, "montant": True,
            "date_ouverture": "2015-01-01"})  # fmt: skip
        self.assertEqual((prime.status_code, prime.json()["montant"]), (201, True))
        self.assertEqual(TypeSanction.objects.get(code="MAP").cree_par, self.carriere)

    def test_others_read_but_do_not_write(self):
        for user in (self.remuneration, self.auditeur):
            with self.subTest(user.username):
                self.assertEqual(self.client_for(user).get(SANCTIONS).status_code, 200)
                refused = self.post(user, DISTINCTIONS, {"code": "X", "nom": "X",
                                    "type_document": self.dec.pk,
                                    "date_ouverture": "2015-01-01"})  # fmt: skip
                self.assertEqual(refused.status_code, 403)
        self.assertEqual(self.client_for(None).get(SANCTIONS).status_code, 401)


class PermissionTests(Base):
    def test_editors_hold_view_add_change(self):
        from django.contrib.auth.models import Group

        for model in ("typesanction", "typedistinction"):
            for action in ("view", "add", "change"):
                permission = f"referentiels.{action}_{model}"
                self.assertIn(permission, SORTIE_EDIT_PERMISSIONS)
                holders = set(Group.objects.filter(permissions__codename=f"{action}_{model}")
                              .values_list("name", flat=True))  # fmt: skip
                self.assertEqual(holders, EDITORS)


class DemoTests(TestCase):
    @override_settings(DEBUG=True)
    def test_demo_lists_once(self):
        call_command("create_demo_sanctions", stdout=StringIO())
        rules = dict(TypeSanction.objects.values_list("code", "retenue"))
        self.assertEqual(rules, {"AVT": False, "BLA": False, "RET": True, "MAP": True})
        self.assertTrue(TypeSanction.objects.get(code="MAP").datee)
        self.assertEqual(TypeDistinction.objects.filter(montant=True).get().code, "PRX")
        self.assertEqual(TypeDistinction.objects.count(), 3)
        out = StringIO()
        call_command("create_demo_sanctions", stdout=out)
        self.assertIn("0 créés", out.getvalue())
