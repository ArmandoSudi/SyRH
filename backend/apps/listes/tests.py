"""The list builder. The criteria A are those of specs/2026-12-28-list-builder/validation.md."""

import io
import json
from datetime import date, datetime

from django.core.exceptions import ValidationError
from django.db import connection
from django.test.utils import CaptureQueriesContext
from openpyxl import load_workbook
from pypdf import PdfReader
from rest_framework.test import APIClient

from apps.agents.models import (
    Absence,
    Affectation,
    Classement,
    Conjoint,
    Contrat,
    Coordonnees,
    Enfant,
)  # fmt: skip
from apps.referentiels.models import Categorie, Cle, Echelon, Grade, Parametre, TypeAbsence
from apps.referentiels.test_access import member
from apps.validations.models import StatutOperation, TypeOperation
from apps.validations.testing import D2015, Hierarchie

from . import moteur
from .models import ListeEnregistree
from .sources import SOURCES, STANDARDS, Demande

URL = "/api/listes/"
JOUR = date(2026, 6, 30)
QUAND = Demande(JOUR, date(2020, 1, 1), JOUR)


class ListeTests(Hierarchie):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        categorie = Categorie.objects.create(code="CC", nom="Cadres", rang=90,
                                             date_ouverture=D2015)  # fmt: skip
        grade = Grade.objects.create(categorie=categorie, code="G1", nom="Attaché", rang=91,
                                     date_ouverture=D2015)  # fmt: skip
        cls.echelons = [Echelon.objects.create(grade=grade, numero=n, date_ouverture=D2015)
                        for n in (1, 2)]  # fmt: skip
        for cle, valeur in ((Cle.AGE_RETRAITE, 65), (Cle.DUREE_CARRIERE, 30),
                            (Cle.AGE_LIMITE_ENFANT, 25)):  # fmt: skip
            Parametre.objects.create(cle=cle, valeur=valeur, date_ouverture=D2015)
        cls.jean, cls.vide = cls.agent("Élonga"), cls.agent("Bope")
        a = cls.jean
        Contrat.objects.create(agent=a, type_contrat=cls.cdi, date_debut=date(2016, 2, 1))
        Affectation.objects.create(agent=a, unite=cls.bcar, fonction=cls.f_atb,
                                   date_effet=date(2016, 2, 1))  # fmt: skip
        Affectation.objects.create(agent=a, unite=cls.baut, fonction=cls.f_atb,
                                   date_effet=date(2025, 3, 1), reference_decision="D/9",
                                   date_decision=date(2025, 2, 1))  # fmt: skip
        Classement.objects.create(agent=a, echelon=cls.echelons[0], date_effet=date(2016, 2, 1))
        Classement.objects.create(agent=a, echelon=cls.echelons[1], date_effet=date(2025, 3, 1),
                                  reference_decision="D/10", date_decision=D2015)  # fmt: skip
        Coordonnees.objects.create(agent=a, adresse="1, avenue X", ville="Kinshasa",
                                   telephone="+243810000001")  # fmt: skip
        Conjoint.objects.create(agent=a, nom="Mbuyi", date_naissance=date(1988, 1, 1),
                                lieu_naissance="K", date_mariage=date(2017, 1, 1))  # fmt: skip
        Enfant.objects.create(agent=a, nom="Élonga", prenom="Grâce", sexe="F",
                              date_naissance=date(2018, 5, 1), lieu_naissance="K")  # fmt: skip
        cls.type = TypeAbsence.objects.create(code="ZZ", nom="Mission", date_ouverture=D2015)
        cls.absence = Absence.objects.create(agent=a, type=cls.type, date_debut=date(2024, 4, 1),
                                             date_fin=date(2024, 4, 5))  # fmt: skip

    def lire(self, source, colonnes, filtres=(), tris=(), quand=QUAND, user=None):
        definition = moteur.verifier(
            {"source": source, "colonnes": colonnes.split(),
             "filtres": [dict(zip(("colonne", "operateur", "valeur"), f, strict=True))
                         for f in filtres],
             "tris": [{"colonne": c, "decroissant": d} for c, d in tris]},
            user or self.directeur,
        )  # fmt: skip
        return moteur.executer(definition, quand).lignes

    def api(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_every_column(self):  # A1
        for cle, source in SOURCES.items():
            with self.subTest(cle):
                lignes = self.lire(cle, " ".join(c.cle for c in source.colonnes))
                self.assertTrue(lignes or cle == "formations")
        (ligne,) = self.lire(
            "agents",
            "agent service fonction grade echelon type_contrat date_engagement anciennete "
            "statut marie enfants telephone age retraite",
            [("matricule", "contient", self.jean.matricule)],
        )
        self.assertEqual(ligne, [
            "Élonga", "Unité SCAR", "Fonction ATB",
            "Attaché", 2, self.cdi.nom, date(2016, 2, 1), 10, "En activité", "Oui", 1,
            "+243810000001", 41,
            date(2046, 1, 31),
        ])  # fmt: skip
        (ligne,) = self.lire("agents", "agent service grade age statut enfants",
                             [("agent", "contient", "bope")])  # fmt: skip
        self.assertEqual(ligne, ["Bope", None, None, 41, "Sans contrat", 0])

    def test_filters_and_sorts(self):  # A2
        def agents(*filtres, tris=()):
            lus = self.lire("agents", "agent", [*filtres], tris)
            return [n for (n,) in lus if n in ("Élonga", "Bope")]

        for filtre, attendu in (
            (("agent", "contient", "ELONGA"), ["Élonga"]),
            (("grade", "parmi", ["Attaché"]), ["Élonga"]),
            (("grade", "sauf", ["Attaché"]), ["Bope"]),
            (("grade", "parmi", [""]), ["Bope"]),
            (("grade", "vide", None), ["Bope"]),
            (("grade", "rempli", None), ["Élonga"]),
            (("echelon", "entre", [2, None]), ["Élonga"]),
            (("echelon", "entre", [None, "1.5"]), []),
            (("date_engagement", "entre", ["2016-02-01", "2016-02-01"]), ["Élonga"]),
        ):
            with self.subTest(filtre):
                self.assertEqual(agents(filtre), attendu)
        for sens in (True, False):  # the empty ones last, both ways
            self.assertEqual(agents(tris=[("grade", sens)]), ["Élonga", "Bope"])
        self.assertEqual(agents(tris=[("agent", True)]), ["Élonga", "Bope"])
        self.assertEqual(agents(tris=[("nationalite", True), ("agent", False)]), ["Bope", "Élonga"])

    def test_refused(self):  # A2
        for source, colonnes, filtres, champ in (
            ("x", "a", (), "source"),
            ("agents", "", (), "colonnes"),
            ("agents", "salaire", (), "colonnes"),
            ("agents", "agent", [("agent", "entre", [1, 2])], "filtres"),
            ("agents", "agent", [("age", "entre", ["x", 2])], "filtres"),
            ("agents", "agent", [("age", "entre", [None, None])], "filtres"),
            ("agents", "agent", [("date_naissance", "entre", ["2026-02-30", None])], "filtres"),
            ("agents", "agent", [("sexe", "parmi", [])], "filtres"),
            ("agents", "agent", [("agent", "contient", " ")], "filtres"),
            ("agents", "agent", [("agent", "contient", "a")] * 11, "filtres"),
        ):
            with self.subTest(champ=champ, filtres=filtres):
                with self.assertRaises(ValidationError) as ctx:
                    self.lire(source, colonnes, filtres)
                self.assertEqual(set(ctx.exception.message_dict), {champ})

    def test_the_contact_details(self):  # A3
        social = member("s", "Social")
        for colonnes, filtres, tris in (
            ("telephone", (), ()),
            ("agent", [("telephone", "contient", "1")], ()),
            ("agent", (), [("telephone", False)]),
        ):
            with self.assertRaises(ValidationError):
                self.lire("agents", colonnes, filtres, tris, user=social)
        ListeEnregistree.objects.create(
            nom="Téléphones", partagee=True, cree_par=self.directeur,
            definition={"source": "agents", "colonnes": ["telephone"], "filtres": [], "tris": []},
        )  # fmt: skip
        self.assertEqual(self.api(social).get(URL).json(), [])
        self.assertEqual(len(self.api(self.directeur).get(URL).json()), 1)
        cles = {c["cle"] for c in self.api(social).get(f"{URL}sources/").json()["sources"][0][
            "colonnes"]}  # fmt: skip
        self.assertNotIn("telephone", cles)
        self.assertIn("agent", cles)

    def test_validated_and_on_the_day(self):  # A4
        attente = self.operation(self.attache, TypeOperation.ABSENCE, self.jean,
                                 statut=StatutOperation.SOUMISE)  # fmt: skip
        Absence.objects.create(agent=self.jean, type=self.type, date_debut=date(2024, 5, 1),
                               date_fin=date(2024, 5, 2), operation=attente)  # fmt: skip
        self.assertEqual(self.lire("absences", "unite debut fin jours"),
                         [["Unité BCAR", date(2024, 4, 1), date(2024, 4, 5), 5]])  # fmt: skip
        self.assertEqual(self.lire("absences", "agent", quand=Demande(JOUR, JOUR, JOUR)), [])
        lignes = self.lire("mouvements", "date mouvement avant apres reference",
                           [("agent", "contient", "elonga")])  # fmt: skip
        self.assertEqual(lignes, [
            [date(2025, 3, 1), "Mutation", "Unité BCAR, Fonction ATB", "Unité BAUT, Fonction ATB",
             "D/9"],
            [date(2025, 3, 1), "Avancement d'échelon", "Attaché, échelon 1", "Attaché, échelon 2",
             "D/10"],
        ])  # fmt: skip
        self.assertEqual(
            self.lire("dependants", "dependant lien age a_charge"),
            [["Mbuyi", "Conjoint", 38, "Oui"], ["Élonga Grâce", "Fille", 8, "Oui"]],
        )

    def test_the_number_of_queries(self):  # A5
        def requetes(cle) -> int:
            with CaptureQueriesContext(
                connection,
            ) as lues:
                self.lire(cle, " ".join(c.cle for c in SOURCES[cle].colonnes))
            return len(lues)

        requetes("agents")  # the reader's permissions, read once
        avant = {cle: requetes(cle) for cle in SOURCES}
        for n in range(4):
            agent = self.agent(f"Nouveau{n}")
            Contrat.objects.create(agent=agent, type_contrat=self.cdi, date_debut=date(2020, 1, 1))
            Enfant.objects.create(agent=agent, nom=f"E{n}", sexe="M",
                                  date_naissance=date(2019, 1, 1), lieu_naissance="K")  # fmt: skip
            Absence.objects.create(agent=agent, type=self.type, date_debut=date(2024, 4, 1),
                                   date_fin=date(2024, 4, 2))  # fmt: skip
        self.assertEqual({cle: requetes(cle) for cle in SOURCES}, avant)

    def test_the_files(self):  # A6
        client = self.api(self.directeur)
        definition = {"source": "agents", "colonnes": ["agent", "echelon", "date_engagement"],
                      "filtres": [{"colonne": "agent", "operateur": "contient", "valeur": "nga"}],
                      "tris": []}  # fmt: skip

        def exporter(forme, definition=definition):
            corps = {"definition": definition, "format": forme, "titre": "Ma liste & moi",
                     "jour": "2026-06-30"}  # fmt: skip
            return client.post(f"{URL}export/", {"demande": json.dumps(corps)})

        type(self.jean).objects.get(pk=self.jean.pk)
        self.jean.nom = "=1+1 nga"
        self.jean.save()
        wb = load_workbook(io.BytesIO(exporter("excel").content))
        ligne = next(wb["Liste"].iter_rows(min_row=2))
        self.assertEqual([c.value for c in ligne], ["=1+1 nga", 2, datetime(2016, 2, 1)])
        self.assertEqual(ligne[0].data_type, "s")
        self.assertIn("Agent : contient « nga »", [r[0].value for r in wb["Critères"].iter_rows()])
        reponse = exporter("pdf")
        lu = PdfReader(io.BytesIO(reponse.content)).pages[0].extract_text()
        for attendu in ("Ma liste & moi", "=1+1 nga", "01/02/2016", "1 ligne"):
            self.assertIn(attendu, lu)
        toutes = [c.cle for c in SOURCES["agents"].colonnes[:13]]
        refus = exporter("pdf", definition | {"colonnes": toutes})
        self.assertEqual((refus.status_code, set(refus.json())), (400, {"colonnes"}))
        self.assertEqual(client.post(f"{URL}export/", {"demande": "{"}).status_code, 400)

    def test_saved_lists(self):  # A7
        moi, autre = self.api(self.attache), self.api(self.directeur)
        definition = {"source": "agents", "colonnes": ["agent"], "filtres": [], "tris": []}
        corps = {"nom": "Ma liste", "definition": definition}
        self.assertEqual(moi.post(URL, corps | {"nom": ""}, format="json").status_code, 400)
        cree = moi.post(URL, corps, format="json").json()
        self.assertEqual(autre.get(URL).json(), [])
        url = f"{URL}{cree['id']}/"
        self.assertEqual(autre.patch(url, {"nom": "x"}, format="json").status_code, 404)
        self.assertTrue(moi.patch(url, {"partagee": True}, format="json").json()["partagee"])
        (lue,) = autre.get(URL).json()
        self.assertEqual((lue["nom"], lue["mienne"], lue["definition"]),
                         ("Ma liste", False, definition))  # fmt: skip
        self.assertEqual(autre.patch(url, {"nom": "x"}, format="json").status_code, 403)
        self.assertEqual(autre.post(f"{url}retirer/").status_code, 403)
        self.assertEqual(moi.post(f"{url}retirer/").status_code, 204)
        self.assertEqual(moi.get(URL).json(), [])
        self.assertEqual(
            self.api(member("adm", "Administrateur système")).get(URL).status_code, 403
        )

    def test_the_standard_lists(self):  # A8
        client = self.api(self.attache)
        for standard in STANDARDS:
            with self.subTest(standard["cle"]):
                corps = {"definition": standard["definition"], "du": "2020-01-01",
                         "au": "2026-06-30"}  # fmt: skip
                reponse = client.post(f"{URL}apercu/", corps, format="json")
                self.assertEqual(reponse.status_code, 200, reponse.json())
        reponse = client.get(f"{URL}valeurs/?source=agents&colonne=grade")
        self.assertEqual(reponse.json(), ["Attaché", ""])
        self.assertEqual(client.get(f"{URL}valeurs/?source=agents&colonne=agent").status_code, 400)
        corps = {"definition": STANDARDS[-1]["definition"], "du": "2026-02-01", "au": "2026-01-01"}
        self.assertEqual(client.post(f"{URL}apercu/", corps, format="json").status_code, 400)
