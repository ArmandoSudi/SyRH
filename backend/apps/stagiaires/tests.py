"""The interns' register. See specs/2026-12-08-interns (validation A1, A4)."""

from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO, StringIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.db import IntegrityError, OperationalError, connection, connections, transaction
from django.test import TestCase, override_settings
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.test import APIClient

from apps.agents.models import Agent, Contrat
from apps.agents.test_access import member
from apps.alertes.models import Alerte, EtatAlerte
from apps.alertes.moteur import calculer
from apps.alertes.resume import preparer
from apps.audit.models import EntreeAudit
from apps.referentiels.models import (
    Categorie,
    Cle,
    Echelon,
    Grade,
    Parametre,
    TypeAlerte,
    TypeStage,
)
from apps.validations import services as circuit
from apps.validations.models import Operation, RegleApprobation, TypeOperation
from apps.validations.models import StatutOperation as S
from apps.validations.testing import D2015, Hierarchie, unite

from . import services
from .alertes import FIN_STAGE
from .models import (
    CHANGEMENT_FIGE,
    FIN_AVANT_DEBUT,
    NEVER_DELETED,
    PRIME_POSITIVE,
    STAGE_FIGE,
    ChangementStage,
    DocumentStagiaire,
    Stage,
    Stagiaire,
)
from .primes import montant

URL = "/api/stagiaires/"
JOUR = timedelta(days=1)


def jour(n: int) -> date:
    return timezone.localdate() + n * JOUR


