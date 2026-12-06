"""Absence types. See specs/2026-12-06-absence-types (D1 to D10; validation A1 to A4)."""

import importlib
from datetime import date, timedelta

from django.apps import apps as django_apps
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from apps.accounts.roles import TYPE_ABSENCE_EDIT_PERMISSIONS
from apps.audit.models import EntreeAudit

from .models import (
    CONGE_NON_REMUNERE,
    DUREE_MIN,
    DUREE_SANS_UNITE,
    UNITE_SANS_DUREE,
    EffetPaie,
    TypeAbsence,
    TypeDocument,
)
from .test_access import EDITORS
from .test_edition import EditionTestCase

URL = "/api/referentiels/types-absence/"
D2015 = date(2015, 1, 1)
TODAY = timezone.localdate()
seed = importlib.import_module("apps.referentiels.migrations.0024_types_absence")


class SeedTests(TestCase):
    """A1: the seven types of ADM-02, as D8 says; « Maladie » is « Retenue sur salaire »
    since phase 5.2 (absences D18)."""

    def test_the_seven_types(self):
        rows = {
            t.code: (t.nom, t.effet_paie, t.duree_max, t.unite_duree, t.compte_conge,
                     t.avec_validation, t.date_fermeture)
            for t in TypeAbsence.objects.all()
        }  # fmt: skip
        R, T, N = EffetPaie.REMUNEREE, EffetPaie.TRANSPORT_RETENU, EffetPaie.NON_REMUNEREE
        S = EffetPaie.RETENUE_SALAIRE
        self.assertEqual(rows, {
            "CA": ("Congé annuel", R, None, "", True, True, None),
            "CC": ("Congé de circonstance", R, None, "", False, True, None),
            "MAL": ("Maladie", S, 6, "mois", False, True, None),
            "MAT": ("Maternité", T, 3, "mois", False, True, None),
            "MIS": ("Mission", R, None, "", False, True, None),
            "AUT": ("Absence autorisée", R, None, "", False, True, None),
            "INJ": ("Absence injustifiée", N, None, "", False, True, None),
        })  # fmt: skip
        self.assertEqual(TypeAbsence.objects.filter(date_ouverture__lte=TODAY).count(), 7)

    def test_pieces_linked_when_their_document_types_are_open(self):
        TypeAbsence._base_manager.all().delete()
        cmd = TypeDocument.objects.create(
            code="CMD", nom="Certificat médical", date_ouverture=D2015
        )
        odm = TypeDocument.objects.create(code="ODM", nom="Ordre de mission", date_ouverture=D2015)
        seed.creer(django_apps, None)
        pieces = dict(TypeAbsence.objects.values_list("code", "type_document"))
        self.assertEqual((pieces["MAL"], pieces["MAT"], pieces["MIS"]), (cmd.pk, cmd.pk, odm.pk))
        self.assertIsNone(pieces["CA"])
        self.assertEqual(TypeDocument.objects.filter(code="CMD").count(), 1)

    def test_rerunning_adds_nothing(self):
        seed.creer(django_apps, None)
        self.assertEqual(TypeAbsence.objects.count(), 7)


class Base(EditionTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.cmd = TypeDocument.objects.create(code="CMD", nom="Certificat médical",
                                              date_ouverture=D2015)  # fmt: skip

    def post(self, user, url, data):
        return self.client_for(user).post(url, data, format="json")

    def patch(self, user, url, data):
        return self.client_for(user).patch(url, data, format="json")

    def data(self, **extra):
        return {"code": "frm", "nom": "Formation", "effet_paie": "remuneree",
                "date_ouverture": TODAY.isoformat(), **extra}  # fmt: skip


class RulesTests(Base):
    """A2: the rules of a type, refused on their field in French."""

    def errors(self, **fields):
        row = TypeAbsence(**{"code": "X", "nom": "X", "date_ouverture": TODAY, **fields})
        with self.assertRaises(ValidationError) as caught:
            row.full_clean()
        return caught.exception.message_dict

    def test_duration_and_unit_go_together(self):
        self.assertEqual(self.errors(duree_max=10)["unite_duree"], [DUREE_SANS_UNITE])
        self.assertEqual(self.errors(unite_duree="jours")["duree_max"], [UNITE_SANS_DUREE])
        self.assertEqual(self.errors(duree_max=0, unite_duree="jours")["duree_max"], [DUREE_MIN])
        TypeAbsence(code="X", nom="X", date_ouverture=TODAY, duree_max=10,
                    unite_duree="jours").full_clean()  # fmt: skip

    def test_a_leave_type_is_paid(self):
        errors = self.errors(compte_conge=True, effet_paie=EffetPaie.NON_REMUNEREE)
        self.assertEqual(errors["compte_conge"], [CONGE_NON_REMUNERE])
        with self.assertRaises(ValidationError):
            TypeAbsence(code="Y", nom="Y", date_ouverture=TODAY, compte_conge=True,
                        effet_paie=EffetPaie.TRANSPORT_RETENU).save()  # fmt: skip

    def test_the_piece_stays_within_its_period(self):
        errors = self.errors(type_document=self.cmd, date_ouverture=date(2010, 1, 1))
        self.assertIn("date_ouverture", errors)

    def test_the_api_answers_400_on_the_field(self):
        response = self.post(self.carriere, URL, self.data(compte_conge=True,
                                                           effet_paie="non_remuneree"))  # fmt: skip
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["compte_conge"], [CONGE_NON_REMUNERE])
        response = self.post(self.carriere, URL, self.data(duree_max=5))
        self.assertEqual(response.json()["unite_duree"], [DUREE_SANS_UNITE])
        response = self.post(self.carriere, URL, self.data(effet_paie="autre"))
        self.assertIn("effet_paie", response.json())

    def test_no_unit_may_come_as_null(self):
        response = self.post(self.carriere, URL, self.data(unite_duree=None, duree_max=None,
                                                           type_document=None))  # fmt: skip
        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(response.json()["unite_duree"], "")

    def test_rules_change_while_unused(self):
        mal = TypeAbsence.objects.get(code="MAL")
        mal.effet_paie = EffetPaie.TRANSPORT_RETENU
        mal.full_clean()
        mal.save()


