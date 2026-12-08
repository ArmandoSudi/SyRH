"""Overtime rates and parameters. See specs/2026-12-07-overtime (D1, D3 to D5)."""

from datetime import date

from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.audit.models import EntreeAudit

from .models import MAJORATION_EN_DOUBLE, Cle, MajorationHeures, Parametre, ParametreManquant
from .test_edition import EditionTestCase

URL = "/api/referentiels/majorations-heures/"
D2026 = date(2026, 1, 1)


class ParametresHeuresTests(TestCase):
    def test_the_night_is_seeded_and_the_ceiling_is_not(self):
        self.assertEqual(Parametre.valeur_au(Cle.NUIT_DEBUT, date(2016, 3, 1)), 19)
        self.assertEqual(Parametre.valeur_au(Cle.NUIT_FIN, date(2016, 3, 1)), 5)
        with self.assertRaises(ParametreManquant):
            Parametre.valeur_au(Cle.PLAFOND_HEURES_SUP, date(2026, 3, 1))


class MajorationTests(TestCase):
    def test_none_is_seeded_and_none_is_deleted(self):
        self.assertFalse(MajorationHeures.objects.exists())
        self.assertNotIn("delete", MajorationHeures._meta.default_permissions)

    def test_one_rate_per_band_at_a_time(self):
        MajorationHeures.objects.create(tranche="nuit", taux=25, date_ouverture=D2026)
        with self.assertRaises(ValidationError) as ctx:
            MajorationHeures(tranche="nuit", taux=50, date_ouverture=D2026).full_clean()
        self.assertIn(MAJORATION_EN_DOUBLE, ctx.exception.messages)
        MajorationHeures(tranche="jour", taux=0, date_ouverture=D2026).full_clean()

    def test_the_rate_stays_within_its_bounds(self):
        MajorationHeures(tranche="nuit", taux=300, date_ouverture=D2026).full_clean()
        with self.assertRaises(ValidationError):
            MajorationHeures(tranche="nuit", taux=301, date_ouverture=D2026).full_clean()


class MajorationApiTests(EditionTestCase):
    def donnees(self, **changes):
        return {"tranche": "repos", "taux": 60, "date_ouverture": "2026-01-01", **changes}

    def test_editor_adds_and_replaces_a_rate_from_a_date(self):
        client = self.client_for(self.carriere)
        response = client.post(URL, self.donnees(), format="json")
        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(response.json()["tranche_libelle"], "Repos hebdomadaire")
        self.assertEqual(
            EntreeAudit.objects.get(objet_libelle="Repos hebdomadaire : 60 %").auteur,
            self.carriere,
        )
        pk = response.json()["id"]
        response = client.post(f"{URL}{pk}/successeur/", {"date_effet": "2026-07-01", "taux": 100},
                               format="json")  # fmt: skip
        self.assertEqual(response.status_code, 201, response.json())
        for jour, taux in (("2026-06-30", 60), ("2026-07-01", 100)):
            rows = client.get(f"{URL}?date={jour}").json()
            self.assertEqual([row["taux"] for row in rows], [taux])

    def test_others_read_but_cannot_write_and_nobody_deletes(self):
        row = MajorationHeures.objects.create(tranche="nuit", taux=25, date_ouverture=D2026)
        lecteur = self.client_for(self.remuneration)
        self.assertEqual(lecteur.get(URL).status_code, 200)
        self.assertEqual(lecteur.post(URL, self.donnees(), format="json").status_code, 403)
        self.assertEqual(self.client_for(self.carriere).delete(f"{URL}{row.pk}/").status_code, 405)
