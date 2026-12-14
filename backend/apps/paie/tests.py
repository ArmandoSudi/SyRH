"""Pay items. See specs/2026-12-14-pay-items."""

from datetime import date
from importlib import import_module

from django.apps import apps as django_apps
from django.db import IntegrityError
from django.test import TestCase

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
    """R5: the sixteen items of D9."""

    def test_the_sixteen_items(self):
        self.assertEqual(
            list(RubriquePaie.objects.values_list("code", flat=True)),
            ["SAL-BASE", "ANC", "INT", "HS", "ALF", "SCO", "ABS", "CNSS", "IPR", "SYN", "PRET",
             "PRET-BQ", "AVA", "LOG", "TRA", "CNSS-P"],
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

        self.assertEqual(RubriquePaie.objects.count(), 16)
        self.assertEqual(RubriquePaie.objects.get(code="SYN").libelle, "Syndicat")
        self.assertTrue(RubriquePaie.objects.filter(code="AVA").exists())