class AccessTests(Base):
    """A3: readers read, the reference editors write, every change audited, no delete."""

    def test_readers_list_the_types_with_their_rules_in_words(self):
        for user in (self.carriere, self.remuneration, self.auditeur, self.admin):
            with self.subTest(user.username):
                response = self.client_for(user).get(URL)
                self.assertEqual(response.status_code, 200)
        row = next(r for r in response.json() if r["code"] == "MAL")
        self.assertEqual((row["effet_paie_libelle"], row["duree_max"], row["unite_duree"]),
                         ("Retenue sur salaire", 6, "mois"))  # fmt: skip
        self.assertEqual(self.client_for(None).get(URL).status_code, 401)

    def test_editors_create_and_correct_audited(self):
        data = self.data(type_document=self.cmd.pk, duree_max=5, unite_duree="jours")
        created = self.post(self.carriere, URL, data)
        self.assertEqual(created.status_code, 201, created.json())
        body = created.json()
        self.assertEqual((body["code"], body["type_document_libelle"]),
                         ("FRM", "CMD — Certificat médical"))  # fmt: skip
        row = TypeAbsence.objects.get(code="FRM")
        self.assertEqual(row.cree_par, self.carriere)
        changed = self.patch(self.admin, f"{URL}{row.pk}/", {"effet_paie": "non_remuneree"})
        self.assertEqual(changed.status_code, 200, changed.json())
        entries = EntreeAudit.objects.filter(table__model="typeabsence", objet_id=row.pk)
        self.assertEqual(entries.count(), 2)

    def test_others_do_not_write_and_nobody_deletes(self):
        mal = TypeAbsence.objects.get(code="MAL")
        for user in (self.remuneration, self.auditeur):
            with self.subTest(user.username):
                self.assertEqual(self.post(user, URL, self.data()).status_code, 403)
                self.assertEqual(self.patch(user, f"{URL}{mal.pk}/", {"nom": "X"}).status_code,
                                 403)  # fmt: skip
        self.assertEqual(self.client_for(self.admin).delete(f"{URL}{mal.pk}/").status_code, 405)

    def test_editors_hold_view_add_change(self):
        for action in ("view", "add", "change"):
            permission = f"referentiels.{action}_typeabsence"
            self.assertIn(permission, TYPE_ABSENCE_EDIT_PERMISSIONS)
            holders = set(Group.objects.filter(permissions__codename=f"{action}_typeabsence")
                          .values_list("name", flat=True))  # fmt: skip
            self.assertEqual(holders, EDITORS)


class DatingTests(Base):
    """A4: a closed type leaves the open list; codes unique per period; a successor."""

    def test_closed_from_its_closing_date_and_a_successor(self):
        cc = TypeAbsence.objects.get(code="CC")
        demain = TODAY + timedelta(days=1)
        data = {"date_effet": demain.isoformat(), "nom": "Congé exceptionnel"}
        response = self.post(self.carriere, f"{URL}{cc.pk}/successeur/", data)
        self.assertEqual(response.status_code, 201, response.json())
        cc.refresh_from_db()
        self.assertEqual(cc.date_fermeture, demain)
        codes = lambda day: [r["code"] for r in self.client_for(self.carriere).get(  # noqa: E731
            URL, {"date": day.isoformat()}).json()]  # fmt: skip
        self.assertEqual(codes(TODAY).count("CC"), 1)
        rows = self.client_for(self.carriere).get(URL, {"date": demain.isoformat()}).json()
        self.assertEqual([r["nom"] for r in rows if r["code"] == "CC"], ["Congé exceptionnel"])
        all_rows = self.client_for(self.carriere).get(URL, {"toutes": "1"}).json()
        self.assertEqual(len([r for r in all_rows if r["code"] == "CC"]), 2)

    def test_the_same_code_on_overlapping_periods_is_refused(self):
        response = self.post(self.carriere, URL, self.data(code="MAL"))
        self.assertEqual(response.status_code, 400)
        twin = TypeAbsence(code="MAL", nom="Autre", date_ouverture=TODAY + timedelta(days=30))
        with self.assertRaises(ValidationError):
            twin.full_clean()
