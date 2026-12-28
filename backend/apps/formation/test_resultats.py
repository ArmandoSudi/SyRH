"""Results and certificates. The criteria A are those of
specs/2026-12-28-training-results/validation.md."""

from datetime import date, timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.agents.models import Document
from apps.agents.test_documents import PDF, PNG, upload
from apps.referentiels.models import Cle, Parametre, PieceRequise, TypeDocument
from apps.referentiels.test_access import member
from apps.validations.testing import D2015

from . import resultats, sessions
from .models import Inscription
from .test_sessions import Base


class ResultatTests(Base):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        Parametre.objects.get_or_create(
            cle=Cle.TAILLE_MAX_PIECE, defaults={"valeur": 10, "date_ouverture": D2015}
        )
        cls.crf = TypeDocument.objects.create(code="CRF", nom="Certificat", date_ouverture=D2015)
        cls.exigence = PieceRequise.objects.create(
            evenement="formation", type_document=cls.crf, obligatoire=False, date_ouverture=D2015
        )

    def suivie(self, *agents, **champs):
        session = self.session(**champs)
        return session, self.inscrire(session, *agents, valider=True)

    def saisir(self, session, *lignes):
        resultats.enregistrer(session, [
            {"id": i.pk, "presence": presence, "heures_suivies": heures, "resultat": resultat}
            for i, presence, heures, resultat in lignes
        ], self.saisie)  # fmt: skip

    def joindre(self, inscription, contenu=PDF, **champs):
        resultats.joindre(inscription, self.saisie, fichier=upload(contenu, "c.pdf"), **champs)
        inscription.refresh_from_db()
        return inscription.certificat

    def test_when_the_session_is_over(self):  # A1
        jour = timezone.localdate()
        session, [i] = self.suivie(self.jean, debut=jour - timedelta(days=1), fin=jour)
        ligne = (i, "present", None, "reussite")
        self.assertEqual(self.erreurs(self.saisir, session, ligne), {"": [resultats.PAS_FINIE]})
        session = self.session()
        [i] = self.inscrire(session, self.anne)
        ligne = (i, "present", None, "reussite")
        self.assertEqual(self.erreurs(self.saisir, session, ligne), {"": [resultats.INCONNUE]})
        self.assertEqual(self.erreurs(self.saisir, session), {"": [resultats.RIEN]})

    def test_the_lines(self):  # A2, A3
        session, [jean, anne] = self.suivie(self.jean, self.anne)
        lues = self.erreurs(self.saisir, session, (jean, "present", None, "reussite"),
                            (anne, "partiel", 21, "echec"))  # fmt: skip
        self.assertEqual(lues, {"lignes": ["Anne : indiquez entre 1 et 20 heures suivies."]})
        jean.refresh_from_db()
        self.assertEqual(jean.presence, "")
        for ligne, extrait in (((anne, "", None, ""), "présence"),
                               ((anne, "present", None, ""), "résultat")):  # fmt: skip
            self.assertIn(extrait, str(self.erreurs(self.saisir, session, ligne)))
        self.saisir(session, (jean, "partiel", 14, "reussite"), (anne, "absent", 9, "echec"))
        [jean, anne] = Inscription.objects.order_by("pk")
        self.assertEqual((jean.heures, anne.heures, anne.resultat), (14, 0, ""))
        self.assertEqual((jean.acquise, anne.acquise), (True, False))
        self.saisir(session, (jean, "present", 14, "echec"))
        jean = Inscription.objects.get(pk=jean.pk)
        self.assertEqual((jean.heures, jean.heures_suivies, jean.acquise), (21, None, False))
        for faux in ({"presence": "partiel", "heures_suivies": None}, {"resultat": ""},
                     {"presence": "absent"}, {"presence": ""}):  # fmt: skip
            with self.assertRaises(IntegrityError), transaction.atomic():
                for champ, valeur in faux.items():
                    setattr(jean, champ, valeur)
                jean.save()
            jean = Inscription.objects.get(pk=jean.pk)

    def test_the_certificate(self):  # A4
        session, [i] = self.suivie(self.jean)
        self.assertEqual(self.erreurs(self.joindre, i), {"": [resultats.CERTIFICAT_SANS_PRESENCE]})
        self.saisir(session, (i, "absent", None, ""))
        self.assertEqual(self.erreurs(self.joindre, i), {"": [resultats.CERTIFICAT_ABSENT]})
        self.saisir(session, (i, "present", None, "reussite"))
        lues = self.erreurs(resultats.joindre, i, self.saisie, intitule="Certificat")
        self.assertEqual(lues, {"fichier": [resultats.FICHIER_REQUIS]})
        premier = self.joindre(i, intitule=" Certificat  Excel ")
        self.assertEqual((premier.agent, premier.type_document), (self.jean, self.crf))
        self.assertEqual(i.certificat_intitule, "Certificat Excel")
        resultats.joindre(i, self.saisie, intitule="Certificat Excel 2")
        self.assertEqual(self.joindre(i), premier)  # the same file again
        second = self.joindre(i, PNG)
        premier.refresh_from_db()
        self.assertEqual((premier.retire, premier.motif_retrait), (True, resultats.REMPLACE))
        self.assertIn("était présent",
                      str(self.erreurs(self.saisir, session, (i, "absent", None, ""))))  # fmt: skip
        second.retirer("Mauvais agent", self.saisie)
        self.assertIsNone(resultats.certificat(Inscription.objects.get(pk=i.pk)))
        self.saisir(session, (i, "absent", None, ""))

    def test_the_type_of_the_certificate(self):  # A5
        session, [i] = self.suivie(self.jean)
        self.saisir(session, (i, "present", None, "reussite"))
        dip = TypeDocument.objects.create(code="DIP", nom="Diplôme", date_ouverture=D2015)
        PieceRequise.objects.create(evenement="formation", type_document=dip, obligatoire=False,
                                    date_ouverture=D2015)  # fmt: skip
        self.assertIn("type_document", self.erreurs(self.joindre, i))
        self.assertEqual(self.joindre(i, type_document=dip.pk).type_document, dip)
        for exigence in PieceRequise.objects.all():
            exigence.date_fermeture = date(2020, 1, 1)
            exigence.save()
        self.assertEqual(self.erreurs(self.joindre, i, PNG), {"fichier": [resultats.SANS_TYPE]})
        self.assertEqual(Document.objects.count(), 1)

    def test_a_session_with_results(self):  # A6
        session, [i] = self.suivie(self.jean)
        self.saisir(session, (i, "partiel", 14, "echec"))
        jour = timezone.localdate()
        for faire in (lambda: sessions.annuler(session, "x", self.saisie),
                      lambda: sessions.retirer(i, "x", self.saisie),
                      lambda: sessions.enregistrer(self.saisie, session, date_fin=jour),
                      lambda: sessions.enregistrer(self.saisie, session, heures=14)):  # fmt: skip
            self.assertIn("Des résultats sont enregistrés", str(self.erreurs(faire)))
        session.refresh_from_db()
        sessions.enregistrer(self.saisie, session, heures=15)

    def test_the_api_and_the_record(self):  # A7, A8
        session, [i] = self.suivie(self.jean)
        self.inscrire(self.session(date(2026, 4, 6), date(2026, 4, 7)), self.jean)  # waiting
        client = self.api()
        url = f"/api/formation/sessions/{session.pk}/"
        [ligne] = client.get("/api/formation/sessions/?annee=2026").json()[1:]
        self.assertEqual(ligne["a_saisir"], 1)
        corps = {"lignes": [{"id": i.pk, "presence": "present", "resultat": "reussite"}]}
        lue = client.post(f"{url}resultats/", corps, format="json").json()
        self.assertEqual((lue["a_saisir"], lue["types_certificat"]),
                         (0, [{"id": self.crf.pk, "nom": "Certificat"}]))  # fmt: skip
        depot = f"/api/formation/inscriptions/{i.pk}/certificat/"
        envoi = {"intitule": "Certificat Excel", "fichier": upload()}
        self.assertEqual(client.post(depot, envoi).status_code, 204)
        carriere = self.api(member("gc", "Gestion de carrière"))
        fiche = f"/api/formation/agents/{self.jean.pk}/"
        lue = carriere.get(fiche).json()
        [formation] = lue["formations"]
        self.assertEqual((formation["formation"], formation["heures"], formation["resultat"]),
                         ("Excel", 21, "reussite"))  # fmt: skip
        self.assertEqual(lue["competences"], ["Tableaux croisés"])
        document = formation["certificat"]["id"]
        fichier = f"/api/agents/{self.jean.pk}/documents/{document}/fichier/"
        self.assertEqual(carriere.get(fichier).status_code, 200)
        for chemin in (f"{url}resultats/", depot):
            self.assertEqual(carriere.post(chemin, corps, format="json").status_code, 403)
            lu = self.api(self.directeur).post(chemin, corps, format="json")
            self.assertEqual(lu.status_code, 403)
        self.assertEqual(carriere.get("/api/formation/agents/999999/").status_code, 404)
