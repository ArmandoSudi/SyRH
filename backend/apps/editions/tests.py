"""The templates and the documents issued. The criteria A are those of
specs/2026-12-28-document-templates/validation.md."""

import io
from datetime import date

from django.core.exceptions import ValidationError
from django.utils import timezone
from pypdf import PdfReader
from rest_framework.test import APIClient

from apps.agents.models import Affectation, Classement, Contrat, Sortie
from apps.referentiels.models import Categorie, Echelon, Grade, MotifSortie, TypeDocument
from apps.referentiels.test_access import member
from apps.validations.models import StatutOperation, TypeOperation
from apps.validations.testing import D2015, Hierarchie

from . import champs, services
from .models import CODE_FIGE, EDITION_FIGEE, DocumentEdite, ModeleDocument

URL = "/api/editions/"


def lire(contenu: bytes) -> str:
    pages = PdfReader(io.BytesIO(contenu)).pages
    return " ".join(" ".join(page.extract_text() for page in pages).split())


class EditionTests(Hierarchie):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.jean = cls.agent("Kabongo")
        cls.jean.prenom, cls.jean.sexe = "Jeanne", "F"
        cls.jean.save()
        categorie = Categorie.objects.create(code="CC", nom="Cadres", rang=90,
                                             date_ouverture=D2015)  # fmt: skip
        cls.echelons = []
        for n, nom in enumerate(("Attaché", "Chef de bureau"), start=1):
            grade = Grade.objects.create(categorie=categorie, code=f"G{n}", nom=nom, rang=90 + n,
                                         date_ouverture=D2015)  # fmt: skip
            cls.echelons.append(Echelon.objects.create(grade=grade, numero=n,
                                                       date_ouverture=D2015))  # fmt: skip

    def completer(self, promue=True):
        Contrat.objects.create(agent=self.jean, type_contrat=self.cdi, date_debut=date(2016, 2, 1))
        postes = [(self.bcar, self.f_atb, 0, date(2016, 2, 1))]
        if promue:
            postes.append((self.baut, self.f_jur, 1, date(2025, 3, 1)))
        for unite, fonction, echelon, jour in postes:
            Affectation.objects.create(agent=self.jean, unite=unite, fonction=fonction,
                                       date_effet=jour)  # fmt: skip
            Classement.objects.create(agent=self.jean, echelon=self.echelons[echelon],
                                      date_effet=jour)  # fmt: skip

    def sortir(self, jour, **extra):
        decision = TypeDocument.objects.create(code="DEC", nom="Décision", date_ouverture=D2015)
        motif = MotifSortie.objects.create(code="RET", nom="Retraite", type_document=decision,
                                           date_ouverture=D2015)  # fmt: skip
        return Sortie.objects.create(agent=self.jean, motif=motif, date_sortie=jour, **extra)

    def modele(self, code="AS"):
        return ModeleDocument.objects.get(code=code)

    def editer(self, code="AS"):
        modele = self.modele(code)
        return services.editer(modele, self.jean, services.preparer(modele, self.jean),
                               self.attache)  # fmt: skip

    def api(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_the_fields_are_checked(self):  # A1
        modele = self.modele()
        for texte, message in (("{{salaire}}", "« salaire »"), ("{{nom", "accolades"),
                               ("{{ Nom }}", "accolades")):  # fmt: skip
            modele.corps = texte
            with self.assertRaises(ValidationError) as ctx:
                modele.full_clean()
            self.assertIn(message, str(ctx.exception.message_dict["corps"]).lower())
        for modele in ModeleDocument.objects.all():
            modele.full_clean()

    def test_filled_when_the_record_is_complete(self):  # A2, A4
        self.completer()
        attente = self.operation(self.attache, TypeOperation.MUTATION, self.jean,
                                 statut=StatutOperation.SOUMISE)  # fmt: skip
        Affectation.objects.create(agent=self.jean, unite=self.scar, fonction=self.f_jur,
                                   date_effet=date(2025, 6, 1), operation=attente,
                                   reference_decision="D/1", date_decision=D2015)  # fmt: skip
        for code, attendu in (
            ("AS", "Madame Kabongo Jeanne, née à K le 1er janvier 1985"),
            ("DP", "promue du grade de « Attaché », échelon 1, "
             "au grade de « Chef de bureau », échelon 2"),
            ("DM", "précédemment Fonction ATB (Unité BCAR), est affectée à l'unité suivante : "
             "Unité BAUT"),
        ):  # fmt: skip
            document = self.editer(code)
            self.assertIn(attendu, lire(services.imprimer(document)))
            self.assertNotIn("à compléter", document.corps)

    def test_what_is_missing(self):  # A3
        textes = services.preparer(self.modele("CFS"), self.jean)
        for manque in ("dernier jour de service", "grade", "fonction"):
            self.assertIn(f"[à compléter : {manque}]", textes["corps"])
        with self.assertRaises(ValidationError) as ctx:
            services.editer(self.modele("CFS"), self.jean, textes, self.attache)
        self.assertIn("grade", str(ctx.exception.message_dict["corps"]))

    def test_after_the_exit(self):  # A4
        self.completer(promue=False)
        self.sortir(date(2024, 12, 31))
        corps = services.preparer(self.modele("CFS"), self.jean)["corps"]
        self.assertIn("du 1er février 2016 au **31 décembre 2024**, soit 8 ans et 11 mois", corps)
        self.assertIn("la fonction de Fonction ATB (Unité BCAR), au grade de « Attaché »", corps)

    def test_numbers_and_what_is_kept(self):  # A5, A6
        self.completer()
        an = timezone.localdate().year
        un, deux, autre = self.editer(), self.editer(), self.editer("DP")
        self.assertEqual([d.numero for d in (un, deux, autre)],
                         [f"AS/0001/{an}", f"AS/0002/{an}", f"DP/0001/{an}"])  # fmt: skip
        avant = lire(services.imprimer(un))
        modele = self.modele()
        modele.corps, modele.actif = "Autre", False
        modele.save()
        self.assertEqual(lire(services.imprimer(un)), avant)
        modele.code = "XX"
        with self.assertRaisesMessage(ValidationError, CODE_FIGE):
            modele.full_clean()
        with self.assertRaisesMessage(ValidationError, services.HORS_USAGE):
            services.preparer(modele, self.jean)
        un.corps = "Autre"
        with self.assertRaisesMessage(PermissionError, EDITION_FIGEE):
            un.save()
        with self.assertRaises(PermissionError):
            un.delete()
        with self.assertRaisesMessage(ValidationError, services.MOTIF):
            services.annuler(un, " ", self.attache)
        annule = services.annuler(un, "Erreur de nom", self.attache)
        self.assertIn("ANNULÉ", lire(services.imprimer(annule)))
        self.assertNotIn("ANNULÉ", avant)
        with self.assertRaisesMessage(ValidationError, services.DEJA_ANNULE):
            services.annuler(un, "Encore", self.attache)

    def test_awkward_characters(self):  # A7
        textes = {"titre": "A & B <b>", "corps": "**gras** <i>x</i> ** & 2 ** 3\n- un\n- deux",
                  "signataire": "D&G"}  # fmt: skip
        lu = lire(services.essayer(textes))
        for attendu in ("A & B <b>", "gras <i>x</i> ** & 2 ** 3", "D&G", "EXEMPLE"):
            self.assertIn(attendu, lu)
        services.essayer(textes | {"corps": "mot " * 2400})  # several pages

    def test_the_api(self):  # A1, A3, A8
        self.completer()
        client = self.api(self.attache)
        modeles, documents = f"{URL}modeles/", f"{URL}documents/"
        corps = {"code": "at", "nom": "Essai", "genre": "attestation", "corps": "{{x}}",
                 "signataire": "DRH"}  # fmt: skip
        self.assertEqual(set(client.post(modeles, corps, format="json").json()), {"corps"})
        cree = client.post(modeles, corps | {"corps": "{{nom_complet}}"}, format="json").json()
        self.assertEqual((cree["code"], cree["documents"]), ("AT", 0))
        self.assertEqual(client.post(modeles, corps | {"corps": "a", "code": "AT"},
                                     format="json").status_code, 400)  # fmt: skip
        self.assertEqual(len(client.get(f"{modeles}champs/").json()), len(champs.CHAMPS))
        essai = client.post(f"{modeles}essai/", {"titre": "T", "corps": "{{nom_complet}}",
                                                 "signataire": "S"})  # fmt: skip
        self.assertIn("Mwamba Ilunga Agnès", lire(essai.content))
        choix = {"agent": self.jean.pk, "modele": self.modele().pk}
        textes = client.post(f"{documents}preparer/", choix, format="json").json()
        fait = client.post(documents, choix | textes, format="json")
        self.assertEqual(fait.status_code, 201)
        url = f"{documents}{fait.json()['id']}/"
        self.assertEqual(client.get(modeles).json()[0]["documents"], 1)
        self.assertEqual(client.get(f"{url}pdf/")["Content-Type"], "application/pdf")
        self.assertEqual(client.post(f"{url}annuler/", {}, format="json").status_code, 400)
        lecteur, autre = self.api(self.directeur), self.api(member("s", "Social"))
        self.assertEqual(len(lecteur.get(f"{documents}?agent={self.jean.pk}").json()), 1)
        self.assertEqual(lecteur.get(f"{url}pdf/").status_code, 200)
        self.assertEqual(autre.get(f"{documents}?agent={self.jean.pk}").status_code, 403)
        self.assertEqual(autre.get(f"{url}pdf/").status_code, 403)
        for qui in (lecteur, autre):
            self.assertEqual(qui.post(documents, choix | textes, format="json").status_code, 403)
            self.assertEqual(qui.post(f"{url}annuler/", {"motif": "x"}).status_code, 403)
            self.assertEqual(qui.post(modeles, corps, format="json").status_code, 403)
        self.assertEqual(client.delete(url).status_code, 404)
        self.assertEqual(DocumentEdite.objects.get().cree_par, self.attache)