class Base(Hierarchie):
    """`personnel` keeps the register under `chef_perso`, in a service of the Direction RH."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.sper = unite("SPER", "service", cls.drh)
        cls.chef_perso = cls.personne("chef_perso", cls.sper, cls.f_cs,
                                      "Chef de service — Administration du personnel")  # fmt: skip
        cls.personnel = cls.personne("personnel", cls.sper, cls.f_atb,
                                     "Administration du personnel")  # fmt: skip
        cls.type = TypeStage.objects.get(code="ACA")

    def api(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def donnees_stage(self, debut=None, fin=None, **changes):
        return {
            "type": self.type.pk, "etablissement": "Université de Kinshasa", "filiere": "Droit",
            "unite": self.bcar.pk, "encadreur": self.attache.agent.pk,
            "date_debut": debut or jour(-10), "date_fin": fin or jour(20), **changes,
        }  # fmt: skip

    def donnees(self, stage=None, **changes):
        return {
            "nom": "Kalala", "postnom": "Mbuyi", "prenom": "Grâce", "sexe": "F",
            "date_naissance": "2002-05-04", "lieu_naissance": "Kananga",
            "telephone": "+243 810 000 111", "courriel": "Grace@exemple.cd",
            "stage": stage or self.donnees_stage(), **changes,
        }  # fmt: skip

    def stage(self, debut=None, fin=None, *, statut=S.VALIDEE, stagiaire=None, nom="Kalala",
              prime=None, unite=None, type_=None) -> Stage:  # fmt: skip
        """An internship in a given state."""
        stagiaire = stagiaire or Stagiaire.objects.create(
            nom=nom, sexe="F", date_naissance=date(2002, 5, 4), lieu_naissance="Kananga"
        )
        stage = services.ajouter_stage(stagiaire, {
            "type": type_ or self.type, "etablissement": "ISC Gombe", "unite": unite or self.bcar,
            "encadreur": self.attache.agent, "date_debut": debut or jour(-10),
            "date_fin": fin or jour(20), "prime": prime and Decimal(prime),
        }, self.personnel, False)  # fmt: skip
        Operation.objects.filter(pk=stage.operation_id).update_audited(None, statut=statut)
        return services.charger(stage.pk)

    def changer(self, stage, fin, *, valider=True):
        changement = services.changer_fin(stage, fin, "Demande", self.personnel)
        if valider:
            circuit.valider(changement.operation, self.chef_perso)
        return changement

    def statut(self, stage) -> str:
        return services.charger(stage.pk).statut

    def url(self, stage, suite=""):
        return f"{URL}{stage.stagiaire_id}/stages/{stage.pk}/{suite}"


class SaisieTests(Base):
    """A1: entry."""

    def test_an_intern_and_their_first_internship(self):
        response = self.api(self.personnel).post(
            URL, self.donnees(self.donnees_stage(prime="150.50")), format="json"
        )
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual(data["nom_complet"], "Kalala Mbuyi Grâce")
        self.assertEqual(data["nationalite"], "Congolaise")
        self.assertEqual(data["courriel"], "grace@exemple.cd")
        self.assertFalse(data["identite_fixe"])
        stage = data["stages"][0]
        self.assertEqual((stage["statut"], stage["prime"]), ("brouillon", "150.50"))
        self.assertEqual(Operation.objects.get(stage=stage["id"]).agent, None)

    def test_required_fields_of_both_parts_come_together(self):
        response = self.api(self.personnel).post(URL, {}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(set(response.json()), {
            "nom", "sexe", "date_naissance", "lieu_naissance", "type", "etablissement", "unite",
            "encadreur", "date_debut", "date_fin",
        })  # fmt: skip

    def refus(self, stage, **changes):
        response = self.api(self.personnel).post(URL, self.donnees(stage, **changes), format="json")
        self.assertEqual(response.status_code, 400, response.content)
        self.assertFalse(Stagiaire.objects.exists())
        self.assertFalse(Operation.objects.exists())
        return response.json()

    def test_dates_amount_identity_refused_and_nothing_saved(self):
        errors = self.refus(self.donnees_stage(jour(5), jour(4), prime="0"),
                            date_naissance=jour(1), telephone="abc")  # fmt: skip
        self.assertEqual(set(errors), {"date_fin", "prime", "date_naissance", "telephone"})
        self.assertEqual(errors["date_fin"], [FIN_AVANT_DEBUT])
        self.assertEqual(errors["prime"], [PRIME_POSITIVE])

    def test_closed_type_or_unit_and_supervisor_out_of_service(self):
        ferme = TypeStage.objects.create(code="OLD", nom="Ancien", date_ouverture=D2015,
                                         date_fermeture=jour(-30))  # fmt: skip
        self.baut.date_fermeture = jour(-20)
        self.baut.save()
        sans_contrat = self.agent("Sans contrat")
        errors = self.refus(self.donnees_stage(type=ferme.pk, unite=self.baut.pk,
                                               encadreur=sans_contrat.pk))  # fmt: skip
        self.assertEqual(set(errors), {"type", "unite", "encadreur"})

    def test_the_supervisor_is_in_service_on_the_first_day(self):
        agent = self.agent("Nouveau")
        Contrat.objects.create(agent=agent, type_contrat=self.cdi, date_debut=jour(5))
        errors = self.refus(self.donnees_stage(jour(4), encadreur=agent.pk))
        self.assertEqual(set(errors), {"encadreur"})
        donnees = self.donnees(self.donnees_stage(jour(5), encadreur=agent.pk))
        response = self.api(self.personnel).post(URL, donnees, format="json")
        self.assertEqual(response.status_code, 201)

    def test_two_internships_may_not_overlap(self):
        stage = self.stage(jour(0), jour(30))
        url = f"{URL}{stage.stagiaire_id}/stages/"
        api = self.api(self.personnel)
        for debut, fin in ((-5, 0), (30, 40), (5, 10), (-5, 40)):
            with self.subTest(debut=debut):
                response = api.post(url, self.donnees_stage(jour(debut), jour(fin)), format="json")
                self.assertIn("du", response.json()["date_fin"][0])
        response = api.post(url, self.donnees_stage(jour(31), jour(40)), format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(response.json()["stages"]), 2)
        # An extension over the next one is refused; that of a pending extension too.
        changements = self.url(stage, "changements/")
        response = api.post(changements, {"date_fin": jour(31), "motif": "x"}, format="json")
        self.assertIn("date_fin", response.json())

    def test_a_pending_extension_takes_the_time_an_early_end_frees_it_once_validated(self):
        stage = self.stage(jour(0), jour(30))
        self.changer(stage, jour(35), valider=False)
        donnees = self.donnees_stage(jour(33), jour(60))

        def ajouter(donnees):
            url = f"{URL}{stage.stagiaire_id}/stages/"
            return self.api(self.personnel).post(url, donnees, format="json").status_code

        self.assertEqual(ajouter(donnees), 400)
        circuit.rejeter(stage.changements.get().operation, self.chef_perso, "Pas de prolongation")
        tot = self.changer(stage, jour(10), valider=False)
        donnees = self.donnees_stage(jour(11), jour(60))
        self.assertEqual(ajouter(donnees), 400)
        circuit.valider(tot.operation, self.chef_perso)
        self.assertEqual(ajouter(donnees), 201)

    def test_the_same_name_and_birth_date_is_shown(self):
        stage = self.stage(nom="Kalèla")
        api = self.api(self.personnel)
        found = api.get(f"{URL}doublons/?nom=KALELA&date_naissance=2002-05-04").json()
        self.assertEqual([(f["id"], f["stages"]) for f in found], [(stage.stagiaire_id, 1)])
        self.assertEqual(api.get(f"{URL}doublons/?nom=Kalela&date_naissance=2002-05-05").json(), [])
        self.assertEqual(api.get(f"{URL}doublons/?nom=Kalela").status_code, 400)
        self.assertEqual(api.get(f"{URL}etablissements/").json(), ["ISC Gombe"])


class CircuitTests(Base):
    """A1: validation, changes, cancellation, status."""

    def test_validated_by_the_superior_never_the_author(self):
        donnees = self.donnees(self.donnees_stage(soumettre=True))
        data = self.api(self.personnel).post(URL, donnees, format="json").json()
        self.assertEqual(data["stages"][0]["statut"], "soumis")
        self.assertTrue(data["identite_fixe"])
        pk = data["stages"][0]["operation"]["id"]
        a_valider = self.api(self.chef_perso).get("/api/validations/").json()
        self.assertEqual([(o["id"], o["agent"], o["stagiaire"]["nom"]) for o in a_valider],
                         [(pk, None, "Kalala Mbuyi Grâce")])  # fmt: skip
        for user, code in ((self.personnel, 403), (self.chef_service, 403), (self.chef_perso, 200)):
            with self.subTest(user.username):
                response = self.api(user).post(f"/api/validations/{pk}/valider/")
                self.assertEqual(response.status_code, code, response.content)
                self.assertEqual(Operation.objects.get(pk=pk).statut == S.VALIDEE, code == 200)

    def test_the_rules_are_off(self):
        regles = RegleApprobation.objects.filter(type_operation__in=["stage", "changement_stage"])
        self.assertEqual([r.approbation_direction_rh for r in regles], [False, False])

    def test_a_rejected_one_is_corrected_and_sent_again_then_frozen(self):
        stage = self.stage(statut=S.BROUILLON)
        circuit.soumettre(stage.operation, self.personnel)
        api = self.api(self.personnel)
        url = self.url(stage)
        self.assertEqual(api.patch(url, {"filiere": "Lettres"}, format="json").json(),
                         {"non_field_errors": [STAGE_FIGE]})  # fmt: skip
        circuit.rejeter(stage.operation, self.chef_perso, "Dates à revoir")
        page = api.get("/api/validations/?boite=mes_saisies").json()
        self.assertTrue(page[0]["peut_soumettre"])
        data = api.patch(url, {"date_fin": jour(9), "soumettre": True}, format="json").json()
        self.assertEqual((data["stages"][0]["statut"], data["stages"][0]["fin"]),
                         ("soumis", jour(9).isoformat()))  # fmt: skip
        circuit.valider(stage.operation, self.chef_perso)
        self.assertEqual(api.patch(url, {"date_fin": jour(8)}, format="json").status_code, 400)

    def test_a_rejected_one_sent_again_is_checked_again(self):
        stage = self.stage(statut=S.REJETEE)
        self.stage(stagiaire=stage.stagiaire)
        response = self.api(self.personnel).post(
            f"/api/validations/{stage.operation_id}/soumettre/"
        )
        self.assertEqual(response.status_code, 400)

    def test_extension_and_early_end_count_once_validated_one_at_a_time(self):
        stage = self.stage(jour(-10), jour(20))
        api = self.api(self.personnel)
        url = self.url(stage, "changements/")
        for donnees, champ in (
            ({"date_fin": jour(40), "motif": " "}, "motif"),
            ({"date_fin": jour(-11), "motif": "x"}, "date_fin"),
            ({"date_fin": jour(20), "motif": "x"}, "date_fin"),
        ):
            with self.subTest(donnees):
                self.assertIn(champ, api.post(url, donnees, format="json").json())
        prolonge = {"date_fin": jour(40), "motif": "Mémoire"}
        data = api.post(url, prolonge, format="json").json()["stages"][0]
        self.assertEqual(data["fin"], jour(20).isoformat())
        self.assertEqual(data["changements"][0]["operation"]["statut"], "soumise")
        self.assertEqual(api.post(url, prolonge, format="json").json(),
                         {"non_field_errors": [services.CHANGEMENT_EN_ATTENTE]})  # fmt: skip
        operation = stage.changements.get().operation
        self.assertFalse(circuit.peut_decider(operation, self.personnel))
        circuit.valider(operation, self.chef_perso)
        self.changer(stage, jour(5))
        stage = services.charger(stage.pk)
        self.assertEqual((stage.date_fin, stage.fin), (jour(20), jour(5)))
        with self.assertRaisesMessage(Exception, CHANGEMENT_FIGE):
            stage.changements.first().save()

    def test_only_the_last_rejected_change_is_corrected(self):
        stage = self.stage()
        ancien = self.changer(stage, jour(40), valider=False)
        circuit.rejeter(ancien.operation, self.chef_perso, "Pas maintenant")
        api = self.api(self.personnel)
        url = self.url(stage, f"changements/{ancien.pk}/")
        donnees = {"date_fin": jour(30), "motif": "Moins long"}
        data = api.patch(url, donnees, format="json").json()["stages"][0]["changements"]
        self.assertEqual([(c["date_fin"], c["operation"]["statut"]) for c in data],
                         [(jour(30).isoformat(), "soumise")])  # fmt: skip
        circuit.rejeter(stage.changements.get().operation, self.chef_perso, "Toujours pas")
        self.changer(stage, jour(5))
        self.assertEqual(api.patch(url, donnees, format="json").json(),
                         {"non_field_errors": [services.CHANGEMENT_ANCIEN]})  # fmt: skip

    def test_cancellation(self):
        brouillon = self.stage(statut=S.BROUILLON)
        stage = self.stage(nom="Ilunga")
        api = self.api(self.personnel)
        donnees = {"motif_annulation": "N'est pas venu"}
        self.assertEqual(api.post(self.url(brouillon, "annulation/"), donnees).status_code, 400)
        self.assertIn("motif_annulation", api.post(self.url(stage, "annulation/"), {}).json())
        changement = self.changer(stage, jour(40), valider=False)
        self.assertEqual(api.post(self.url(stage, "annulation/"), donnees).status_code, 400)
        circuit.valider(changement.operation, self.chef_perso)
        data = api.post(self.url(stage, "annulation/"), donnees).json()["stages"][0]
        self.assertEqual((data["statut"], data["annule_par_nom"]), ("annule", "personnel"))
        self.assertEqual(api.post(self.url(stage, "annulation/"), donnees).status_code, 400)
        response = api.post(self.url(stage, "changements/"), {"date_fin": jour(9), "motif": "x"})
        self.assertEqual(response.json(), {"non_field_errors": [services.STAGE_ANNULE]})
        # Its days are free again.
        self.assertTrue(self.stage(stagiaire=stage.stagiaire))

    def test_each_status(self):
        for attendu, debut, fin, statut in (
            ("brouillon", 0, 9, S.BROUILLON), ("soumis", 0, 9, S.SOUMISE),
            ("soumis", 0, 9, S.A_APPROUVER), ("rejete", 0, 9, S.REJETEE),
            ("a_venir", 1, 9, S.VALIDEE), ("en_cours", 0, 0, S.VALIDEE),
            ("termine", -9, -1, S.VALIDEE),
        ):  # fmt: skip
            with self.subTest(attendu=attendu, statut=statut):
                stage = self.stage(jour(debut), jour(fin), statut=statut)
                self.assertEqual(stage.statut, attendu)

    def test_nothing_is_deleted_and_every_change_is_audited(self):
        stage = self.stage()
        changement = self.changer(stage, jour(40))
        for row in (stage, stage.stagiaire, changement):
            with self.assertRaisesMessage(PermissionError, NEVER_DELETED):
                row.delete()
        services.annuler(stage, "Erreur", self.personnel)
        entrees = EntreeAudit.objects.filter(table__app_label="stagiaires")
        self.assertEqual(
            sorted((e.table.model, e.action) for e in entrees),
            [("changementstage", "creation"), ("stage", "creation"), ("stage", "modification"),
             ("stagiaire", "creation")],
        )  # fmt: skip

    def test_interns_are_in_no_agent_list(self):
        avant = Agent.objects.count()
        self.stage()
        self.assertEqual(Agent.objects.count(), avant)
        self.assertEqual(self.api(self.personnel).get("/api/agents/?q=Kalala").json()["count"], 0)


class IdentiteTests(Base):
    """A1: who corrects the identity (D5)."""

    def test_free_until_submitted_then_the_chef_and_the_direction(self):
        stage = self.stage(statut=S.BROUILLON)
        url = f"{URL}{stage.stagiaire_id}/"
        api = self.api(self.personnel)
        self.assertEqual(api.patch(url, {"nom": "Kalela"}).json()["nom"], "Kalela")
        circuit.soumettre(stage.operation, self.personnel)
        self.assertEqual(api.patch(url, {"nom": "Kalala"}).status_code, 403)
        self.assertEqual(Stagiaire.objects.get().nom, "Kalela")
        donnees = {"nom": "Kalela", "telephone": "0810000111"}  # the name unchanged
        self.assertEqual(api.patch(url, donnees).json()["telephone"], "0810000111")
        for user, nom in ((self.chef_perso, "Kalula"), (self.directeur, "Kalola")):
            self.assertEqual(self.api(user).patch(url, {"nom": nom}).json()["nom"], nom)


class AccesTests(Base):
    """A4."""

    def test_reading_amounts_and_contact_by_profile(self):
        stage = self.stage(prime="100")
        for groupe, prime, contact in (
            ("Administration du personnel", True, True),
            ("Chef de service — Administration du personnel", True, True),
            ("Rémunération", True, False),
            ("Chef de service — Rémunération", True, False),
            ("Direction RH", True, True),
            ("Gestion de carrière", False, False),
            ("Social", False, False),
            ("Auditeur", False, False),
        ):
            with self.subTest(groupe):
                api = self.api(member(f"lit-{groupe}", groupe))
                fiche = api.get(f"{URL}{stage.stagiaire_id}/").json()
                liste = api.get(URL).json()["results"]
                self.assertEqual("prime" in fiche["stages"][0], prime)
                self.assertEqual("prime" in liste[0], prime)
                self.assertEqual("telephone" in fiche, contact)
                self.assertEqual("courriel" in fiche, contact)

    def test_only_administration_du_personnel_writes(self):
        stage = self.stage()
        for groupe in ("Direction RH", "Rémunération", "Gestion de carrière", "Auditeur"):
            api = self.api(member(f"ecrit-{groupe}", groupe))
            with self.subTest(groupe):
                for methode, url in (
                    ("post", URL), ("post", f"{URL}{stage.stagiaire_id}/stages/"),
                    ("patch", self.url(stage)), ("post", self.url(stage, "changements/")),
                    ("post", self.url(stage, "annulation/")),
                ):  # fmt: skip
                    self.assertEqual(getattr(api, methode)(url, {}).status_code, 403, url)
        self.assertEqual(
            self.api(member("social", "Social")).patch(f"{URL}{stage.stagiaire_id}/").status_code,
            403,
        )

    def test_without_agents_nothing(self):
        self.stage()
        self.assertEqual(
            self.api(member("sys", "Administrateur système")).get(URL).status_code, 403
        )
        self.assertIn(APIClient().get(URL).status_code, (401, 403))

    def test_the_audit_log_hides_the_amount_and_the_contact(self):
        donnees = self.donnees(self.donnees_stage(prime="150"))
        self.api(self.personnel).post(URL, donnees, format="json")
        for user, visible in ((member("aud", "Auditeur"), False), (self.directeur, True)):
            champs = set()
            for table in ("stage", "stagiaire"):
                entree = EntreeAudit.objects.get(table__app_label="stagiaires", table__model=table)
                detail = self.api(user).get(f"/api/audit/entrees/{entree.pk}/").json()
                champs |= {c["champ"] for c in detail["changements"]}
            with self.subTest(user.username):
                self.assertIn("nom", champs)
                for champ in ("prime", "telephone", "courriel"):
                    self.assertEqual(champ in champs, visible, champ)


class DocumentTests(Base):
    """A4: the interns' documents (D11)."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        if not Parametre.objects.filter(cle=Cle.TAILLE_MAX_PIECE).exists():
            Parametre.objects.create(cle=Cle.TAILLE_MAX_PIECE, valeur=5, date_ouverture=D2015)

    def deposer(self, stage, contenu=b"%PDF-1.4 convention", titre="Convention", user=None):
        return self.api(user or self.personnel).post(
            f"{URL}{stage.stagiaire_id}/documents/",
            {"titre": titre, "fichier": SimpleUploadedFile("convention.pdf", contenu)},
            format="multipart",
        )

    def test_encrypted_read_back_and_withdrawn(self):
        stage = self.stage()
        data = self.deposer(stage).json()["documents"][0]
        self.assertEqual((data["titre"], data["nom_original"]), ("Convention", "convention.pdf"))
        document = DocumentStagiaire.objects.get()
        with open(document.fichier.storage.path(document.fichier.name), "rb") as stored:
            self.assertNotIn(b"convention", stored.read())
        url = f"{URL}{stage.stagiaire_id}/documents/{document.pk}/"
        api = self.api(self.personnel)
        response = api.get(f"{url}fichier/")
        self.assertEqual(response.content, b"%PDF-1.4 convention")
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertEqual(api.post(f"{url}retrait/", {"motif": "Non"}).status_code, 400)
        data = api.post(f"{url}retrait/", {"motif": "Mauvais stagiaire"}).json()["documents"][0]
        self.assertTrue(data["retire"])
        self.assertEqual(api.post(f"{url}retrait/", {"motif": "Encore une fois"}).status_code, 400)
        with self.assertRaisesMessage(PermissionError, NEVER_DELETED):
            document.delete()
        autre = self.stage(nom="Autre")
        url = f"{URL}{autre.stagiaire_id}/documents/{document.pk}/fichier/"
        self.assertEqual(api.get(url).status_code, 404)

    def test_refused_files(self):
        stage = self.stage()
        self.assertIn("fichier", self.deposer(stage, b"texte").json())
        self.assertIn("fichier", self.deposer(stage, b"").json())
        self.assertIn("titre", self.deposer(stage, titre=" ").json())

    def test_who_reads_them(self):
        stage = self.stage()
        self.deposer(stage)
        pk = DocumentStagiaire.objects.get().pk
        entree = EntreeAudit.objects.get(table__model="documentstagiaire")
        self.assertNotIn("Convention", entree.objet_libelle)
        for groupe, lit in (
            ("Administration du personnel", True),
            ("Chef de service — Administration du personnel", True),
            ("Direction RH", True),
            ("Rémunération", False),
            ("Gestion de carrière", False),
            ("Auditeur", False),
        ):
            with self.subTest(groupe):
                api = self.api(member(f"doc-{groupe}", groupe))
                url = f"{URL}{stage.stagiaire_id}/"
                self.assertEqual("documents" in api.get(url).json(), lit)
                code = api.get(f"{url}documents/{pk}/fichier/").status_code
                self.assertEqual(code, 200 if lit else 403)
                if groupe in ("Direction RH", "Auditeur"):
                    detail = api.get(f"/api/audit/entrees/{entree.pk}/").json()
                    champs = {c["champ"] for c in detail["changements"]}
                    self.assertEqual("titre" in champs, lit)
        self.assertEqual(self.deposer(stage, user=self.directeur).status_code, 403)


