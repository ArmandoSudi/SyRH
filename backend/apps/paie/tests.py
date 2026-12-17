"""Pay items. See specs/2026-12-14-pay-items."""

from datetime import date
from importlib import import_module

from django.apps import apps as django_apps
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import IntegrityError
from django.test import TestCase
from rest_framework.test import APIClient

from apps.audit.models import EntreeAudit
from apps.referentiels.test_pieces import errors_of, raw

from .models import (
    BASE_INUTILE,
    BASE_REQUISE,
    ROLE_INUTILE,
    ROLE_PRIS,
    ROLE_REQUIS,
    BaseCalcul,
    ModeCalcul,
    NatureRubrique,
    RoleRubrique,
    RubriquePaie,
)

D2015 = date(2015, 1, 1)
D2027 = date(2027, 1, 1)
initiales = import_module("apps.paie.migrations.0002_rubriques_initiales")


def valeurs(code="PRIME-EX", **autres):
    return {
        "code": code,
        "libelle": "Prime exceptionnelle",
        "libelle_en": "Special bonus",
        "nature": NatureRubrique.GAIN,
        "mode_calcul": ModeCalcul.MONTANT_SAISI,
        "ordre": 70,
        "date_ouverture": D2015,
        **autres,
    }


def rubrique(code="PRIME-EX", **autres):
    obj = RubriquePaie(**valeurs(code, **autres))
    obj.full_clean()
    obj.save()
    return obj


class RubriqueTests(TestCase):
    """R1: fields, capitals, unique code, audit."""

    def test_item_is_saved_with_its_fields(self):
        prime = rubrique(" prime-ex ", imposable=True)

        prime.refresh_from_db()
        self.assertEqual(prime.code, "PRIME-EX")
        self.assertEqual(str(prime), "PRIME-EX — Prime exceptionnelle")
        self.assertEqual(
            (prime.libelle_en, prime.imposable, prime.cotisable), ("Special bonus", True, False)
        )

    def test_required_fields(self):
        self.assertEqual(
            set(errors_of(RubriquePaie().full_clean)),
            {"code", "libelle", "libelle_en", "nature", "mode_calcul", "ordre", "date_ouverture"},
        )

    def test_order_starts_at_one(self):
        self.assertIn("ordre", errors_of(RubriquePaie(**valeurs(ordre=0)).full_clean))
        with self.assertRaises(IntegrityError):
            raw(RubriquePaie, **valeurs(ordre=0))

    def test_code_is_unique_over_overlapping_periods(self):
        errors = errors_of(RubriquePaie(**valeurs("SYN")).full_clean)
        self.assertIn("Une autre rubrique porte déjà ce code", str(errors))
        ancienne = RubriquePaie.objects.get(code="SYN")
        ancienne.date_fermeture = D2027
        ancienne.save()
        rubrique("SYN", mode_calcul=ModeCalcul.TAUX_BASE, base=BaseCalcul.SALAIRE_BASE,
                 date_ouverture=D2027)  # fmt: skip
        self.assertEqual(RubriquePaie.objects.filter(code="SYN").count(), 2)

    def test_create_correct_and_close_are_audited(self):
        prime = rubrique()
        prime.libelle = "Prime spéciale"
        prime.save()
        prime.date_fermeture = D2027
        prime.save()

        entrees = EntreeAudit.objects.filter(table__model="rubriquepaie", objet_id=prime.pk)
        self.assertEqual(entrees.count(), 3)
        self.assertEqual(set(entrees.values_list("module", flat=True)), {"paie"})

    def test_no_delete_permission(self):
        self.assertEqual(RubriquePaie._meta.default_permissions, ("view", "add", "change"))


