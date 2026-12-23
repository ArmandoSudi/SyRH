"""Hospitals and providers. See specs/2026-12-23-hospitals-providers/validation.md."""

from datetime import date, timedelta
from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from apps.audit.models import EntreeAudit
from apps.referentiels.test_access import member

from .models import (
    CODE_PRIS,
    DOUBLON,
    FIN_AVANT_DEBUT,
    PHONE_HELP,
    PRESTATAIRE_FIXE,
    Convention,
    EtatConvention,
    Prestataire,
    TypePrestataire,
)

URL = "/api/social/prestataires/"
CONVENTIONS = "/api/social/conventions/"
J = date(2026, 6, 15)
UN_JOUR = timedelta(days=1)


def prestataire(code="HGK", nom="Hôpital du Fleuve", type="hopital", ville="Kinshasa", **autres):
    return Prestataire.objects.create(code=code, nom=nom, type=type, ville=ville, **autres)


def convention(de, debut, fin=None, **autres):
    return Convention.objects.create(prestataire=de, date_debut=debut, date_fin=fin, **autres)


def erreurs(obj) -> dict:
    try:
        obj.full_clean()
    except ValidationError as error:
        return error.message_dict
    return {}


class PrestataireTests(TestCase):
    def refuse(self, contrainte, *rows):
        """The database itself refuses, without save() nor full_clean()."""
        with self.assertRaisesMessage(IntegrityError, contrainte), transaction.atomic():
            type(rows[0]).objects.bulk_create(rows)

    def brut(self, **valeurs):
        base = {"type": "hopital", "code": "X", "nom": "X", "ville": "Kinshasa"}
        return Prestataire(**{**base, **valeurs})

    def test_required_fields_and_known_type(self):  # A1
        self.assertEqual(set(erreurs(Prestataire())), {"type", "code", "nom", "ville"})
        self.assertIn("type", erreurs(self.brut(type="clinique")))
        self.assertEqual(erreurs(self.brut()), {})
        self.refuse("prestataire_type_connu", self.brut(type="clinique"))
        for champ in ("nom", "ville", "code"):
            with self.subTest(champ):
                self.refuse("prestataire_renseigne", self.brut(**{champ: " "}))

    def test_code_in_capitals_and_never_given_twice(self):  # A2
        ancien = prestataire(" hgk ")
        convention(ancien, date(2020, 1, 1), date(2020, 12, 31))
        self.assertEqual(ancien.code, "HGK")
        self.assertEqual(erreurs(self.brut(code="hgk", nom="Autre"))["code"], [CODE_PRIS])
        self.refuse("code", self.brut(code="HGK", nom="Autre"))
        self.refuse("prestataire_code_en_capitales", self.brut(code="hgk", nom="Autre"))

    def test_same_name_type_and_town(self):  # A3
        prestataire()
        double = self.brut(nom="  hôpital  du FLEUVE", ville="kinshasa ")
        self.assertEqual(erreurs(double)["__all__"], [DOUBLON])
        self.refuse("prestataire_nom_unique", self.brut(nom="HÔPITAL DU FLEUVE", ville="KINSHASA"))
        self.assertEqual(erreurs(self.brut(nom="Hôpital du Fleuve", ville="Matadi")), {})
        self.assertEqual(erreurs(self.brut(nom="Hôpital du Fleuve", type="pharmacie")), {})

    def test_phone_and_email(self):  # A4
        self.assertEqual(erreurs(self.brut(telephone="abc"))["telephone"], [PHONE_HELP])
        self.assertIn("courriel", erreurs(self.brut(courriel="pas une adresse")))
        self.refuse("prestataire_telephone_valide", self.brut(telephone="12"))
        bon = self.brut(telephone=" +243  81 000 0000 ", courriel="Accueil@Hopital.example")
        self.assertEqual(erreurs(bon), {})
        self.assertEqual((bon.telephone, bon.courriel),
                         ("+243 81 000 0000", "accueil@hopital.example"))  # fmt: skip

    def test_nothing_is_deleted(self):  # A10
        row = convention(prestataire(), J)
        for obj in (row, row.prestataire):
            with self.assertRaises(PermissionError):
                obj.delete()
        droits = Permission.objects.filter(content_type__app_label="social")
        self.assertFalse(droits.filter(codename__startswith="delete").exists())


class ConventionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.hopital = prestataire()

    def nouvelle(self, debut, fin=None, de=None):
        return Convention(prestataire=de or self.hopital, date_debut=debut, date_fin=fin)

    def test_covers_its_first_and_last_day(self):  # A5
        row = convention(self.hopital, J, J + 9 * UN_JOUR)
        attendu = {J - UN_JOUR: None, J: row, J + 9 * UN_JOUR: row, J + 10 * UN_JOUR: None}
        for jour, couvre in attendu.items():
            with self.subTest(jour):
                self.assertEqual(self.hopital.convention_au(jour), couvre)

    def test_without_an_end_it_goes_on(self):  # A5
        row = convention(self.hopital, J)
        self.assertEqual(self.hopital.convention_au(date(2099, 1, 1)), row)

    def test_end_before_start(self):  # A6
        self.assertEqual(erreurs(self.nouvelle(J, J - UN_JOUR)), {"date_fin": [FIN_AVANT_DEBUT]})
        self.assertEqual(erreurs(self.nouvelle(J, J)), {})
        with self.assertRaises(IntegrityError), transaction.atomic():
            Convention.objects.bulk_create([self.nouvelle(J, J - UN_JOUR)])

    def test_two_agreements_never_share_a_day(self):  # A7
        convention(self.hopital, J, J + 9 * UN_JOUR)
        commun = self.nouvelle(J + 9 * UN_JOUR)
        self.assertEqual(
            erreurs(commun)["date_debut"],
            ["Ce prestataire a déjà une convention du 15/06/2026 au 24/06/2026."],
        )
        with (
            self.assertRaisesMessage(IntegrityError, "convention_sans_chevauchement"),
            transaction.atomic(),
        ):
            Convention.objects.bulk_create([commun])
        self.assertEqual(erreurs(self.nouvelle(J + 10 * UN_JOUR)), {})
        self.assertEqual(erreurs(self.nouvelle(J - 9 * UN_JOUR, J - UN_JOUR)), {})
        autre = prestataire("PHA", "Pharmacie", "pharmacie")
        self.assertEqual(erreurs(self.nouvelle(J, de=autre)), {})

    def test_renewal_while_the_current_one_has_no_end(self):  # A8
        actuelle = convention(self.hopital, J)
        self.assertEqual(
            erreurs(self.nouvelle(J + 30 * UN_JOUR))["date_debut"],
            ["La convention depuis le 15/06/2026 n'a pas de date de fin : "
             "donnez-lui-en une d'abord."],
        )  # fmt: skip
        # Entered backwards, the one without an end is not to blame.
        self.assertIn("a déjà", erreurs(self.nouvelle(J - UN_JOUR))["date_debut"][0])
        self.assertEqual(erreurs(actuelle), {})  # it does not collide with itself

    def test_states(self):  # A9
        self.assertEqual(self.hopital.etat(J), "aucune")
        convention(self.hopital, J, J + 9 * UN_JOUR)
        cas = {-1: "a_venir", 0: "en_vigueur", 9: "en_vigueur", 10: "terminee"}
        for jours, etat in cas.items():
            with self.subTest(jours):
                self.assertEqual(self.hopital.etat(J + jours * UN_JOUR), etat)
        # Between two agreements, the next one counts.
        convention(self.hopital, J + 20 * UN_JOUR)
        self.assertEqual(self.hopital.etat(J + 15 * UN_JOUR), "a_venir")
        self.assertEqual(self.hopital.etat(J + 20 * UN_JOUR), "en_vigueur")

    def test_cannot_change_provider(self):  # A10
        row = convention(self.hopital, J)
        row.prestataire = prestataire("PHA", "Pharmacie", "pharmacie")
        self.assertEqual(erreurs(row)["prestataire"], [PRESTATAIRE_FIXE])


class ApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.social = member("social", "Social")
        cls.chef = member("chef", "Chef de service — Social")
        cls.drh = member("drh", "Direction RH")
        cls.auditeur = member("auditeur", "Auditeur")
        cls.hopital = prestataire(telephone="+243 81 000 0000")

    def api(self, user=None):
        client = APIClient()
        if user is not None:
            client.force_login(user)
        return client

    def corps(self, **autres):
        base = {"type": "pharmacie", "code": "phm", "nom": "Pharmacie", "ville": "Kinshasa"}
        return {**base, **autres}

    def test_who_reads_and_writes(self):  # section 3
        autres = [
            member(f"autre{i}", groupe)
            for i, groupe in enumerate(
                (
                    "Gestion de carrière",
                    "Administration du personnel",
                    "Rémunération",
                    "Formation",
                    "Chef de service — Rémunération",
                    "Administrateur système",
                )  # fmt: skip
            )
        ]
        personne = member("personne")
        cas = [(None, 401, 401, 401), (self.social, 200, 201, 200), (self.chef, 200, 201, 200),
               (self.drh, 200, 403, 403), (self.auditeur, 403, 403, 403),
               (personne, 403, 403, 403), *((a, 403, 403, 403) for a in autres)]  # fmt: skip
        un = f"{URL}{self.hopital.pk}/"
        for i, (user, lit, cree, corrige) in enumerate(cas):
            with self.subTest(user=user):
                api = self.api(user)
                nouveau = self.corps(code=f"P{i}", nom=f"Pharmacie {i}")
                debut = J + 10 * i * UN_JOUR
                accord = {"prestataire": self.hopital.pk, "date_debut": debut,
                          "date_fin": debut}  # fmt: skip
                self.assertEqual(api.get(URL).status_code, lit)
                self.assertEqual(api.get(un).status_code, lit)
                self.assertEqual(api.post(URL, nouveau, format="json").status_code, cree)
                self.assertEqual(api.post(CONVENTIONS, accord, format="json").status_code, cree)
                self.assertEqual(
                    api.patch(un, {"contact": "Accueil"}, format="json").status_code, corrige
                )

    def test_no_put_nor_delete(self):  # A10
        row = convention(self.hopital, J)
        for url in (f"{URL}{self.hopital.pk}/", f"{CONVENTIONS}{row.pk}/"):
            for methode in ("put", "delete"):
                with self.subTest(url, methode=methode):
                    reponse = getattr(self.api(self.social), methode)(url, {}, format="json")
                    self.assertEqual(reponse.status_code, 405)

    def test_list_and_card(self):
        prestataire("ANA", "Analyses", "laboratoire")
        convention(self.hopital, date(2020, 1, 1), date(2020, 12, 31), numero="C/1")
        convention(self.hopital, date(2021, 1, 1), numero="C/2")
        liste = self.api(self.drh).get(URL).json()
        self.assertEqual([p["code"] for p in liste], ["ANA", "HGK"])
        self.assertEqual((liste[0]["etat"], liste[0]["conventions"]), ("aucune", []))
        hopital = liste[1]
        self.assertEqual((hopital["type_libelle"], hopital["etat_libelle"]),
                         ("Hôpital", "En vigueur"))  # fmt: skip
        self.assertEqual([(c["numero"], c["etat"]) for c in hopital["conventions"]],
                         [("C/2", "en_vigueur"), ("C/1", "terminee")])  # fmt: skip
        self.assertEqual(self.api(self.drh).get(f"{URL}{self.hopital.pk}/").json(), hopital)

    def test_provider_with_its_first_agreement(self):  # A11
        api = self.api(self.social)
        accord = {"numero": "C/9", "date_debut": "2026-01-01", "date_fin": None}
        reponse = api.post(URL, self.corps(convention=accord), format="json")
        self.assertEqual(reponse.status_code, 201, reponse.content)
        self.assertEqual(reponse.json()["conventions"][0]["numero"], "C/9")
        row = Convention.objects.get()
        self.assertEqual((row.prestataire.code, row.cree_par), ("PHM", self.social))

        accord = {"date_debut": "2026-01-02", "date_fin": "2026-01-01"}
        corps = self.corps(code="Z", nom="Autre", convention=accord)
        reponse = api.post(URL, corps, format="json")
        self.assertEqual(reponse.json(), {"convention": {"date_fin": [FIN_AVANT_DEBUT]}})
        # What is wrong on both sides comes back at once.
        reponse = api.post(URL, {**corps, "code": "hgk", "telephone": "1"}, format="json")
        self.assertEqual(set(reponse.json()), {"code", "telephone", "convention"})
        self.assertFalse(Prestataire.objects.filter(code="Z").exists())

        corps = self.corps(code="Z", nom="Autre", convention=None)
        self.assertEqual(api.post(URL, corps, format="json").json()["etat"], "aucune")

    def test_nothing_is_left_when_the_agreement_fails(self):  # A11
        accord = {"date_debut": "2026-01-01"}
        with (
            patch.object(Convention.objects, "create", side_effect=IntegrityError),
            self.assertRaises(IntegrityError),
        ):
            self.api(self.social).post(URL, self.corps(convention=accord), format="json")
        self.assertFalse(Prestataire.objects.filter(code="PHM").exists())

    def test_errors_beside_their_field(self):  # A2, A3, A4, A8
        api = self.api(self.social)
        self.assertEqual(api.post(URL, self.corps(code="hgk"), format="json").json(),
                         {"code": [CODE_PRIS]})  # fmt: skip
        self.assertEqual(api.post(URL, self.corps(telephone="1"), format="json").json(),
                         {"telephone": [PHONE_HELP]})  # fmt: skip
        double = self.corps(type="hopital", nom="hôpital du fleuve")
        self.assertEqual(api.post(URL, double, format="json").json(),
                         {"non_field_errors": [DOUBLON]})  # fmt: skip
        convention(self.hopital, J)
        suite = {"prestataire": self.hopital.pk, "date_debut": "2027-01-01"}
        reponse = api.post(CONVENTIONS, suite, format="json")
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("donnez-lui-en une d'abord", reponse.json()["date_debut"][0])

    def test_corrections_and_an_earlier_end(self):  # D5, D10
        api = self.api(self.chef)
        row = convention(self.hopital, date(2020, 1, 1))
        reponse = api.patch(f"{CONVENTIONS}{row.pk}/", {"date_fin": "2020-06-30"}, format="json")
        self.assertEqual((reponse.status_code, reponse.json()["etat"]), (200, "terminee"))
        un = f"{URL}{self.hopital.pk}/"
        # An agreement sent with a correction is not read.
        corps = {"nom": "Hôpital Neuf", "convention": {"date_debut": "2026-01-01"}}
        self.assertEqual(api.patch(un, corps, format="json").json()["nom"], "Hôpital Neuf")
        self.assertEqual(Convention.objects.count(), 1)
        autre = prestataire("PHA", "Pharmacie", "pharmacie")
        reponse = api.patch(f"{CONVENTIONS}{row.pk}/", {"prestataire": autre.pk}, format="json")
        self.assertEqual(reponse.json(), {"prestataire": [PRESTATAIRE_FIXE]})

    def test_audit(self):  # A12
        api = self.api(self.social)
        accord = {"date_debut": "2026-01-01"}
        cree = api.post(URL, self.corps(convention=accord), format="json").json()
        api.patch(f"{URL}{cree['id']}/", {"ville": "Matadi"}, format="json")
        entrees = EntreeAudit.objects.filter(module="social", auteur=self.social)
        self.assertEqual(entrees.count(), 3)
        lues = self.api(self.drh).get("/api/audit/entrees/?module=social")
        self.assertIn("PHM — Pharmacie", lues.content.decode())
        refus = self.api(self.auditeur).get("/api/audit/entrees/?module=social")
        self.assertNotIn("PHM — Pharmacie", refus.content.decode())

    def test_queries_do_not_grow(self):  # A13
        api = self.api(self.drh)
        convention(self.hopital, J)
        with CaptureQueriesContext(connection) as avant:
            api.get(URL)
        for i in range(10):
            convention(prestataire(f"P{i}", f"Pharmacie {i}", "pharmacie"), J)
        with self.assertNumQueries(len(avant)):
            self.assertEqual(len(api.get(URL).json()), 11)


class DemoTests(TestCase):  # A15
    def lancer(self):
        sortie = StringIO()
        call_command("create_demo_prestataires", stdout=sortie)
        return sortie.getvalue()

    def test_refused_without_debug(self):
        with self.assertRaises(CommandError):
            self.lancer()
        self.assertFalse(Prestataire.objects.exists())

    @override_settings(DEBUG=True)
    def test_every_type_and_state_then_nothing_new(self):
        self.assertIn("8 créés", self.lancer())
        rows = list(Prestataire.objects.prefetch_related("conventions"))
        self.assertEqual({p.type for p in rows}, set(TypePrestataire.values))
        self.assertEqual({p.etat() for p in rows}, set(EtatConvention))
        self.assertEqual(max(p.conventions.count() for p in rows), 2)
        for row in [*rows, *Convention.objects.all()]:
            self.assertEqual(erreurs(row), {})
        avant = EntreeAudit.objects.count()
        self.assertIn("0 créés", self.lancer())
        self.assertEqual(EntreeAudit.objects.count(), avant)
