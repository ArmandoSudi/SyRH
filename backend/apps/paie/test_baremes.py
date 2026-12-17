"""Pay scales. See specs/2026-12-15-pay-scales."""

from datetime import date
from decimal import Decimal
from importlib import import_module
from io import StringIO

from django.apps import apps as django_apps
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.audit.models import EntreeAudit
from apps.referentiels.models import Grade
from apps.referentiels.test_classification import categorie, grade

from . import baremes
from .baremes import Allocations, Tranche, enregistrer, valeur_au
from .models import Bareme, GenreBareme, RubriquePaie

D2015 = date(2015, 1, 1)
D2027 = date(2027, 1, 1)
regles_fixes = import_module("apps.paie.migrations.0004_baremes_regles_fixes")


def rubrique(code) -> RubriquePaie:
    return RubriquePaie.objects.get(code=code)


def errors_of(call) -> dict[str, list[str]]:
    try:
        call()
    except ValidationError as error:
        return error.message_dict
    raise AssertionError("no ValidationError")


class ScaleTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.auteur = get_user_model().objects.create_user("remuneration", password="x")
        cadres = categorie("CD", 4, debut=date(2010, 1, 1))
        cls.dir = grade("DIR", cadres, 2)
        cls.cs = grade("CS", cadres, 1)
        cls.ancien = grade("ANC-G", cadres, 3, debut=date(2010, 1, 1), fin=D2015)

    def montants(self, **par_code):
        ids = {"DIR": self.dir.pk, "CS": self.cs.pk, "ANC-G": self.ancien.pk}
        return [{"grade": ids[code], "montant": m} for code, m in par_code.items()]

    def salaire(self, jour=D2015, **par_code):
        par_code = par_code or {"DIR": "1500", "CS": "1000"}
        return enregistrer(
            rubrique("SAL-BASE"),
            {"date_effet": jour, "montants": self.montants(**par_code)},
            self.auteur,
        )


class GenreTests(ScaleTestCase):
    """B1: each item's kind of scale."""

    def test_the_kind_of_each_initial_item(self):
        genres = {r.code: r.genre_bareme for r in RubriquePaie.objects.all()}
        self.assertEqual(
            genres,
            {
                "SAL-BASE": "par_grade", "ANC": "par_grade", "INT": "par_grade",
                "SCO": "par_grade", "LOG": "par_grade", "TRA": "par_grade",
                "CNSS": "taux", "SYN": "taux", "CNSS-P": "taux",
                "INPP": "taux", "ONEM": "taux",
                "IPR": "tranches_ipr", "ALF": "allocations",
                "HS": "", "ABS": "", "DEC": "", "PRET": "", "PRET-BQ": "", "AVA": "",
                "TRP": "", "REM-AVA": "", "IND-CGE": "", "IND-PRE": "", "IND-FIN": "",
            },
        )  # fmt: skip

    def test_an_item_without_scale_is_refused(self):
        errors = errors_of(lambda: enregistrer(rubrique("AVA"), {"date_effet": D2015}, None))
        self.assertIn("ne prend pas de barème", errors["rubrique"][0])


class VersionTests(ScaleTestCase):
    """B2, B3: saved at once, audited, one per date, the one in force."""

    def test_saved_with_its_lines_and_audited(self):
        version = self.salaire()
        self.assertEqual(version.montants.count(), 2)
        self.assertEqual(version.cree_par, self.auteur)
        entrees = EntreeAudit.objects.filter(
            module="paie", table__model__in=["bareme", "montantgrade"]
        )
        self.assertEqual(entrees.count(), 3)
        self.assertEqual(Bareme._meta.default_permissions, ("view", "add", "change"))

    def test_one_version_per_item_and_date(self):
        self.salaire()
        errors = errors_of(self.salaire)
        self.assertIn("déjà une version", errors["date_effet"][0])
        with self.assertRaises(IntegrityError), transaction.atomic():
            Bareme.objects.bulk_create([Bareme(rubrique=rubrique("SAL-BASE"), date_effet=D2015)])

    def test_the_version_in_force_on_each_day(self):
        self.salaire()
        self.salaire(D2027, DIR="1600", CS="1000")
        sal = rubrique("SAL-BASE")
        self.assertIsNone(valeur_au(sal, date(2014, 12, 31), self.dir))
        self.assertEqual(valeur_au(sal, date(2026, 12, 31), self.dir), Decimal("1500.00"))
        self.assertEqual(valeur_au(sal, D2027, self.dir), Decimal("1600.00"))
        self.assertEqual(valeur_au(sal, D2027, self.cs.pk), Decimal("1000.00"))

    def test_correcting_the_date_moves_where_it_applies(self):
        self.salaire()
        version = self.salaire(D2027, DIR="1600", CS="1000")
        enregistrer(
            rubrique("SAL-BASE"),
            {"date_effet": date(2027, 7, 1), "montants": self.montants(DIR="1700", CS="1000")},
            self.auteur,
            bareme=version,
        )
        sal = rubrique("SAL-BASE")
        self.assertEqual(valeur_au(sal, D2027, self.dir), Decimal("1500.00"))
        self.assertEqual(valeur_au(sal, date(2027, 7, 1), self.dir), Decimal("1700.00"))
        self.assertEqual(Bareme.objects.filter(rubrique=sal).count(), 2)
        self.assertEqual(version.montants.count(), 2)

    def test_date_required(self):
        errors = errors_of(lambda: enregistrer(rubrique("SYN"), {"taux": "2"}, None))
        self.assertEqual(errors["date_effet"], [baremes.DATE_REQUISE])