class AlerteTests(Base):
    """A2: the end of an internship."""

    def alertes(self, n=0):
        calculer(jour(n))
        return list(
            Alerte.objects.filter(type__code=FIN_STAGE, etat=EtatAlerte.OUVERTE)
            .order_by("delai_jours")
            .values_list("stagiaire__nom", "agent", "delai_jours", "echeance")
        )

    def test_the_type_and_its_groups(self):
        type_ = TypeAlerte.objects.get(code=FIN_STAGE)
        self.assertEqual((type_.nom, type_.delais_jours), ("Fin de stage", [30, 7]))
        self.assertEqual(set(type_.groupes.values_list("name", flat=True)), {
            "Administration du personnel", "Chef de service — Administration du personnel",
            "Direction RH",
        })  # fmt: skip

    def test_thirty_and_seven_days_before_moved_by_an_extension_closed_by_a_cancellation(self):
        stage = self.stage(fin=jour(31))
        self.stage(fin=jour(5), nom="Soumis", statut=S.SOUMISE)
        self.assertEqual(self.alertes(), [])
        self.assertEqual(self.alertes(1), [("Kalala", None, 30, jour(31))])
        self.assertEqual([a[2] for a in self.alertes(24)], [7, 30])
        self.changer(stage, jour(50), valider=False)
        self.assertEqual(len(self.alertes(24)), 2)
        circuit.valider(stage.changements.get().operation, self.chef_perso)
        self.assertEqual(self.alertes(24), [("Kalala", None, 30, jour(50))])
        services.annuler(stage, "Désistement", self.personnel)
        self.assertEqual(self.alertes(24), [])

    def test_the_page_and_the_daily_email_name_the_intern(self):
        stage = self.stage(fin=jour(6))
        execution = calculer()
        lignes = self.api(self.personnel).get("/api/alertes/").json()["results"]
        self.assertEqual(len(lignes), 2)
        self.assertIsNone(lignes[0]["agent"])
        self.assertEqual(lignes[0]["stagiaire"], {"id": stage.stagiaire_id, "nom": "Kalala"})
        self.assertIn("Stage académique depuis le", lignes[0]["objet_libelle"])
        self.personnel.email = "personnel@exemple.cd"
        self.personnel.save()
        messages = [r.message for r in preparer(execution) if r.utilisateur == self.personnel]
        self.assertIn("Stagiaire : Kalala", messages[0].body)
        self.assertIn("Stagiaire : Kalala", messages[0].alternatives[0].content)

    def test_an_alert_is_about_an_agent_or_an_intern(self):
        stage = self.stage(fin=jour(6))
        calculer()
        alerte = Alerte.objects.filter(stagiaire=stage.stagiaire).first()
        alerte.agent = self.attache.agent
        with self.assertRaises(IntegrityError), transaction.atomic():
            alerte.save()