class ModeTests(TestCase):
    """R2: the base and the role follow the mode, in the model and the database."""

    def test_rate_without_base(self):
        errors = errors_of(RubriquePaie(**valeurs(mode_calcul=ModeCalcul.TAUX_BASE)).full_clean)
        self.assertEqual(errors, {"base": [BASE_REQUISE]})
        with self.assertRaises(IntegrityError):
            raw(RubriquePaie, **valeurs(mode_calcul=ModeCalcul.TAUX_BASE))

    def test_base_on_another_mode(self):
        errors = errors_of(RubriquePaie(**valeurs(base=BaseCalcul.BRUT)).full_clean)
        self.assertEqual(errors, {"base": [BASE_INUTILE]})
        with self.assertRaises(IntegrityError):
            raw(RubriquePaie, **valeurs(base=BaseCalcul.BRUT))

    def test_computed_without_role(self):
        errors = errors_of(RubriquePaie(**valeurs(mode_calcul=ModeCalcul.CALCULE)).full_clean)
        self.assertEqual(errors, {"role": [ROLE_REQUIS]})
        with self.assertRaises(IntegrityError):
            raw(RubriquePaie, **valeurs(mode_calcul=ModeCalcul.CALCULE))

    def test_role_on_another_mode(self):
        errors = errors_of(RubriquePaie(**valeurs(role=RoleRubrique.IPR)).full_clean)
        self.assertEqual(errors, {"role": [ROLE_INUTILE]})
        with self.assertRaises(IntegrityError):
            raw(RubriquePaie, **valeurs(role=RoleRubrique.IPR))

    def test_each_mode_with_what_it_needs(self):
        rubrique("A", mode_calcul=ModeCalcul.TAUX_BASE, base=BaseCalcul.BRUT)
        rubrique("B", mode_calcul=ModeCalcul.QUANTITE_TAUX)
        rubrique("C", mode_calcul=ModeCalcul.BAREME_GRADE)
        self.assertEqual(RubriquePaie.objects.filter(code__in="ABC").count(), 3)


class RoleTests(TestCase):
    """R3: one open item per role on any day."""

    def test_a_role_already_held_is_refused_on_its_field(self):
        obj = RubriquePaie(**valeurs(mode_calcul=ModeCalcul.CALCULE, role=RoleRubrique.IPR))
        self.assertEqual(errors_of(obj.full_clean), {"role": [ROLE_PRIS]})
        with self.assertRaises(IntegrityError):
            raw(RubriquePaie, **valeurs(mode_calcul=ModeCalcul.CALCULE, role=RoleRubrique.IPR))

    def test_the_same_role_on_successive_periods(self):
        ipr = RubriquePaie.objects.get(role=RoleRubrique.IPR)
        ipr.date_fermeture = D2027
        ipr.save()
        rubrique("IPR-2027", mode_calcul=ModeCalcul.CALCULE, role=RoleRubrique.IPR,
                 date_ouverture=D2027)  # fmt: skip
        self.assertEqual(RubriquePaie.objects.filter(role=RoleRubrique.IPR).count(), 2)

    def test_items_without_role_may_be_many(self):
        rubrique("A")
        rubrique("B")
        self.assertGreater(RubriquePaie.objects.filter(role="").count(), 2)


class SuccesseurTests(TestCase):
    """R4: the item open on a day."""

    def test_the_open_item_on_each_day(self):
        ava = RubriquePaie.objects.get(code="AVA")
        ava.date_fermeture = D2027
        ava.save()
        rubrique("AVA", libelle="Avance", nature=NatureRubrique.RETENUE, date_ouverture=D2027)

        def libelle(jour):
            return RubriquePaie.objects.ouvertes(jour).get(code="AVA").libelle

        self.assertEqual(libelle(date(2026, 12, 31)), "Avance sur salaire")
        self.assertEqual(libelle(D2027), "Avance")


class InitialesTests(TestCase):
    """R5: the sixteen items of D9, the deduction by decision (variable items D19),
    the overpayment (retroactive adjustments D11), the repaid advance (advances and loans D2),
    the three indemnities of a final settlement, the INPP and the ONEM (registers D9)."""

    def test_the_items(self):
        self.assertEqual(
            list(RubriquePaie.objects.values_list("code", flat=True)),
            ["SAL-BASE", "ANC", "INT", "HS", "ALF", "SCO", "IND-CGE", "IND-PRE",
             "IND-FIN", "ABS", "CNSS", "IPR", "SYN", "DEC",
             "PRET", "REM-AVA", "PRET-BQ", "AVA", "TRP", "LOG", "TRA", "CNSS-P",
             "INPP", "ONEM"],
        )  # fmt: skip
        self.assertFalse(RubriquePaie.objects.filter(libelle_en="").exists())
        roles = set(RubriquePaie.objects.exclude(role="").values_list("role", flat=True))
        self.assertEqual(roles, set(RoleRubrique.values))

    def test_only_the_base_salary_is_taxable_and_contributable(self):
        self.assertEqual(
            list(RubriquePaie.objects.filter(imposable=True).values_list("code", flat=True)),
            ["SAL-BASE"],
        )
        self.assertEqual(
            list(RubriquePaie.objects.filter(cotisable=True).values_list("code", flat=True)),
            ["SAL-BASE"],
        )

    def test_every_item_passes_the_model_checks(self):
        for item in RubriquePaie.objects.all():
            with self.subTest(item.code):
                item.full_clean()

    def test_run_twice_adds_nothing_and_changes_nothing(self):
        syn = RubriquePaie.objects.get(code="SYN")
        syn.libelle = "Syndicat"
        syn.save()
        RubriquePaie.objects.get(code="AVA").delete()

        initiales.creer(django_apps, None)

        self.assertEqual(RubriquePaie.objects.count(), 24)
        self.assertEqual(RubriquePaie.objects.get(code="SYN").libelle, "Syndicat")
        self.assertTrue(RubriquePaie.objects.filter(code="AVA").exists())


