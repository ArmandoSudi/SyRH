"""The agent's events under the validation workflow. See specs/2026-11-26-validation-workflow
(D12 to D17)."""

from datetime import date

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, connection, transaction
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from apps.referentiels.models import (
    Categorie,
    Cle,
    Grade,
    Parametre,
    PieceRequise,
    TypeContrat,
    TypeDocument,
)
from apps.validations import services
from apps.validations.models import Operation
from apps.validations.models import StatutOperation as S
from apps.validations.testing import D2015, Hierarchie

from .documents import create_document
from .durees import anciennete_au
from .models import (
    EN_VALIDATION_MSG,
    PIECES_FIGEES,
    Affectation,
    Agent,
    Classement,
    Contrat,
    PieceJointe,
    StatutAgent,
)
from .test_classements import echelon
from .validation import ouvrir_engagement, ouvrir_operation

TODAY = timezone.localdate()
D2026 = date(2026, 1, 5)


class Base(Hierarchie):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cat = Categorie.objects.create(code="A", nom="Cadres", rang=3, date_ouverture=D2015)
        grade = Grade.objects.create(code="A1", nom="Attaché 1", categorie=cat, rang=1,
                                     date_ouverture=D2015)  # fmt: skip
        cls.e1 = echelon(grade, 1)

    def embauche(self, auteur=None, debut=D2026):
        """A hiring entered by the attaché, as POST /api/agents/ does it."""
        auteur = auteur or self.attache
        agent = self.agent("Nouveau")
        operation = ouvrir_engagement(agent, auteur)
        authors = {"cree_par": auteur, "modifie_par": auteur, "operation": operation}
        Contrat.objects.create(agent=agent, type_contrat=self.cdi, date_debut=debut, **authors)
        Affectation.objects.create(agent=agent, unite=self.bcar, fonction=self.f_atb,
                                   date_effet=debut, **authors)  # fmt: skip
        Classement.objects.create(agent=agent, echelon=self.e1, date_effet=debut, **authors)
        return agent, operation

    def statut(self, agent, jour=TODAY):
        annotated = Agent.objects.with_statut(jour).get(pk=agent.pk).statut
        self.assertEqual(annotated, Agent.objects.get(pk=agent.pk).statut_au(jour))
        return annotated

    def valider(self, operation):
        """Submit as the author, then validate and approve along the circuit."""
        operation = services.soumettre(operation, operation.auteur)
        operation = services.valider(operation, self.chef_bureau)
        if operation.statut == S.A_APPROUVER:
            operation = services.valider(operation, self.directeur)
        return operation