class AttestationTests(Base):
    """A2: the certificate."""

    def attester(self, stage, user=None):
        return self.api(user or self.personnel).post(self.url(stage, "attestation/"))

    def test_from_the_actual_last_day_numbered_once(self):
        annee = timezone.localdate().year
        stage = self.stage(fin=jour(0))
        for _ in range(2):  # again: the same one
            response = self.attester(stage)
            self.assertEqual(response.status_code, 200, response.content)
            lu = response.json()["stages"][0]
            self.assertEqual(lu["numero_attestation"], f"ATS/{annee}/0001")
            self.assertEqual(lu["date_attestation"], jour(0).isoformat())
        autre = self.stage(fin=jour(-1), nom="Autre")
        self.assertEqual(self.attester(autre, self.chef_perso).json()["stages"][0]
                         ["numero_attestation"], f"ATS/{annee}/0002")  # fmt: skip

    def test_one_series_per_year_past_9999(self):
        ancien = self.stage(fin=jour(-1))
        ancien.numero_attestation, ancien.date_attestation = "ATS/2026/9999", date(2026, 12, 1)
        ancien.save(update_fields=["numero_attestation", "date_attestation"])
        self.assertEqual(services.numero_suivant(2026), "ATS/2026/10000")
        self.assertEqual(services.numero_suivant(2031), "ATS/2031/0001")

    def test_two_issues_at_once_wait_for_each_other(self):
        autre = connections.create_connection("default")
        try:
            with autre.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_lock(%s)", [services.VERROU_ATTESTATION])
            with self.assertRaises(OperationalError), transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute("SET LOCAL lock_timeout = '50ms'")
                services.numero_suivant(2026)
        finally:
            autre.close()

    def test_refused_before_the_end_unvalidated_cancelled_or_with_a_change_pending(self):
        en_cours = self.stage(fin=jour(1))
        self.assertIn("à partir du dernier jour", str(self.attester(en_cours).json()))
        soumis = self.stage(fin=jour(-1), nom="Soumis", statut=S.SOUMISE)
        self.assertEqual(self.attester(soumis).status_code, 400)
        annule = self.stage(fin=jour(-1), nom="Annulé")
        services.annuler(annule, "Désistement", self.personnel)
        self.assertEqual(self.attester(annule).status_code, 400)
        prolonge = self.stage(fin=jour(-1), nom="Prolongé")
        changement = self.changer(prolonge, jour(-2), valider=False)
        self.assertEqual(self.attester(prolonge).status_code, 400)
        circuit.valider(changement.operation, self.chef_perso)
        self.assertEqual(self.attester(prolonge).status_code, 200)

    def test_once_issued_no_cancellation_nor_new_last_day(self):
        stage = self.stage(fin=jour(-1))
        self.attester(stage)
        client = self.api(self.personnel)
        for suite, data in (
            ("annulation/", {"motif_annulation": "Erreur"}),
            ("changements/", {"date_fin": jour(5), "motif": "Suite"}),
        ):
            response = client.post(self.url(stage, suite), data, format="json")
            self.assertEqual(response.status_code, 400)
            self.assertIn(services.ATTESTE, str(response.json()))

    def test_only_the_registers_keepers_issue(self):
        stage = self.stage(fin=jour(-1))
        for user in (self.attache, self.directeur):
            self.assertEqual(self.attester(stage, user).status_code, 403)


