"""Absences under the workflow and through the API. See specs/2026-12-06-absences (D4, D9 to
D17)."""

from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.audit.models import EntreeAudit
from apps.referentiels.models import Cle, Parametre, TypeDocument
from apps.validations import services
from apps.validations.models import Operation, TypeOperation
from apps.validations.testing import D2015

from .absences import PAS_VALIDEE_ANNULER, PAS_VALIDEE_RACCOURCIR, PIECE_REQUISE
from .documents import create_document
from .models import Absence, PieceJointe
from .test_absences import Base as AbsenceBase
from .test_access import member

WRITERS = ("Administration du personnel", "Chef de service — Administration du personnel")
READERS = ("Gestion de carrière", "Rémunération", "Social", "Formation", "Direction RH",
           "Auditeur")  # fmt: skip


class Base(AbsenceBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        Parametre.objects.create(cle=Cle.TAILLE_MAX_PIECE, valeur=10, date_ouverture=D2015)
        cls.personnel = cls.personne("personnel", cls.bcar, cls.f_atb,
                                     "Administration du personnel")  # fmt: skip
        cls.sujet = cls.juriste.agent

    pieces = 0

    def document(self, type_document=None, agent=None):
        Base.pieces += 1
        content = b"%PDF-1.4 absence " + str(Base.pieces).encode()
        return create_document(agent or self.sujet, type_document or self.cmd,
                               SimpleUploadedFile("c.pdf", content))  # fmt: skip

    def api(self, user=None):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client

    def url(self, pk=None, action=None):
        base = f"/api/agents/{self.sujet.pk}/absences/"
        if pk:
            base = f"{base}{pk}/"
        return f"{base}{action}/" if action else base

    def creer(self, user=None, **data):
        values = {"type": self.maladie.pk, "date_debut": "2025-03-10", "date_fin": "2025-03-14",
                  "motif": "Grippe", **data}  # fmt: skip
        return self.api(user or self.personnel).post(self.url(), values, format="json")

    def validee(self, **data):
        response = self.creer(documents=[self.document().pk], **data)
        operation = Operation.objects.get(pk=response.json()["operation"]["id"])
        services.soumettre(operation, self.personnel)
        services.valider(operation, self.chef_bureau)
        return Absence.objects.get(pk=response.json()["id"])


class PieceTests(Base):
    """A2: the piece is needed to submit, not to save a draft."""

    def test_draft_without_its_piece_saved_submit_refused_until_attached(self):
        response = self.creer()
        self.assertEqual(response.status_code, 201, response.json())
        body = response.json()
        self.assertEqual((body["statut"], body["duree"], body["piece_exigee"], body["complet"]),
                         ("brouillon", 5, "TCMD", False))  # fmt: skip
        operation = Operation.objects.get(pk=body["operation"]["id"])
        self.assertEqual(operation.type_operation, TypeOperation.ABSENCE)
        with self.assertRaisesMessage(ValidationError, "Certificat médical"):
            services.soumettre(operation, self.personnel)
        row = Absence.objects.get(pk=body["id"])
        PieceJointe(document=self.document(), evenement_objet=row).save()
        self.assertEqual(services.soumettre(operation, self.personnel).statut, "soumise")

    def test_piece_attached_with_the_entry(self):
        body = self.creer(documents=[self.document().pk]).json()
        self.assertTrue(body["complet"])
        self.assertEqual(body["pieces"][0]["code"], "TCMD")

    def test_a_document_of_another_agent_refused(self):
        other = self.document(agent=self.attache.agent)
        response = self.creer(documents=[other.pk])
        self.assertEqual(response.status_code, 400)
        self.assertIn("documents", response.json())

    def test_type_without_piece_submits_without_one(self):
        body = self.creer(type=self.conge.pk).json()
        operation = Operation.objects.get(pk=body["operation"]["id"])
        self.assertEqual(services.soumettre(operation, self.personnel).statut, "soumise")


class CircuitTests(Base):
    """A3: the circuit, a type without validation, cancel and shorten."""

    def test_validated_by_the_superior_never_by_the_author(self):
        body = self.creer(documents=[self.document().pk]).json()
        operation = Operation.objects.get(pk=body["operation"]["id"])
        services.soumettre(operation, self.personnel)
        with self.assertRaises(PermissionDenied):
            services.valider(operation, self.personnel)
        services.valider(operation, self.chef_bureau)
        rows = self.api(self.personnel).get(self.url()).json()
        self.assertEqual(rows[0]["statut"], "validee")

    def test_rejected_then_corrected_and_resubmitted(self):
        body = self.creer(documents=[self.document().pk]).json()
        operation = Operation.objects.get(pk=body["operation"]["id"])
        services.soumettre(operation, self.personnel)
        services.rejeter(operation, self.chef_bureau, "Dates à revoir avec le service.")
        row = self.api(self.personnel).get(self.url()).json()[0]
        self.assertEqual((row["statut"], row["operation"]["dernier_motif"]),
                         ("rejetee", "Dates à revoir avec le service."))  # fmt: skip
        response = self.api(self.personnel).patch(
            self.url(body["id"]), {"date_fin": "2025-03-12"}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.json())
        self.assertEqual(response.json()["duree"], 3)
        self.assertEqual(services.soumettre(operation, self.personnel).statut, "soumise")
        refused = self.api(self.personnel).patch(self.url(body["id"]), {"motif": "X"},
                                                 format="json")  # fmt: skip
        self.assertEqual(refused.status_code, 400)

    def test_errors_on_their_fields_in_french(self):
        self.creer(type=self.conge.pk)
        response = self.creer(type=self.circ.pk, date_debut="2025-03-12", date_fin="2025-03-20")
        self.assertEqual(response.status_code, 400)
        errors = response.json()
        self.assertIn("déjà absent", errors["date_debut"][0])
        self.assertIn("5 jours au plus", errors["date_fin"][0])

    def test_type_without_validation_validated_at_once_after_the_same_checks(self):
        self.libre.type_document = self.cmd
        self.libre.save()
        refused = self.creer(type=self.libre.pk)
        self.assertEqual(refused.status_code, 400)
        self.assertEqual(refused.json()["documents"],
                         [PIECE_REQUISE.format(type="Absence autorisée",
                                               piece="Certificat médical")])  # fmt: skip
        self.assertFalse(Absence.objects.exists())
        body = self.creer(type=self.libre.pk, documents=[self.document().pk]).json()
        self.assertEqual((body["statut"], body["operation"]), ("validee", None))
        self.assertTrue(body["complet"])

    def test_cancel_a_validated_absence_with_a_reason(self):
        draft = self.creer(type=self.conge.pk, date_debut="2025-04-01",
                           date_fin="2025-04-02").json()  # fmt: skip
        refused = self.api(self.personnel).post(
            self.url(draft["id"], "annulation"), {"motif_annulation": "Erreur"}, format="json"
        )
        self.assertEqual(refused.json()["non_field_errors"], [PAS_VALIDEE_ANNULER])
        row = self.validee()
        no_reason = self.api(self.personnel).post(self.url(row.pk, "annulation"), {},
                                                  format="json")  # fmt: skip
        self.assertIn("motif_annulation", no_reason.json())
        response = self.api(self.personnel).post(self.url(row.pk, "annulation"),
                                                 {"motif_annulation": "Saisie en double"},
                                                 format="json")  # fmt: skip
        self.assertEqual(response.status_code, 200, response.json())
        self.assertEqual((response.json()["statut"], response.json()["motif_annulation"]),
                         ("annulee", "Saisie en double"))  # fmt: skip
        row.refresh_from_db()
        self.assertEqual(row.annule_par, self.personnel)
        entry = EntreeAudit.objects.filter(table__model="absence", objet_id=row.pk,
                                           action="modification").last()  # fmt: skip
        self.assertEqual(entry.auteur, self.personnel)
        # Its days are free again.
        self.assertEqual(self.creer(type=self.conge.pk).status_code, 201)

    def test_shorten_a_validated_absence_to_its_actual_end(self):
        row = self.validee()
        outside = self.api(self.personnel).post(self.url(row.pk, "raccourci"),
                                                {"date_fin_reelle": "2025-03-14"},
                                                format="json")  # fmt: skip
        self.assertIn("date_fin_reelle", outside.json())
        response = self.api(self.personnel).post(self.url(row.pk, "raccourci"),
                                                 {"date_fin_reelle": "2025-03-11"},
                                                 format="json")  # fmt: skip
        self.assertEqual(response.status_code, 200, response.json())
        body = response.json()
        self.assertEqual((body["date_fin"], body["date_fin_reelle"], body["duree"]),
                         ("2025-03-14", "2025-03-11", 2))  # fmt: skip
        self.assertTrue(
            EntreeAudit.objects.filter(
                table__model="absence", objet_id=row.pk, action="modification"
            ).exists()
        )
        self.assertEqual(self.creer(type=self.conge.pk, date_debut="2025-03-12").status_code, 201)

    def test_shorten_refused_on_a_draft(self):
        draft = self.creer().json()
        response = self.api(self.personnel).post(self.url(draft["id"], "raccourci"),
                                                 {"date_fin_reelle": "2025-03-11"},
                                                 format="json")  # fmt: skip
        self.assertEqual(response.json()["non_field_errors"], [PAS_VALIDEE_RACCOURCIR])

    def test_never_deleted(self):
        body = self.creer().json()
        self.assertEqual(self.api(self.personnel).delete(self.url(body["id"])).status_code, 405)


class AccessTests(Base):
    """A5: who writes, who reads, the confidential certificat."""

    def test_only_administration_du_personnel_writes(self):
        for i, group in enumerate(WRITERS):
            with self.subTest(group):
                user = member(f"w{i}", group, agent=self.agent(f"W{i}"))
                self.assertEqual(self.creer(user, date_debut=f"2025-0{5 + i}-01",
                                            date_fin=f"2025-0{5 + i}-02").status_code,
                                 201)  # fmt: skip
        row = Absence.objects.first()
        for i, group in enumerate(READERS):
            with self.subTest(group):
                user = member(f"r{i}", group)
                self.assertEqual(self.creer(user).status_code, 403)
                self.assertEqual(
                    self.api(user)
                    .patch(self.url(row.pk), {"motif": "X"}, format="json")
                    .status_code,
                    403,
                )
                self.assertEqual(
                    self.api(user)
                    .post(self.url(row.pk, "annulation"), {"motif_annulation": "X"}, format="json")
                    .status_code,
                    403,
                )
        self.assertEqual(self.api().get(self.url()).status_code, 401)

    def test_anonymous_refused(self):
        self.assertEqual(self.api().post(self.url(), {}, format="json").status_code, 401)
        self.assertEqual(self.api().get("/api/agents/absences/").status_code, 401)

    def test_agent_file_readers_read_on_the_fiche_and_the_page(self):
        self.creer()
        for i, group in enumerate(READERS):
            with self.subTest(group):
                user = member(f"r{i}", group)
                self.assertEqual(len(self.api(user).get(self.url()).json()), 1)
                page = self.api(user).get("/api/agents/absences/").json()
                self.assertEqual(page["count"], 1)

    def test_a_confidential_certificat_opens_only_for_its_groups(self):
        TypeDocument.objects.filter(pk=self.cmd.pk).update_audited(None, confidentiel=True)
        self.cmd.refresh_from_db()
        self.cmd.set_groupes(Group.objects.filter(name="Social"))
        self.creer(documents=[self.document().pk])
        social = member("soc", "Social")
        piece = self.api(social).get(self.url()).json()[0]["pieces"][0]
        self.assertEqual((len(piece["documents"]), piece["confidentielles"]), (1, 0))
        remuneration = member("rem", "Rémunération")
        row = self.api(remuneration).get(self.url()).json()[0]
        self.assertEqual((len(row["pieces"][0]["documents"]), row["pieces"][0]["confidentielles"]),
                         (0, 1))  # fmt: skip
        self.assertTrue(row["complet"])


class ListeTests(Base):
    """D17: the page's filters."""

    def test_filters_agent_type_service_period_status(self):
        self.creer()  # maladie, draft, juriste in BCAR
        self.validee(date_debut="2025-05-05", date_fin="2025-05-06")
        other = self.sujet
        self.sujet = self.attache_baut.agent
        self.creer(type=self.conge.pk, date_debut="2025-06-02", date_fin="2025-06-03")
        self.sujet = other
        api = self.api(self.personnel)

        def count(**params):
            response = api.get("/api/agents/absences/", params)
            self.assertEqual(response.status_code, 200, response.json())
            return response.json()["count"]

        self.assertEqual(count(), 3)
        self.assertEqual(count(agent=self.sujet.pk), 2)
        self.assertEqual(count(q="attache_baut"), 1)
        self.assertEqual(count(type=self.conge.pk), 1)
        self.assertEqual(count(unite=self.baut.pk), 1)
        self.assertEqual(count(unite=self.scar.pk), 3)
        self.assertEqual(count(du="2025-05-06", au="2025-06-30"), 2)
        self.assertEqual(count(statut="validee"), 1)
        self.assertEqual(count(statut="brouillon"), 2)
        first = api.get("/api/agents/absences/").json()["results"][0]
        self.assertEqual((first["matricule"], first["unite_nom"]),
                         (self.attache_baut.agent.matricule, "Unité BAUT"))  # fmt: skip
        bad = api.get("/api/agents/absences/", {"du": "2025-06-01", "au": "2025-05-01"})
        self.assertIn("au", bad.json())