class ParGradeTests(ScaleTestCase):
    """B4, B7: every open grade, once, none closed, none negative."""

    def test_a_missing_grade_is_named(self):
        errors = errors_of(lambda: self.salaire(DIR="1500"))
        self.assertIn("il manque CS", errors["montants"][0])

    def test_a_closed_grade_is_refused(self):
        errors = errors_of(lambda: self.salaire(DIR="1500", CS="1000", **{"ANC-G": "900"}))
        self.assertIn("Le grade ANC-G n'est pas ouvert au 01/01/2015.", errors["montants"])

    def test_a_negative_amount_and_a_grade_twice(self):
        lignes = self.montants(DIR="-1", CS="1000") + self.montants(CS="1000")
        errors = errors_of(
            lambda: enregistrer(
                rubrique("SAL-BASE"), {"date_effet": D2015, "montants": lignes}, None
            )
        )
        self.assertIn("DIR : Un montant ne peut pas être négatif.", errors["montants"])
        self.assertIn("Le grade CS figure deux fois.", errors["montants"])

    def test_zero_is_an_amount(self):
        self.salaire(DIR="0", CS="0")
        self.assertEqual(valeur_au(rubrique("SAL-BASE"), D2015, self.dir), Decimal("0.00"))

    def test_a_grade_change_reads_the_other_grade(self):
        self.salaire(DIR="1500", CS="1000")
        sal = rubrique("SAL-BASE")
        avant, apres = valeur_au(sal, D2015, self.cs), valeur_au(sal, D2015, self.dir)
        self.assertEqual((avant, apres), (Decimal("1000.00"), Decimal("1500.00")))

    def test_a_correction_updates_and_removes_lines_audited(self):
        version = self.salaire()
        nouveau = grade("AT", self.dir.categorie, 4, debut=D2015)
        lignes = self.montants(DIR="1550", CS="1000") + [{"grade": nouveau.pk, "montant": "800"}]
        enregistrer(rubrique("SAL-BASE"), {"date_effet": D2015, "montants": lignes}, None, version)
        self.assertEqual(
            {m.grade.code: m.montant for m in version.montants.all()},
            {"DIR": Decimal("1550.00"), "CS": Decimal("1000.00"), "AT": Decimal("800.00")},
        )


class TauxTests(ScaleTestCase):
    """B5: a rate from 0 to 100."""

    def test_out_of_range_or_missing(self):
        hors_bornes = "Un taux va de 0 à 100 %."
        for valeur, message in (
            ("101", hors_bornes),
            ("-1", hors_bornes),
            ("", baremes.TAUX_REQUIS),
        ):
            with self.subTest(valeur):
                errors = errors_of(
                    lambda v=valeur: enregistrer(
                        rubrique("CNSS-P"), {"date_effet": D2015, "taux": v}, None
                    )
                )
                self.assertEqual(errors, {"taux": [message]})

    def test_the_rate_in_force(self):
        enregistrer(rubrique("CNSS-P"), {"date_effet": D2027, "taux": "13.5"}, None)
        self.assertIsNone(valeur_au(rubrique("CNSS-P"), D2015))
        self.assertEqual(valeur_au(rubrique("CNSS-P"), D2027), Decimal("13.50"))