class PrimesTests(Base):
    """A3: the month's allowances."""

    URL = f"{URL}primes/"

    def montants(self, mois):
        data = self.api(self.personnel).get(self.URL, {"mois": mois}).json()
        return [(li["stagiaire_nom"], li["jours"], li["montant"]) for li in data["lignes"]], data[
            "total"
        ]

    def test_full_and_partial_months_to_the_cent(self):
        self.stage(date(2026, 1, 10), date(2026, 3, 15), nom="Alpha", prime="100")
        self.stage(date(2026, 2, 1), date(2026, 2, 28), nom="Beta", prime="150.55")
        self.stage(date(2026, 2, 1), date(2026, 2, 28), nom="Sans prime")
        self.stage(date(2026, 2, 1), date(2026, 2, 28), nom="Soumis", prime="90", statut=S.SOUMISE)
        annule = self.stage(date(2026, 2, 1), date(2026, 2, 28), nom="Annulé", prime="90")
        services.annuler(annule, "Désistement", self.personnel)
        # 22/31, the full month, 15/31.
        self.assertEqual(self.montants("2026-01"), ([("Alpha", 22, "70.97")], "70.97"))
        self.assertEqual(
            self.montants("2026-02"),
            ([("Alpha", 28, "100.00"), ("Beta", 28, "150.55")], "250.55"),
        )
        self.assertEqual(self.montants("2026-03"), ([("Alpha", 15, "48.39")], "48.39"))
        self.assertEqual(self.montants("2026-04"), ([], "0.00"))

    def test_half_a_cent_goes_up_and_the_total_adds_the_lines(self):
        self.assertEqual(montant(Decimal("0.01"), 15, 30), Decimal("0.01"))
        for nom in ("Un", "Deux", "Trois"):
            self.stage(date(2026, 6, 1), date(2026, 6, 10), nom=nom, prime="100")
        self.assertEqual(self.montants("2026-06")[1], "99.99")

    def test_a_new_last_day_counts_once_validated(self):
        stage = self.stage(date(2026, 1, 1), date(2026, 2, 28), prime="280")
        changement = self.changer(stage, date(2026, 2, 14), valider=False)
        self.assertEqual(self.montants("2026-02")[1], "280.00")
        circuit.valider(changement.operation, self.chef_perso)
        self.assertEqual(self.montants("2026-02")[1], "140.00")

    def test_the_excel_file_has_the_same_figures(self):
        self.stage(date(2026, 1, 10), date(2026, 3, 15), nom="Alpha", prime="100")
        response = self.api(self.personnel).get(f"{self.URL}export/", {"mois": "2026-01"})
        self.assertIn("primes-de-stage-2026-01.xlsx", response["Content-Disposition"])
        lignes = list(load_workbook(BytesIO(response.content)).active.values)
        self.assertEqual((lignes[2][0], lignes[2][5], lignes[2][7]), ("Alpha", 22, 70.97))
        self.assertEqual((lignes[3][0], lignes[3][7]), ("Total", 70.97))

    def test_who_reads_them(self):
        remuneration = member("remu", "Rémunération")
        for user in (self.personnel, self.chef_perso, remuneration, self.directeur):
            self.assertEqual(self.api(user).get(self.URL).status_code, 200, user)
        for suite in ("", "export/"):
            self.assertEqual(self.api(self.attache).get(self.URL + suite).status_code, 403)
        self.assertEqual(
            self.api(self.personnel).get(self.URL, {"mois": "2026-13"}).status_code, 400
        )