# The API, the admin and the roles (validation R6, P1 to P3).

RUBRIQUES = "/api/paie/rubriques/"


def member(username, *groups):
    user = get_user_model().objects.create_user(username, password="x")
    user.groups.set(Group.objects.filter(name__in=groups))
    return user


class ApiTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.remuneration = member("remuneration", "Rémunération")
        cls.chef = member("chef", "Chef de service — Rémunération")
        cls.direction = member("direction", "Direction RH")
        cls.admin = member("admin", "Administrateur système")
        cls.auditeur = member("auditeur", "Auditeur")
        cls.carriere = member("carriere", "Gestion de carrière")

    def api(self, user):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client


class ListeTests(ApiTestCase):
    """R6: the items open on a date, by nature, in payslip order."""

    def codes(self, query=""):
        response = self.api(self.direction).get(RUBRIQUES + query)
        self.assertEqual(response.status_code, 200, response.content)
        return [row["code"] for row in response.json()]

    def test_in_payslip_order(self):
        codes = self.codes()
        self.assertEqual(codes[:2], ["SAL-BASE", "ANC"])
        self.assertEqual(codes[-4:], ["TRA", "CNSS-P", "INPP", "ONEM"])

    def test_by_nature(self):
        self.assertEqual(self.codes("?nature=avantage_legal"), ["LOG", "TRA"])
        response = self.api(self.direction).get(RUBRIQUES + "?nature=prime")
        self.assertEqual(response.status_code, 400)

    def test_open_on_a_date_or_all(self):
        ava = RubriquePaie.objects.get(code="AVA")
        ava.date_fermeture = D2027
        ava.save()
        self.assertIn("AVA", self.codes("?date=2026-12-31"))
        self.assertNotIn("AVA", self.codes("?date=2027-01-01"))
        self.assertIn("AVA", self.codes("?toutes=1"))
        self.assertEqual(self.codes("?date=2014-12-31"), [])

    def test_fields(self):
        row = self.api(self.direction).get(RUBRIQUES + "?nature=cotisation_patronale").json()[0]
        self.assertEqual(
            {k: row[k] for k in ("code", "libelle_en", "mode_calcul", "role", "base", "ordre")},
            {
                "code": "CNSS-P", "libelle_en": "Social security, employer share",
                "mode_calcul": "taux_base", "role": "", "base": "salaire_base", "ordre": 10,
            },
        )  # fmt: skip


