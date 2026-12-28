"""CNSS numbers. See specs/2026-12-15-deductions (D1, D2; B3, P1, P2)."""

from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from apps.accounts.roles import AFFILIATION_CNSS_EDIT_PERMISSIONS
from apps.audit.models import EntreeAudit
from apps.referentiels.models import MotifSortie, TypeDocument

from .models import (
    CNSS_AGENT_FIXED,
    CNSS_FUTURE,
    CNSS_HELP,
    CNSS_PRIS,
    CNSS_UNIQUE,
    AffiliationCNSS,
    Contrat,
    Sortie,
)
from .test_access import PAIE_EDITORS, holders, member
from .test_affectations import D2015, agent, errors_of

JOUR = date(2021, 3, 1)


class AffiliationTests(TestCase):
    URL = "/admin/agents/affiliationcnss/"

    @classmethod
    def setUpTestData(cls):
        cls.agent = agent()
        cls.autre = agent("ARPTC/0002/2020", "Nsimba")

    def ligne(self, numero="01-234.5/67 A", jour=JOUR, agent=None):
        return AffiliationCNSS(agent=agent or self.agent, numero=numero, date_affiliation=jour)

    def test_the_number_is_trimmed_and_checked(self):
        row = self.ligne("  ab  12 ")
        row.save()
        self.assertEqual(str(row), "CNSS AB 12 depuis le 01/03/2021 — ARPTC/0001/2020")
        for numero in ("12", "ABCDE", "1" * 31, "12_345", "-123", "123-", "É1234"):
            with self.subTest(numero=numero):
                erreurs = errors_of(self.ligne(numero, agent=self.autre).full_clean)
                self.assertEqual(erreurs, {"numero": [CNSS_HELP]})
                with self.assertRaises(IntegrityError), transaction.atomic():
                    AffiliationCNSS._base_manager.bulk_create(
                        [self.ligne(numero, agent=self.autre)]
                    )
        self.ligne("01-234.5/67 A", agent=self.autre).full_clean()

    def test_one_per_agent_and_one_agent_per_number(self):
        row = self.ligne("AB 12")
        row.save()
        self.assertEqual(
            errors_of(self.ligne(" ab  12", agent=self.autre).full_clean)["numero"][0], CNSS_PRIS
        )
        self.assertEqual(errors_of(self.ligne("999").full_clean)["agent"][0], CNSS_UNIQUE)
        row.agent = self.autre
        self.assertEqual(errors_of(row.full_clean)["agent"], [CNSS_AGENT_FIXED])

    def test_the_day(self):
        demain = timezone.localdate() + timedelta(days=1)
        self.assertEqual(
            errors_of(self.ligne(jour=demain).full_clean), {"date_affiliation": [CNSS_FUTURE]}
        )
        dec = TypeDocument.objects.create(code="TDEC", nom="Décision", date_ouverture=D2015)
        motif = MotifSortie.objects.create(
            code="TDEM", nom="Démission", type_document=dec, date_ouverture=D2015
        )
        Contrat.objects.create(
            agent=self.agent, type_contrat=self.type_contrat(), date_debut=date(2020, 1, 1)
        )
        Sortie.objects.create(agent=self.agent, motif=motif, date_sortie=JOUR)
        self.ligne().full_clean()
        self.assertIn("date_affiliation", errors_of(self.ligne(jour=date(2021, 3, 2)).full_clean))

    def type_contrat(self):
        from apps.referentiels.models import TypeContrat

        return TypeContrat.objects.create(
            code="TCDI", nom="CDI", duree_determinee=False, periode_essai=False,
            date_ouverture=D2015,
        )  # fmt: skip

    def test_corrected_and_audited_but_never_deleted(self):
        row = self.ligne("111")
        row.save()
        row.numero, row.date_affiliation = "222", date(2022, 1, 1)
        row.save()
        entrees = EntreeAudit.objects.filter(table__model="affiliationcnss", objet_id=row.pk)
        self.assertEqual(
            list(entrees.order_by("pk").values_list("action", "module")),
            [("creation", "paie"), ("modification", "paie")],
        )
        with self.assertRaises(PermissionError):
            row.delete()

    def test_who_edits(self):
        self.assertEqual(len(AFFILIATION_CNSS_EDIT_PERMISSIONS), 3)
        for droit in AFFILIATION_CNSS_EDIT_PERMISSIONS:
            self.assertEqual(holders(droit), PAIE_EDITORS)
        self.assertFalse(Permission.objects.filter(codename="delete_affiliationcnss").exists())

        for nom, qui in (("Rémunération", self.agent),
                         ("Chef de service — Rémunération", self.autre)):  # fmt: skip
            user = member(f"u{qui.pk}", nom, is_staff=True)
            self.client.force_login(user)
            corps = {"agent": qui.pk, "numero": f" ab{qui.pk}1", "date_affiliation": "2021-03-01"}
            self.assertEqual(self.client.post(f"{self.URL}add/", corps).status_code, 302)
            row = AffiliationCNSS.objects.get(agent=qui)
            self.assertEqual((row.numero, row.cree_par), (f"AB{qui.pk}1", user))
            page = f"{self.URL}{row.pk}/change/"
            self.assertNotContains(self.client.get(page), 'name="agent"')
            corrige = {"numero": f"C{qui.pk}2", "date_affiliation": "2021-04-01"}
            self.assertEqual(self.client.post(page, corrige).status_code, 302)
            self.assertContains(self.client.get(self.URL), f"C{qui.pk}2")
        racine = get_user_model().objects.create_superuser("root", password="x")
        for compte in (user, racine):
            self.client.force_login(compte)
            suppression = self.client.post(f"{self.URL}{row.pk}/delete/", {"post": "yes"})
            self.assertEqual(suppression.status_code, 403)
        for n, nom in enumerate(("Gestion de carrière", "Auditeur", "Administrateur système",
                                 "Direction RH", "Social")):  # fmt: skip
            self.client.force_login(member(f"autre{n}", nom, is_staff=True))
            self.assertEqual(self.client.get(self.URL).status_code, 403, nom)