class InForceTests(Base):
    def test_a_draft_hiring_is_not_in_force(self):
        agent, operation = self.embauche()
        self.assertEqual(self.statut(agent), StatutAgent.EN_VALIDATION)
        agent = Agent.objects.get(pk=agent.pk)
        self.assertIsNone(agent.date_engagement)
        self.assertIsNone(agent.contrat_au(TODAY))
        self.assertIsNone(agent.affectation_au(TODAY))
        self.assertIsNone(anciennete_au(agent, TODAY))

    def test_validated_hiring_is_in_force(self):
        agent, operation = self.embauche()
        self.assertEqual(self.valider(operation).statut, S.VALIDEE)
        self.assertEqual(self.statut(agent), StatutAgent.ACTIF)
        agent = Agent.objects.get(pk=agent.pk)
        self.assertEqual(agent.date_engagement, D2026)
        self.assertEqual(agent.affectation_au(TODAY).unite, self.bcar)
        self.assertIsNotNone(anciennete_au(agent, TODAY))

    def test_a_rejected_hiring_stays_out(self):
        agent, operation = self.embauche()
        operation = services.soumettre(operation, self.attache)
        services.rejeter(operation, self.chef_bureau, "Le contrat n'est pas signé.")
        self.assertEqual(self.statut(agent), StatutAgent.EN_VALIDATION)

    def test_rows_saved_before_the_workflow_count(self):
        agent = self.attache.agent
        self.assertEqual(self.statut(agent), StatutAgent.ACTIF)
        self.assertEqual(agent.affectation_au(TODAY).unite, self.bcar)

    def test_a_pending_mutation_leaves_the_old_unit(self):
        agent = self.attache.agent
        row = Affectation.objects.create(
            agent=agent,
            unite=self.baut,
            fonction=self.f_atb,
            date_effet=date(2026, 2, 1),
            cree_par=self.attache,
        )
        operation = ouvrir_operation(row, self.attache)
        self.assertEqual(operation.type_operation, "mutation")
        agent = Agent.objects.get(pk=agent.pk)
        self.assertEqual(agent.affectation_au(TODAY).unite, self.bcar)
        self.assertEqual(Affectation.objects.en_vigueur(TODAY).get(agent=agent).unite, self.bcar)
        self.valider(operation)
        agent = Agent.objects.get(pk=agent.pk)
        self.assertEqual(agent.affectation_au(TODAY).unite, self.baut)

    def test_a_pending_contract_still_blocks_an_overlap(self):
        agent, _ = self.embauche()
        with self.assertRaises((ValidationError, IntegrityError)), transaction.atomic():
            Contrat.objects.create(agent=agent, type_contrat=self.cdi, date_debut=date(2026, 6, 1))

    def test_the_list_filters_on_the_new_status(self):
        agent, _ = self.embauche()
        client = APIClient()
        client.force_authenticate(self.attache)
        body = client.get("/api/agents/?statut=en_validation").json()
        self.assertEqual([row["id"] for row in body["results"]], [agent.pk])
        self.assertEqual(body["results"][0]["statut"], "en_validation")