class EcritureTests(ApiTestCase):
    """P1: Rémunération and its chef create, correct, replace and close."""

    def test_create_with_the_models_messages(self):
        api = self.api(self.remuneration)
        response = api.post(
            RUBRIQUES, {**valeurs(mode_calcul="taux_base"), "date_ouverture": "2015-01-01"}
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), {"base": [BASE_REQUISE]})

        response = api.post(RUBRIQUES, {**valeurs(), "date_ouverture": "2015-01-01"})
        self.assertEqual(response.status_code, 201, response.content)
        prime = RubriquePaie.objects.get(code="PRIME-EX")
        self.assertEqual(prime.cree_par, self.remuneration)

    def test_a_role_already_held_under_its_field(self):
        data = {**valeurs(mode_calcul="calcule", role="ipr"), "date_ouverture": "2015-01-01"}
        response = self.api(self.chef).post(RUBRIQUES, data)
        self.assertEqual(response.json(), {"role": [ROLE_PRIS]})

    def test_correct_then_replace_at_a_date_then_close(self):
        api = self.api(self.chef)
        ava = RubriquePaie.objects.get(code="AVA")

        response = api.patch(f"{RUBRIQUES}{ava.pk}/", {"ordre": 65, "imposable": True})
        self.assertEqual(response.status_code, 200, response.content)

        response = api.post(f"{RUBRIQUES}{ava.pk}/successeur/",
                            {"date_effet": "2027-01-01", "libelle": "Avance"})  # fmt: skip
        self.assertEqual(response.status_code, 201, response.content)
        suite = RubriquePaie.objects.get(pk=response.json()["id"])
        self.assertEqual((suite.libelle, suite.ordre, suite.imposable), ("Avance", 65, True))
        self.assertEqual((suite.nature, suite.mode_calcul), ("retenue", "montant_saisi"))
        ava.refresh_from_db()
        self.assertEqual(ava.date_fermeture, D2027)

        response = api.patch(f"{RUBRIQUES}{suite.pk}/", {"date_fermeture": "2028-01-01"})
        self.assertEqual(response.status_code, 200, response.content)

    def test_a_successor_keeps_the_role_without_overlap(self):
        ipr = RubriquePaie.objects.get(code="IPR")
        response = self.api(self.remuneration).post(
            f"{RUBRIQUES}{ipr.pk}/successeur/", {"date_effet": "2027-01-01"}
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(RubriquePaie.objects.filter(role="ipr").count(), 2)

    def test_never_deleted_nor_put(self):
        ava = RubriquePaie.objects.get(code="AVA")
        api = self.api(self.remuneration)
        self.assertEqual(api.delete(f"{RUBRIQUES}{ava.pk}/").status_code, 405)
        self.assertEqual(api.put(f"{RUBRIQUES}{ava.pk}/", {}).status_code, 405)


class AccesTests(ApiTestCase):
    """P1, P2: who reads and who writes."""

    def test_readers(self):
        for user in (self.remuneration, self.chef, self.direction):
            with self.subTest(user.username):
                self.assertEqual(self.api(user).get(RUBRIQUES).status_code, 200)

    def test_others_get_403_and_anonymous_401(self):
        ava = RubriquePaie.objects.get(code="AVA")
        for user in (self.admin, self.auditeur, self.carriere):
            with self.subTest(user.username):
                api = self.api(user)
                self.assertEqual(api.get(RUBRIQUES).status_code, 403)
                self.assertEqual(api.get(f"{RUBRIQUES}{ava.pk}/").status_code, 403)
                self.assertEqual(api.post(RUBRIQUES, valeurs()).status_code, 403)
        self.assertIn(self.api(None).get(RUBRIQUES).status_code, (401, 403))

    def test_direction_reads_only(self):
        ava = RubriquePaie.objects.get(code="AVA")
        api = self.api(self.direction)
        self.assertEqual(api.post(RUBRIQUES, valeurs()).status_code, 403)
        self.assertEqual(api.patch(f"{RUBRIQUES}{ava.pk}/", {"ordre": 1}).status_code, 403)
        self.assertEqual(
            api.post(f"{RUBRIQUES}{ava.pk}/successeur/", {"date_effet": "2027-01-01"}).status_code,
            403,
        )

    def test_edit_permissions_by_group(self):
        holders = set(
            Group.objects.filter(permissions__codename="change_rubriquepaie").values_list(
                "name", flat=True
            )
        )
        self.assertEqual(holders, {"Rémunération", "Chef de service — Rémunération"})
        self.assertFalse(Group.objects.filter(permissions__codename="delete_rubriquepaie").exists())


class AuditVisibiliteTests(ApiTestCase):
    """P3: the changes show to those who open Paie and the audit log."""

    def test_direction_sees_them_the_auditor_does_not(self):
        self.api(self.remuneration).post(RUBRIQUES, {**valeurs(), "date_ouverture": "2015-01-01"})

        def libelles(user):
            response = self.api(user).get("/api/audit/entrees/?module=paie")
            if response.status_code != 200:
                return []
            data = response.json()
            rows = data["results"] if isinstance(data, dict) else data
            return [row["objet_libelle"] for row in rows]

        self.assertIn("PRIME-EX — Prime exceptionnelle", libelles(self.direction))
        self.assertNotIn("PRIME-EX — Prime exceptionnelle", libelles(self.auditeur))


class AdminTests(ApiTestCase):
    def test_remuneration_opens_the_admin_page_and_cannot_delete(self):
        self.remuneration.is_staff = True
        self.remuneration.save()
        self.client.force_login(self.remuneration)
        self.assertEqual(self.client.get("/admin/paie/rubriquepaie/").status_code, 200)
        ava = RubriquePaie.objects.get(code="AVA")
        self.assertEqual(
            self.client.get(f"/admin/paie/rubriquepaie/{ava.pk}/delete/").status_code, 403
        )

    def test_others_cannot(self):
        self.admin.is_staff = True
        self.admin.save()
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get("/admin/paie/rubriquepaie/").status_code, 403)