class EngagementTests(Base):
    """A3: hiring an intern."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        categorie = Categorie.objects.create(code="ZA", nom="Z", rang=90, date_ouverture=D2015)
        grade = Grade.objects.create(code="ZA1", nom="Z 1", categorie=categorie, rang=90,
                                     date_ouverture=D2015)  # fmt: skip
        cls.echelon = Echelon.objects.create(grade=grade, numero=1, date_ouverture=D2015)

    def engager(self, stage, debut=None, user=None, **changes):
        return self.api(user or self.attache).post("/api/agents/", {
            "matricule": "AR/9001/26", "nom": "Kalala", "sexe": "F",
            "date_naissance": "2002-05-04", "lieu_naissance": "Kananga",
            "contrat": {"type_contrat": self.cdi.pk, "date_debut": debut or jour(0)},
            "affectation": {"unite": self.bcar.pk, "fonction": self.f_atb.pk},
            "classement": {"echelon": self.echelon.pk}, "stagiaire": stage.stagiaire_id, **changes,
        }, format="json")  # fmt: skip

    def test_prefill_for_those_who_hire(self):
        stage = self.stage(fin=jour(-1))
        stage.stagiaire.telephone = "+243 810 000 111"
        stage.stagiaire.save()
        url = f"{URL}{stage.stagiaire_id}/engagement/"
        data = self.api(self.attache).get(url).json()
        self.assertEqual((data["nom"], data["telephone"], data["dernier_jour"]),
                         ("Kalala", "+243 810 000 111", jour(-1).isoformat()))  # fmt: skip
        for user in (self.personnel, self.directeur):
            self.assertEqual(self.api(user).get(url).status_code, 403)

    def test_both_files_linked_once(self):
        stage = self.stage(fin=jour(-1))
        response = self.engager(stage)
        self.assertEqual(response.status_code, 201, response.content)
        agent = response.json()
        self.assertEqual(agent["stagiaire"], stage.stagiaire_id)
        fiche = self.api(self.personnel).get(f"{URL}{stage.stagiaire_id}/").json()
        self.assertEqual(fiche["agent"], {"id": agent["id"], "matricule": "AR/9001/26"})
        encore = self.engager(stage, matricule="AR/9002/26")
        self.assertEqual(encore.json(), {"stagiaire": [services.ENGAGE_DEJA]})
        self.assertFalse(Agent.objects.filter(matricule="AR/9002/26").exists())
        url = f"{URL}{stage.stagiaire_id}/"
        self.assertEqual(self.api(self.attache).get(f"{url}engagement/").status_code, 400)
        nouveau = self.api(self.personnel).post(
            f"{url}stages/", self.donnees_stage(jour(10), jour(20)), format="json"
        )
        self.assertEqual(nouveau.status_code, 400)

    def test_the_contract_starts_after_the_last_validated_internship(self):
        stage = self.stage(fin=jour(5))
        self.stage(jour(50), jour(60), stagiaire=stage.stagiaire, statut=S.REJETEE)
        response = self.engager(stage, jour(5))
        self.assertIn("après le dernier jour", response.json()["contrat"]["date_debut"][0])
        self.assertFalse(Agent.objects.filter(matricule="AR/9001/26").exists())
        self.assertEqual(self.engager(stage, jour(6)).status_code, 201)

    def test_nothing_is_linked_when_the_hiring_is_refused(self):
        stage = self.stage(fin=jour(-1))
        self.assertEqual(self.engager(stage, nom="").status_code, 400)
        stage.stagiaire.refresh_from_db()
        self.assertIsNone(stage.stagiaire.agent)

    def test_refused_while_an_internship_or_a_change_is_pending(self):
        soumis = self.stage(fin=jour(-1), statut=S.SOUMISE)
        self.assertEqual(self.engager(soumis).json(),
                         {"stagiaire": [services.ENGAGEMENT_EN_ATTENTE]})  # fmt: skip
        prolonge = self.stage(fin=jour(-1), nom="Prolongé")
        self.changer(prolonge, jour(9), valider=False)
        self.assertEqual(self.engager(prolonge).status_code, 400)

    def test_a_contract_moved_back_stops_the_circuit(self):
        stage = self.stage(fin=jour(5))
        agent = Agent.objects.get(pk=self.engager(stage, jour(6)).json()["id"])
        contrat = agent.contrats.get()
        self.assertEqual(services.verifier_stage(contrat.operation), [])
        Contrat.objects.filter(pk=contrat.pk).update_audited(None, date_debut=jour(5))
        self.assertIn("après le dernier jour", services.verifier_stage(contrat.operation)[0])


class ListeTests(Base):
    """D9."""

    def test_filters(self):
        self.stage(jour(-40), jour(-30), nom="Ilunga")
        autre = TypeStage.objects.get(code="PRO")
        self.stage(nom="Kalèla", unite=self.drh, type_=autre)
        api = self.api(self.personnel)

        def noms(params):
            lignes = api.get(f"{URL}?{params}").json()["results"]
            return [ligne["stagiaire_nom"] for ligne in lignes]

        self.assertEqual(noms(""), ["Kalèla", "Ilunga"])
        self.assertEqual(noms("q=kalela"), ["Kalèla"])
        self.assertEqual(noms("statut=termine"), ["Ilunga"])
        self.assertEqual(noms(f"type={autre.pk}"), ["Kalèla"])
        self.assertEqual(noms(f"unite={self.scar.pk}"), ["Ilunga"])
        self.assertEqual(len(noms(f"unite={self.drh.pk}")), 2)
        self.assertEqual(len(noms("etablissement=gombe")), 2)
        self.assertEqual(noms("etablissement=unikin"), [])
        self.assertEqual(api.get(f"{URL}?statut=x").status_code, 400)

    def test_a_fixed_number_of_queries(self):
        self.stage(nom="Un")
        api = self.api(self.personnel)
        api.get(URL)
        with self.assertNumQueries(3):  # count, rows, reasons
            api.get(URL)
        self.stage(nom="Deux")
        self.stage(nom="Trois")
        with self.assertNumQueries(3):
            api.get(URL)

    def test_types_of_internship_in_the_reference_data(self):
        api = self.api(member("ref", "Gestion de carrière"))
        url = "/api/referentiels/types-stage/"
        self.assertEqual([t["code"] for t in api.get(url).json()], ["ACA", "PRO"])
        donnees = {"code": "obs", "nom": "Stage d'observation", "date_ouverture": "2026-01-01"}
        self.assertEqual(api.post(url, donnees).json()["code"], "OBS")
        self.assertEqual(self.api(self.personnel).post(url, donnees).status_code, 403)


class RegistreTests(Base):
    def test_operation_type_labels(self):
        stage = self.stage()
        self.changer(stage, jour(30))
        labels = set(Operation.objects.values_list("type_operation", flat=True))
        self.assertEqual(labels, {TypeOperation.STAGE, TypeOperation.CHANGEMENT_STAGE})
        self.assertEqual(ChangementStage.objects.count(), 1)


class DemoTests(TestCase):
    @override_settings(DEBUG=True)
    def test_interns_once(self):
        call_command("create_demo_users", password="demo-pass-2026", stdout=StringIO())
        call_command("create_demo_sorties", stdout=StringIO())
        for _ in range(2):
            call_command("create_demo_stagiaires", stdout=StringIO())
            stages = Stage.objects.complets()
            self.assertEqual(
                sorted(s.statut for s in stages), ["en_cours", "en_cours", "soumis", "termine"]
            )
        self.assertEqual(stages.exclude(numero_attestation="").get().statut, "termine")
        self.assertEqual(ChangementStage.objects.count(), 1)

    def test_refused_without_debug(self):
        with self.assertRaises(CommandError):
            call_command("create_demo_stagiaires", stdout=StringIO())