class ApiTests(Base):
    def client_for(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_the_detail_carries_the_pending_hiring(self):
        agent, operation = self.embauche()
        body = self.client_for(self.attache).get(f"/api/agents/{agent.pk}/").json()
        self.assertEqual((body["engagement"]["id"], body["engagement"]["statut"]),
                         (operation.pk, "brouillon"))  # fmt: skip
        self.valider(operation)
        body = self.client_for(self.attache).get(f"/api/agents/{agent.pk}/").json()
        self.assertIsNone(body["engagement"])
        self.assertEqual(body["statut"], "actif")

    def test_queries_do_not_grow_with_pending_events(self):
        agent = self.attache.agent
        client = self.client_for(self.attache)
        urls = [f"/api/agents/{agent.pk}/", f"/api/agents/{agent.pk}/evenements/",
                "/api/agents/?statut=actif"]  # fmt: skip

        def counts():
            found = []
            for url in urls:
                client.get(url)  # the user's permissions get cached on the first request
                with CaptureQueriesContext(connection) as ctx:
                    self.assertEqual(client.get(url).status_code, 200)
                found.append(len(ctx.captured_queries))
            return found

        def mutation(day, unite):
            row = Affectation.objects.create(agent=agent, unite=unite, fonction=self.f_atb,
                                             date_effet=date(2026, 2, day))  # fmt: skip
            operation = services.soumettre(ouvrir_operation(row, self.attache), self.attache)
            services.rejeter(operation, self.chef_bureau, "Unité à vérifier, merci.")

        mutation(1, self.baut)
        before = counts()
        mutation(2, self.bcar)
        mutation(3, self.baut)
        self.assertEqual(counts(), before)


class OpeningTests(Base):
    def test_hiring_through_the_api_opens_one_engagement(self):
        client = APIClient()
        client.force_authenticate(self.attache)
        data = {"matricule": "AR/0100/26", "nom": "Kabongo", "sexe": "F",
                "date_naissance": "1995-04-12", "lieu_naissance": "Kinshasa",
                "contrat": {"type_contrat": self.cdi.pk, "date_debut": "2026-01-05"},
                "affectation": {"unite": self.bcar.pk, "fonction": self.f_atb.pk},
                "classement": {"echelon": self.e1.pk}}  # fmt: skip
        response = client.post("/api/agents/", data, format="json")
        self.assertEqual(response.status_code, 201, response.json())
        operation = Operation.objects.get(agent_id=response.json()["id"])
        self.assertEqual((operation.auteur, operation.statut), (self.attache, S.BROUILLON))
        self.assertEqual(
            (operation.contrats.count(), operation.affectations.count(),
             operation.classements.count()), (1, 1, 1),
        )  # fmt: skip

    def test_a_refused_hiring_leaves_no_operation(self):
        client = APIClient()
        client.force_authenticate(self.attache)
        data = {"matricule": "AR/0100/26", "nom": "Kabongo", "sexe": "F",
                "date_naissance": "1995-04-12", "lieu_naissance": "Kinshasa",
                "contrat": {"type_contrat": self.cdi.pk, "date_debut": "2026-01-05"},
                "affectation": {"unite": self.bcar.pk, "fonction": self.f_atb.pk},
                "classement": {"echelon": 999999}}  # fmt: skip
        self.assertEqual(client.post("/api/agents/", data, format="json").status_code, 400)
        self.assertFalse(Operation.objects.exists())

    def test_each_kind_opens_its_own(self):
        agent = self.agent("Contractuel")
        cdd, _ = TypeContrat.objects.get_or_create(
            code="CDD", defaults={"nom": "CDD", "duree_determinee": True, "periode_essai": False,
                                  "date_ouverture": D2015},
        )  # fmt: skip
        Contrat.objects.create(agent=agent, type_contrat=cdd, date_debut=D2015,
                               date_fin=date(2025, 12, 31))  # fmt: skip
        row = Contrat.objects.create(agent=agent, type_contrat=self.cdi, date_debut=D2026)
        self.assertEqual(ouvrir_operation(row, self.attache).type_operation, "renouvellement")
        agent = self.attache.agent
        e2 = echelon(self.e1.grade, 2)
        Classement.objects.create(agent=agent, echelon=self.e1, date_effet=D2015)
        row = Classement.objects.create(agent=agent, echelon=e2, date_effet=date(2020, 1, 1))
        self.assertEqual(ouvrir_operation(row, self.attache).type_operation, "avancement")

    def test_a_row_of_the_hiring_joins_its_operation(self):
        agent, operation = self.embauche()
        Affectation.objects.filter(agent=agent).get()  # one row so far
        row = Classement.objects.get(agent=agent)
        row.operation = None
        row.save()
        self.assertEqual(ouvrir_operation(row, self.attache), operation)

    def test_the_admin_opens_an_operation_for_a_new_row(self):
        admin = type(self.attache).objects.create_superuser("root", password="x")
        agent = self.attache.agent
        self.client.force_login(admin)
        url = f"/admin/agents/agent/{agent.pk}/change/"
        page = self.client.get(url)
        form = page.context["adminform"].form
        data = {name: form.initial.get(name) or "" for name in form.fields}
        data["date_naissance"] = "1985-01-01"
        for inline in page.context["inline_admin_formsets"]:
            formset = inline.formset
            prefix = formset.prefix
            data[f"{prefix}-TOTAL_FORMS"] = formset.total_form_count()
            data[f"{prefix}-INITIAL_FORMS"] = formset.initial_form_count()
            for i, f in enumerate(formset.forms):
                for name in f.fields:
                    value = f.initial.get(name)
                    data[f"{prefix}-{i}-{name}"] = getattr(value, "pk", value) or ""
                if f.instance.pk:
                    data[f"{prefix}-{i}-id"] = f.instance.pk
                data[f"{prefix}-{i}-agent"] = agent.pk
        aff = next(i.formset.prefix for i in page.context["inline_admin_formsets"]
                   if i.formset.model is Affectation)  # fmt: skip
        n = page.context["inline_admin_formsets"][2].formset.initial_form_count()
        data.update({f"{aff}-{n}-date_effet": "2026-02-01", f"{aff}-{n}-unite": self.baut.pk,
                     f"{aff}-{n}-fonction": self.f_atb.pk,
                     # Transfers D3: a transfer entered here carries its decision.
                     f"{aff}-{n}-reference_decision": "DEC/2026/7",
                     f"{aff}-{n}-date_decision": "2026-01-15"})  # fmt: skip
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, 302, getattr(response, "context", None)
                         and response.context["errors"])  # fmt: skip
        row = Affectation.objects.get(agent=agent, date_effet=date(2026, 2, 1))
        self.assertEqual((row.operation.type_operation, row.operation.statut, row.operation.auteur),
                         ("mutation", S.BROUILLON, admin))  # fmt: skip


