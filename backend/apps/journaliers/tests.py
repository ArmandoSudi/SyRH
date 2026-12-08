"""The day labourers' register. See specs/2026-12-08-day-labourers (validation A1 to A4). The
actions shared with the interns' register are also covered by apps.stagiaires.tests."""

from datetime import date, timedelta
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework.test import APIClient

from apps.agents.models import Agent
from apps.agents.test_access import member
from apps.audit.models import EntreeAudit
from apps.referentiels.models import Cle, Parametre
from apps.registres.models import FIN_AVANT_DEBUT, NEVER_DELETED
from apps.validations import services as circuit
from apps.validations.models import Operation, RegleApprobation
from apps.validations.models import StatutOperation as S
from apps.validations.testing import D2015, Hierarchie, unite

from .models import ENGAGEMENT_FIGE, TAUX_POSITIF, DocumentJournalier, Engagement, Journalier
from .services import registre

URL = "/api/journaliers/"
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

    def api(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def donnees_engagement(self, debut=None, fin=None, **changes):
        return {
            "unite": self.bcar.pk, "tache": "  Entretien  des jardins ", "taux": "7.50",
            "date_debut": debut or jour(-10), "date_fin": fin or jour(20), **changes,
        }  # fmt: skip

    def donnees(self, engagement=None, **changes):
        return {
            "nom": "Mabiala", "postnom": "Nzuzi", "prenom": "Joël", "sexe": "M",
            "date_naissance": "1990-03-02", "lieu_naissance": "Boma",
            "telephone": "+243 810 000 222", "courriel": "Joel@exemple.cd",
            "engagement": engagement or self.donnees_engagement(), **changes,
        }  # fmt: skip

    def engagement(self, debut=None, fin=None, *, statut=S.VALIDEE, journalier=None,
                   nom="Mabiala", taux="7.50", tache="Jardins") -> Engagement:  # fmt: skip
        """An engagement in a given state."""
        journalier = journalier or Journalier.objects.create(
            nom=nom, sexe="M", date_naissance=date(1990, 3, 2), lieu_naissance="Boma"
        )
        engagement = registre.ajouter_periode(journalier, {
            "unite": self.bcar, "tache": tache, "taux": Decimal(taux),
            "date_debut": debut or jour(-10), "date_fin": fin or jour(20),
        }, self.personnel, False)  # fmt: skip
        Operation.objects.filter(pk=engagement.operation_id).update_audited(None, statut=statut)
        return registre.charger(engagement.pk)

    def changer(self, engagement, fin, *, valider=True):
        changement = registre.changer_fin(engagement, fin, "Demande", self.personnel)
        if valider:
            circuit.valider(changement.operation, self.chef_perso)
        return changement

    def url(self, engagement, suite=""):
        return f"{URL}{engagement.journalier_id}/engagements/{engagement.pk}/{suite}"


class RegistreTests(Base):
    """A1."""

    def test_a_labourer_and_their_first_engagement(self):
        response = self.api(self.personnel).post(URL, self.donnees(), format="json")
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual((data["nom_complet"], data["courriel"], data["agent"]),
                         ("Mabiala Nzuzi Joël", "joel@exemple.cd", None))  # fmt: skip
        engagement = data["engagements"][0]
        self.assertEqual((engagement["tache"], engagement["taux"], engagement["statut"]),
                         ("Entretien des jardins", "7.50", "brouillon"))  # fmt: skip
        self.assertIsNone(Operation.objects.get(engagement_journalier=engagement["id"]).agent)
        api = self.api(self.personnel)
        self.assertEqual(api.get(f"{URL}taches/").json(), ["Entretien des jardins"])

    def test_required_fields_of_both_parts_come_together(self):
        response = self.api(self.personnel).post(URL, {}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(set(response.json()), {
            "nom", "sexe", "date_naissance", "lieu_naissance", "unite", "tache", "taux",
            "date_debut", "date_fin",
        })  # fmt: skip

    def test_rate_dates_and_closed_service_refused_and_nothing_saved(self):
        self.baut.date_fermeture = jour(-20)
        self.baut.save()
        for taux, message in (("0", TAUX_POSITIF), ("-1", TAUX_POSITIF), ("7.505", None)):
            with self.subTest(taux):
                donnees = self.donnees_engagement(jour(5), jour(4), taux=taux, unite=self.baut.pk)
                response = self.api(self.personnel).post(URL, self.donnees(donnees), format="json")
                errors = response.json()
                self.assertEqual(response.status_code, 400)
                self.assertIn("taux", errors)
                if message:
                    self.assertEqual(set(errors), {"taux", "date_fin", "unite"})
                    self.assertEqual(errors["taux"], [message])
                    self.assertEqual(errors["date_fin"], [FIN_AVANT_DEBUT])
        self.assertFalse(Journalier.objects.exists())
        self.assertFalse(Operation.objects.exists())

    def test_one_engagement_at_a_time_extensions_included(self):
        engagement = self.engagement(jour(0), jour(30))
        api = self.api(self.personnel)
        url = f"{URL}{engagement.journalier_id}/engagements/"
        self.changer(engagement, jour(35), valider=False)
        for debut in (30, 35):
            donnees = self.donnees_engagement(jour(debut), jour(50))
            self.assertIn("date_fin", api.post(url, donnees, format="json").json())
        donnees = self.donnees_engagement(jour(36), jour(50), taux="8")
        data = api.post(url, donnees, format="json").json()
        self.assertEqual([e["taux"] for e in data["engagements"]], ["8.00", "7.50"])

    def test_the_same_name_and_birth_date_is_shown(self):
        engagement = self.engagement(nom="Mabìala")
        found = self.api(self.personnel).get(
            f"{URL}doublons/?nom=MABIALA&date_naissance=1990-03-02"
        )
        self.assertEqual([(f["id"], f["engagements"]) for f in found.json()],
                         [(engagement.journalier_id, 1)])  # fmt: skip

    def test_validated_by_the_superior_never_the_author_then_frozen(self):
        donnees = self.donnees(self.donnees_engagement(soumettre=True))
        data = self.api(self.personnel).post(URL, donnees, format="json").json()
        engagement = Engagement.objects.get()
        self.assertTrue(data["identite_fixe"])
        row = self.api(self.chef_perso).get("/api/validations/").json()[0]
        self.assertEqual((row["type_libelle"], row["agent"], row["journalier"]["nom"]),
                         ("Engagement d'un journalier", None, "Mabiala Nzuzi Joël"))  # fmt: skip
        for user, code in ((self.personnel, 403), (self.chef_service, 403), (self.chef_perso, 200)):
            with self.subTest(user.username):
                url = f"/api/validations/{row['id']}/valider/"
                self.assertEqual(self.api(user).post(url).status_code, code)
        response = self.api(self.personnel).patch(self.url(engagement), {"taux": "9"})
        self.assertEqual(response.json(), {"non_field_errors": [ENGAGEMENT_FIGE]})

    def test_the_rules_are_off(self):
        regles = RegleApprobation.objects.filter(type_operation__contains="journalier")
        self.assertEqual([r.approbation_direction_rh for r in regles], [False] * 3)

    def test_a_new_last_day_counts_once_validated_one_at_a_time(self):
        engagement = self.engagement(jour(-10), jour(20))
        changement = self.changer(engagement, jour(40), valider=False)
        response = self.api(self.personnel).post(
            self.url(engagement, "changements/"), {"date_fin": jour(5), "motif": "x"}
        )
        self.assertEqual(
            response.json(), {"non_field_errors": [registre.CHANGEMENT_EN_ATTENTE]}
        )  # fmt: skip
        self.assertEqual(registre.charger(engagement.pk).fin, jour(20))
        row = self.api(self.chef_perso).get("/api/validations/").json()[0]
        self.assertEqual((row["type_libelle"], row["journalier"]["nom"]),
                         ("Prolongation ou fin d'engagement", "Mabiala"))  # fmt: skip
        circuit.valider(changement.operation, self.chef_perso)
        self.assertEqual(registre.charger(engagement.pk).fin, jour(40))
        self.changer(engagement, jour(-1))
        self.assertEqual(registre.charger(engagement.pk).statut, "termine")

    def test_cancellation_frees_the_days(self):
        engagement = self.engagement()
        api = self.api(self.personnel)
        url = self.url(engagement, "annulation/")
        self.assertIn("motif_annulation", api.post(url, {}).json())
        data = api.post(url, {"motif_annulation": "N'est pas venu"}).json()["engagements"][0]
        self.assertEqual((data["statut"], data["annule_par_nom"]), ("annule", "personnel"))
        self.assertTrue(self.engagement(journalier=engagement.journalier))

    def test_the_filters(self):
        self.engagement(tache="Manutention", nom="Ilunga")
        self.engagement(jour(-30), jour(-20))
        api = self.api(self.personnel)
        for filtre, attendu in (
            ("", ["Ilunga", "Mabiala"]), ("?q=ilu", ["Ilunga"]), ("?tache=jard", ["Mabiala"]),
            ("?statut=termine", ["Mabiala"]), (f"?unite={self.baut.pk}", []),
            (f"?unite={self.bcar.pk}&statut=en_cours", ["Ilunga"]),
        ):  # fmt: skip
            with self.subTest(filtre):
                rows = api.get(f"{URL}{filtre}").json()["results"]
                self.assertEqual([row["journalier_nom"] for row in rows], attendu)

    def test_nothing_is_deleted_every_change_audited_and_in_no_agent_list(self):
        avant = Agent.objects.count()
        engagement = self.engagement()
        changement = self.changer(engagement, jour(40))
        for row in (engagement, engagement.journalier, changement):
            with self.assertRaisesMessage(PermissionError, NEVER_DELETED):
                row.delete()
        registre.annuler(engagement, "Erreur", self.personnel)
        entrees = EntreeAudit.objects.filter(table__app_label="journaliers")
        self.assertEqual(
            sorted((e.table.model, e.action) for e in entrees),
            [("changementengagement", "creation"), ("engagement", "creation"),
             ("engagement", "modification"), ("journalier", "creation")],
        )  # fmt: skip
        self.assertEqual(Agent.objects.count(), avant)
        self.assertEqual(self.api(self.personnel).get("/api/agents/?q=Mabiala").json()["count"], 0)

    def test_who_corrects_the_identity(self):
        engagement = self.engagement()
        url = f"{URL}{engagement.journalier_id}/"
        api = self.api(self.personnel)
        self.assertEqual(api.patch(url, {"nom": "Autre"}).status_code, 403)
        self.assertEqual(api.patch(url, {"telephone": "0810000111"}).status_code, 200)
        for user in (self.chef_perso, self.directeur):
            data = self.api(user).patch(url, {"nom": user.username}).json()
            self.assertEqual(data["nom"], user.username)


class AccesTests(Base):
    """A4."""

    def test_reading_rates_contact_and_documents_by_profile(self):
        engagement = self.engagement()
        for groupe, taux, contact in (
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
                fiche = api.get(f"{URL}{engagement.journalier_id}/").json()
                liste = api.get(URL).json()["results"]
                self.assertEqual("taux" in fiche["engagements"][0], taux)
                self.assertEqual("taux" in liste[0], taux)
                for champ in ("telephone", "courriel", "documents"):
                    self.assertEqual(champ in fiche, contact)

    def test_only_administration_du_personnel_writes(self):
        engagement = self.engagement()
        personne = f"{URL}{engagement.journalier_id}/"
        for groupe in ("Direction RH", "Rémunération", "Gestion de carrière", "Auditeur"):
            api = self.api(member(f"ecrit-{groupe}", groupe))
            with self.subTest(groupe):
                for methode, url in (
                    ("post", URL), ("post", f"{personne}engagements/"),
                    ("patch", self.url(engagement)), ("post", self.url(engagement, "changements/")),
                    ("post", self.url(engagement, "annulation/")),
                    ("post", f"{personne}documents/"),
                ):  # fmt: skip
                    self.assertEqual(getattr(api, methode)(url, {}).status_code, 403, url)

    def test_without_agents_nothing(self):
        api = self.api(member("sys", "Administrateur système"))
        self.assertEqual(api.get(URL).status_code, 403)
        self.assertIn(APIClient().get(URL).status_code, (401, 403))

    def test_the_audit_log_hides_the_rate_and_the_contact(self):
        self.api(self.personnel).post(URL, self.donnees(), format="json")
        for user, visible in ((member("aud", "Auditeur"), False), (self.directeur, True)):
            champs = set()
            for table in ("engagement", "journalier"):
                entree = EntreeAudit.objects.get(table__app_label="journaliers",
                                                 table__model=table)  # fmt: skip
                detail = self.api(user).get(f"/api/audit/entrees/{entree.pk}/").json()
                champs |= {c["champ"] for c in detail["changements"]}
            with self.subTest(user.username):
                self.assertLessEqual({"nom", "tache"}, champs)
                for champ in ("taux", "telephone", "courriel"):
                    self.assertEqual(champ in champs, visible, champ)

    def test_documents_are_encrypted_and_withdrawn(self):
        if not Parametre.objects.filter(cle=Cle.TAILLE_MAX_PIECE).exists():
            Parametre.objects.create(cle=Cle.TAILLE_MAX_PIECE, valeur=5, date_ouverture=D2015)
        engagement = self.engagement()
        api = self.api(self.personnel)
        response = api.post(f"{URL}{engagement.journalier_id}/documents/", {
            "titre": "Carte d'électeur", "fichier": SimpleUploadedFile("c.pdf", b"%PDF-1.4 carte"),
        }, format="multipart")  # fmt: skip
        self.assertEqual(response.status_code, 201, response.content)
        document = DocumentJournalier.objects.get()
        with open(document.fichier.storage.path(document.fichier.name), "rb") as stored:
            self.assertNotIn(b"carte", stored.read())
        url = f"{URL}{engagement.journalier_id}/documents/{document.pk}/"
        self.assertEqual(api.get(f"{url}fichier/").content, b"%PDF-1.4 carte")
        remuneration = self.api(member("rem", "Rémunération"))
        self.assertEqual(remuneration.get(f"{url}fichier/").status_code, 403)
        data = api.post(f"{url}retrait/", {"motif": "Mauvais dossier"}).json()["documents"][0]
        self.assertTrue(data["retire"])
        with self.assertRaisesMessage(PermissionError, NEVER_DELETED):
            document.delete()
        autre = self.engagement(nom="Autre")
        url = f"{URL}{autre.journalier_id}/documents/{document.pk}/fichier/"
        self.assertEqual(api.get(url).status_code, 404)
