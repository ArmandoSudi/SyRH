"""Sanctions and distinctions under the workflow and through the API. See
specs/2026-12-03-sanctions-distinctions (D12 to D15)."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.audit.models import EntreeAudit
from apps.referentiels.models import Cle, Parametre
from apps.validations import services
from apps.validations.models import StatutOperation as S
from apps.validations.models import TypeOperation
from apps.validations.testing import D2015

from .carriere_views import SANCTION_EN_VALIDATION
from .documents import create_document
from .models import PieceJointe, Sanction
from .test_access import member
from .test_sanctions import Base as SanctionBase
from .validation import ouvrir_operation

CARRIERE_READERS = ("Gestion de carrière", "Chef de service — Gestion de carrière",
                    "Direction RH", "Auditeur")  # fmt: skip
OTHER_READERS = ("Administration du personnel", "Rémunération", "Social", "Formation")


class Base(SanctionBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        Parametre.objects.create(cle=Cle.TAILLE_MAX_PIECE, valeur=10, date_ouverture=D2015)

    pieces = 0

    def piece(self, row):
        Base.pieces += 1
        content = b"%PDF-1.4 sanction " + str(Base.pieces).encode()
        document = create_document(row.agent, self.dec, SimpleUploadedFile("d.pdf", content))
        PieceJointe(document=document, evenement_objet=row).save()

    def api(self, user=None):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client

    def url(self, kind="sanctions", pk=None, agent=None):
        base = f"/api/agents/{(agent or self.juriste.agent).pk}/{kind}/"
        return f"{base}{pk}/" if pk else base

    def creer(self, kind="sanctions", user=None, **data):
        values = {
            "type": self.bla.pk,
            "date_effet": "2025-03-10",
            "motif": "Retards",
            "reference_decision": "DEC/SAN/4",
            "date_decision": "2025-03-01",
            **data,
        }
        return self.api(user or self.attache).post(self.url(kind), values, format="json")


class WorkflowTests(Base):
    def soumise(self, row):
        row.cree_par = row.modifie_par = self.attache
        row.full_clean()
        row.save()
        operation = ouvrir_operation(row, self.attache)
        with self.assertRaisesMessage(ValidationError, "Décision"):
            services.soumettre(operation, self.attache)
        self.piece(row)
        return services.soumettre(operation, self.attache)

    def test_a_sanction_is_approved_by_the_direction_rh(self):
        operation = self.soumise(self.sanction(agent=self.juriste.agent))
        self.assertEqual((operation.type_operation, operation.approbation_requise),
                         (TypeOperation.SANCTION, True))  # fmt: skip
        with self.assertRaises(PermissionDenied):
            services.valider(operation, self.attache)
        operation = services.valider(operation, self.chef_bureau)
        self.assertEqual(operation.statut, S.A_APPROUVER)
        self.assertEqual(services.valider(operation, self.directeur).statut, S.VALIDEE)

    def test_a_distinction_stops_at_the_superior(self):
        operation = self.soumise(self.distinction(agent=self.juriste.agent))
        self.assertEqual(operation.type_operation, TypeOperation.DISTINCTION)
        self.assertEqual(services.valider(operation, self.chef_bureau).statut, S.VALIDEE)


class ApiTests(Base):
    def test_create_read_correct_frozen(self):
        response = self.creer(type=self.ret.pk, taux_retenue=20, mois_retenue=3)
        self.assertEqual(response.status_code, 201, response.json())
        body = response.json()
        self.assertEqual((body["type_code"], body["retenue"], body["fin_retenue"],
                          body["operation"]["statut"]),
                         ("RET", True, "2025-06-10", "brouillon"))  # fmt: skip
        listed = self.api(self.attache).get(self.url()).json()
        self.assertEqual([r["id"] for r in listed], [body["id"]])
        ok = self.api(self.attache).patch(self.url(pk=body["id"]), {"taux_retenue": 30},
                                          format="json")  # fmt: skip
        self.assertEqual((ok.status_code, ok.json()["taux_retenue"]), (200, 30))
        row = Sanction.objects.get(pk=body["id"])
        self.piece(row)
        services.soumettre(row.operation, self.attache)
        frozen = self.api(self.attache).patch(self.url(pk=row.pk), {"taux_retenue": 40},
                                              format="json")  # fmt: skip
        self.assertEqual(frozen.json(), {"non_field_errors": [SANCTION_EN_VALIDATION]})

    def test_errors_in_french_on_their_field(self):
        missing = self.creer(type=self.ret.pk)
        self.assertEqual(missing.status_code, 400)
        self.assertEqual(missing.json()["taux_retenue"], ["Obligatoire pour ce type."])
        prime = self.creer("distinctions", type=self.prx.pk, montant=250000)
        self.assertEqual((prime.status_code, prime.json()["avec_montant"]), (201, True))

    def test_newest_first(self):
        self.creer("distinctions", type=self.fel.pk, date_effet="2025-01-10",
                   date_decision="2025-01-05")  # fmt: skip
        self.creer("distinctions", type=self.fel.pk)
        rows = self.api(self.attache).get(self.url("distinctions")).json()
        self.assertEqual([r["date_effet"] for r in rows], ["2025-03-10", "2025-01-10"])


class AccessTests(Base):
    def test_only_gestion_de_carriere_writes(self):
        for name in (*OTHER_READERS, "Direction RH", "Auditeur"):
            with self.subTest(name):
                user = member(f"w-{name}", name)
                for kind in ("sanctions", "distinctions"):
                    self.assertEqual(
                        self.api(user).post(self.url(kind), {}, format="json").status_code, 403
                    )

    def test_sanctions_read_by_carriere_readers_only(self):
        self.creer()
        self.creer("distinctions", type=self.fel.pk)
        for name in CARRIERE_READERS:
            with self.subTest(name):
                user = member(f"c-{name}", name)
                self.assertEqual(len(self.api(user).get(self.url()).json()), 1)
        for name in OTHER_READERS:
            with self.subTest(name):
                user = member(f"o-{name}", name)
                self.assertEqual(self.api(user).get(self.url()).status_code, 403)
                self.assertEqual(len(self.api(user).get(self.url("distinctions")).json()), 1)
        self.assertEqual(self.api().get(self.url()).status_code, 401)

    def test_the_timeline_hides_sanctions_from_other_readers(self):
        sanction = self.creer().json()
        self.creer("distinctions", type=self.fel.pk)
        timeline = f"/api/agents/{self.juriste.agent.pk}/evenements/"
        auditeur = member("aud", "Auditeur")
        social = member("soc", "Social", "Administration du personnel")
        kinds = {e["evenement"] for e in self.api(auditeur).get(timeline).json()}
        self.assertTrue({"sanction", "distinction"} <= kinds)
        kinds = {e["evenement"] for e in self.api(social).get(timeline).json()}
        self.assertIn("distinction", kinds)
        self.assertNotIn("sanction", kinds)
        attach = f"{timeline}sanction/{sanction['id']}/pieces/"
        self.assertEqual(
            self.api(social).post(attach, {"document": 1}, format="json").status_code, 404
        )

    def test_audited_with_the_author(self):
        pk = self.creer().json()["id"]
        rows = EntreeAudit.objects.filter(table__model="sanction", objet_id=pk)
        self.assertIn(("creation", self.attache.pk), set(rows.values_list("action", "auteur")))