class LockTests(Base):
    def test_rows_of_a_submitted_operation_are_frozen(self):
        agent, operation = self.embauche()
        services.soumettre(operation, self.attache)
        contrat = Contrat.objects.get(agent=agent)
        contrat.date_debut = date(2026, 1, 6)
        with self.assertRaisesMessage(ValidationError, EN_VALIDATION_MSG):
            contrat.save()

    def test_rows_of_a_rejected_operation_can_be_corrected(self):
        agent, operation = self.embauche()
        operation = services.soumettre(operation, self.attache)
        services.rejeter(operation, self.chef_bureau, "Date de début erronée.")
        classement = Classement.objects.get(agent=agent)
        classement.echelon = self.e1
        classement.save()  # no error


class PiecesTests(Base):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        Parametre.objects.create(cle=Cle.TAILLE_MAX_PIECE, valeur=10, date_ouverture=D2015)
        cls.ctr = TypeDocument.objects.create(code="CTR", nom="Contrat signé", date_ouverture=D2015)
        PieceRequise.objects.create(evenement="engagement", type_document=cls.ctr, obligatoire=True,
                                    date_ouverture=D2015)  # fmt: skip

    numero = 0

    def piece(self, agent):
        PiecesTests.numero += 1
        content = b"%PDF-1.4 " + str(self.numero).encode()
        return create_document(agent, self.ctr, SimpleUploadedFile("c.pdf", content))

    def lier(self, document, contrat):
        PieceJointe(document=document, evenement_objet=contrat).save()

    def test_missing_pieces_block_submission(self):
        agent, operation = self.embauche()
        with self.assertRaisesMessage(ValidationError, "Contrat signé"):
            services.soumettre(operation, self.attache)
        self.lier(self.piece(agent), Contrat.objects.get(agent=agent))
        self.assertEqual(services.soumettre(operation, self.attache).statut, S.SOUMISE)

    def test_pieces_are_frozen_once_submitted(self):
        agent, operation = self.embauche()
        contrat = Contrat.objects.get(agent=agent)
        self.lier(self.piece(agent), contrat)
        services.soumettre(operation, self.attache)
        with self.assertRaisesMessage(ValidationError, PIECES_FIGEES):
            self.lier(self.piece(agent), contrat)
        lien = PieceJointe.objects.get(objet_id=contrat.pk)
        with self.assertRaisesMessage(ValidationError, PIECES_FIGEES):
            lien.retirer()

    def test_attach_through_the_api_is_refused_when_frozen(self):
        agent, operation = self.embauche()
        contrat = Contrat.objects.get(agent=agent)
        self.lier(self.piece(agent), contrat)
        services.soumettre(operation, self.attache)
        client = APIClient()
        client.force_authenticate(self.attache)
        url = f"/api/agents/{agent.pk}/evenements/contrat/{contrat.pk}/pieces/"
        response = client.post(url, {"document": self.piece(agent).pk}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn(PIECES_FIGEES, str(response.json()))