class TranchesTests(ScaleTestCase):
    """B6: rising bounds, only the last one open."""

    def ipr(self, *tranches, jour=D2015, bareme=None):
        lignes = [{"plafond": p, "taux": t} for p, t in tranches]
        return enregistrer(rubrique("IPR"), {"date_effet": jour, "tranches": lignes}, None, bareme)

    def test_brackets_in_order(self):
        self.ipr(("400", "10"), ("800", "12"), (None, "15"))
        self.assertEqual(
            valeur_au(rubrique("IPR"), D2015),
            [
                Tranche(Decimal("400.00"), Decimal("10.00")),
                Tranche(Decimal("800.00"), Decimal("12.00")),
                Tranche(None, Decimal("15.00")),
            ],
        )

    def test_refusals_name_the_line(self):
        cas = [
            ((("800", "10"), ("400", "12"), (None, "15")), "Tranche 2 : le plafond doit dépasser"),
            ((("400", "10"), (None, "12"), (None, "15")), "Tranche 2 : seule la dernière"),
            ((("400", "10"), ("800", "12")), "La dernière tranche doit être sans plafond."),
            ((("400", "110"), (None, "12")), "Tranche 1 : un taux va de 0 à 100 %."),
            ((), "Indiquez au moins une tranche."),
        ]
        for tranches, message in cas:
            with self.subTest(message):
                errors = errors_of(lambda t=tranches: self.ipr(*t))
                self.assertTrue(any(m.startswith(message) for m in errors["tranches"]), errors)

    def test_a_correction_rewrites_the_brackets(self):
        version = self.ipr(("400", "10"), (None, "12"))
        self.ipr(("400", "10"), ("800", "12"), (None, "15"), bareme=version)
        self.assertEqual(version.tranches.count(), 3)


class AllocationsTests(ScaleTestCase):
    def test_two_amounts(self):
        enregistrer(
            rubrique("ALF"),
            {"date_effet": D2027, "montant_enfant": "25", "montant_epouse": "35"},
            None,
        )
        self.assertEqual(
            valeur_au(rubrique("ALF"), D2027), Allocations(Decimal("25.00"), Decimal("35.00"))
        )
        errors = errors_of(
            lambda: enregistrer(rubrique("ALF"), {"date_effet": date(2028, 1, 1)}, None)
        )
        self.assertEqual(set(errors), {"montant_enfant", "montant_epouse"})


class ReglesFixesTests(TestCase):
    """B8: the fixed rules, run twice."""

    def test_the_three_versions(self):
        self.assertEqual(valeur_au(rubrique("CNSS"), D2015), Decimal("5.00"))
        self.assertEqual(valeur_au(rubrique("SYN"), D2015), Decimal("2.00"))
        self.assertEqual(
            valeur_au(rubrique("ALF"), D2015), Allocations(Decimal("20.00"), Decimal("30.00"))
        )
        self.assertIsNone(valeur_au(rubrique("CNSS-P"), D2015))
        self.assertEqual(GenreBareme.TAUX, rubrique("CNSS-P").genre_bareme)

    def test_run_twice(self):
        regles_fixes.creer(django_apps, None)
        self.assertEqual(Bareme.objects.count(), 3)


# The API, the admin and the roles (validation S1 backend, P1 to P3).

BAREMES = "/api/paie/baremes/"


def member(username, *groups):
    user = get_user_model().objects.create_user(username, password="x")
    user.groups.set(Group.objects.filter(name__in=groups))
    return user


