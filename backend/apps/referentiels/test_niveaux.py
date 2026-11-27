"""Hierarchical level of a function. See specs/2026-11-26-validation-workflow (D1)."""

from django.db import IntegrityError

from .models import Fonction, NiveauHierarchique
from .test_edition import FONCTIONS, EditionTestCase
from .test_fonctions import RESP, fonction, raw


class NiveauTests(EditionTestCase):
    def test_optional_and_labelled(self):
        cb = fonction("CB", "Chef de bureau", RESP)
        self.assertIsNone(cb.niveau_hierarchique)
        cb.niveau_hierarchique = NiveauHierarchique.CHEF_BUREAU
        cb.save()
        cb.refresh_from_db()
        self.assertEqual(cb.get_niveau_hierarchique_display(), "Chef de bureau")

    def test_levels_are_ordered_highest_first(self):
        levels = [NiveauHierarchique.DIRECTEUR, NiveauHierarchique.CHEF_SERVICE,
                  NiveauHierarchique.CHEF_BUREAU, NiveauHierarchique.ATTACHE_BUREAU]  # fmt: skip
        self.assertEqual(levels, sorted(levels, reverse=True))

    def test_unknown_level_refused_by_the_database(self):
        with self.assertRaises(IntegrityError):
            raw(code="X9", niveau_hierarchique=7)

    def test_read_and_written_through_the_api(self):
        api = self.client_for(self.carriere)
        data = {"code": "dir", "nom": "Directeur", "nature": "responsabilite",
                "niveau_hierarchique": 4, "date_ouverture": "2015-01-01"}  # fmt: skip
        body = api.post(FONCTIONS, data, format="json").json()
        self.assertEqual(
            (body["niveau_hierarchique"], body["niveau_hierarchique_libelle"]), (4, "Directeur")
        )
        row = Fonction.objects.get(pk=body["id"])
        response = api.patch(f"{FONCTIONS}{row.pk}/", {"niveau_hierarchique": None}, format="json")
        self.assertEqual(response.status_code, 200, response.json())
        self.assertIsNone(response.json()["niveau_hierarchique"])
        refused = api.patch(f"{FONCTIONS}{row.pk}/", {"niveau_hierarchique": 9}, format="json")
        self.assertEqual(refused.status_code, 400)