class ApiTests(ScaleTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.remuneration = member("remu", "Rémunération")
        cls.chef = member("chef", "Chef de service — Rémunération")
        cls.direction = member("direction", "Direction RH")
        cls.admin = member("admin", "Administrateur système")
        cls.auditeur = member("auditeur", "Auditeur")

    def api(self, user):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client

    def corps(self, **autres):
        return {
            "rubrique": rubrique("SAL-BASE").pk,
            "date_effet": "2015-01-01",
            "montants": [
                {"grade": self.dir.pk, "montant": "1500"},
                {"grade": self.cs.pk, "montant": "1000"},
            ],
            **autres,
        }

    def test_create_and_read_with_lines(self):
        response = self.api(self.remuneration).post(BAREMES, self.corps(), format="json")
        self.assertEqual(response.status_code, 201, response.content)
        body = response.json()
        self.assertEqual(body["rubrique_code"], "SAL-BASE")
        self.assertEqual(
            [(m["grade_code"], m["montant"]) for m in body["montants"]],
            [("CS", "1000.00"), ("DIR", "1500.00")],
        )
        version = Bareme.objects.get(pk=body["id"])
        self.assertEqual(version.cree_par, self.remuneration)

        listed = self.api(self.direction).get(f"{BAREMES}?rubrique={version.rubrique_id}").json()
        self.assertEqual([v["id"] for v in listed], [version.pk])

    def test_errors_under_their_field(self):
        api = self.api(self.chef)
        response = api.post(BAREMES, self.corps(montants=[]), format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("il manque CS, DIR", response.json()["montants"][0])

        response = api.post(BAREMES, self.corps(date_effet="31/12"), format="json")
        self.assertIn("date_effet", response.json())

        data = {"rubrique": rubrique("AVA").pk, "date_effet": "2015-01-01"}
        self.assertIn("rubrique", api.post(BAREMES, data, format="json").json())
        self.assertIn("rubrique", api.post(BAREMES, {"date_effet": "2015-01-01"}).json())

    def test_correct_a_version(self):
        api = self.api(self.chef)
        version_id = api.post(BAREMES, self.corps(), format="json").json()["id"]
        response = api.patch(
            f"{BAREMES}{version_id}/",
            {"date_effet": "2016-01-01", "montants": self.corps()["montants"][:1]
             + [{"grade": self.cs.pk, "montant": "1100"}]},
            format="json",
        )  # fmt: skip
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["date_effet"], "2016-01-01")
        self.assertEqual(response.json()["montants"][0]["montant"], "1100.00")
        self.assertEqual(api.delete(f"{BAREMES}{version_id}/").status_code, 405)

    def test_items_tell_their_kind_and_version_in_force(self):
        rows = {r["code"]: r for r in self.api(self.direction).get("/api/paie/rubriques/").json()}
        self.assertEqual(rows["IPR"]["genre_bareme"], "tranches_ipr")
        self.assertEqual(rows["AVA"]["genre_bareme"], "")
        self.assertEqual(rows["SYN"]["bareme_en_vigueur"]["taux"], "2.00")
        self.assertIsNone(rows["CNSS-P"]["bareme_en_vigueur"])
        self.assertIsNone(rows["AVA"]["bareme_en_vigueur"])

    def test_access(self):
        self.assertEqual(self.api(self.direction).get(BAREMES).status_code, 200)
        self.assertEqual(
            self.api(self.direction).post(BAREMES, self.corps(), format="json").status_code, 403
        )
        for user in (self.admin, self.auditeur):
            with self.subTest(user.username):
                self.assertEqual(self.api(user).get(BAREMES).status_code, 403)
                self.assertEqual(
                    self.api(user).post(BAREMES, self.corps(), format="json").status_code, 403
                )
        self.assertIn(self.api(None).get(BAREMES).status_code, (401, 403))
        holders = set(
            Group.objects.filter(permissions__codename="add_bareme").values_list("name", flat=True)
        )
        self.assertEqual(holders, {"Rémunération", "Chef de service — Rémunération"})

    def test_audit_shown_to_those_who_open_paie(self):
        self.api(self.remuneration).post(BAREMES, self.corps(), format="json")

        def libelles(user):
            response = self.api(user).get("/api/audit/entrees/?module=paie")
            if response.status_code != 200:
                return []
            data = response.json()
            return [row["objet_libelle"] for row in data.get("results", data)]

        self.assertIn("SAL-BASE au 01/01/2015", libelles(self.direction))
        self.assertEqual(libelles(self.auditeur), [])

    def test_admin_reads_only(self):
        self.remuneration.is_staff = True
        self.remuneration.save()
        self.client.force_login(self.remuneration)
        version_id = (
            self.api(self.remuneration).post(BAREMES, self.corps(), format="json").json()["id"]
        )
        self.assertEqual(self.client.get("/admin/paie/bareme/").status_code, 200)
        self.assertEqual(
            self.client.get(f"/admin/paie/bareme/{version_id}/change/").status_code, 200
        )
        self.assertEqual(self.client.get("/admin/paie/bareme/add/").status_code, 403)


@override_settings(DEBUG=True)
class DemoTests(TestCase):
    """Validation 4.3: the demo scales, twice."""

    def test_refused_without_debug(self):
        with override_settings(DEBUG=False), self.assertRaises(CommandError):
            call_command("create_demo_baremes", stdout=StringIO())

    def test_grade_amounts_and_brackets_twice(self):
        call_command("create_demo_classification", stdout=StringIO())
        out = StringIO()
        call_command("create_demo_baremes", stdout=out)
        self.assertIn("15 créés", out.getvalue())
        call_command("create_demo_baremes", stdout=out)
        self.assertIn("0 créés", out.getvalue())

        sal = rubrique("SAL-BASE")
        directeur = Grade.objects.get(code="DIR")
        self.assertEqual(valeur_au(sal, D2015, directeur), Decimal("2000"))
        self.assertEqual(valeur_au(sal, date(2025, 1, 1), directeur), Decimal("2200"))
        self.assertEqual(len(valeur_au(rubrique("IPR"), D2015)), 3)
