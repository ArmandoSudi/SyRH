"""The training statistics. The criteria A are those of
specs/2026-12-28-training-statistics/validation.md."""

from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO

from django.utils import timezone
from openpyxl import load_workbook

from apps.agents.models import Affectation
from apps.referentiels.test_access import member

from . import resultats, sessions
from .models import Formation
from .statistiques import statistiques
from .test_sessions import Base

URL = "/api/formation/statistiques/"
AN = 2024


class StatistiquesTests(Base):
    def suivre(self, debut, presences, **champs):
        """A session over, its agents enrolled, their attendance entered when given."""
        session = self.session(debut, debut + timedelta(days=1), **champs)
        rows = self.inscrire(session, *presences, valider=True)
        lignes = [
            {"id": i.pk, "presence": p, "heures_suivies": 5 if p == "partiel" else None,
             "resultat": "" if p == "absent" else "reussite"}
            for i in rows if (p := presences[i.agent])
        ]  # fmt: skip
        if lignes:
            resultats.enregistrer(session, lignes, self.saisie)
        return session

    def lire(self, lecture, annee=AN):
        return {
            r.nom: (len(r.agents), r.participations, r.heures, r.cout)
            for r in statistiques(annee).lectures[lecture]
        }

    def setUp(self):
        self.jean.sexe, self.anne.sexe = "M", "F"
        self.anne.save()
        self.marc = self.engager("Marc")
        self.anglais = Formation.objects.create(intitule="Anglais", domaine="Langues")
        self.planifier(AN, self.excel, self.anglais)
        for agent, unite in ((self.jean, self.bcar), (self.anne, self.drh)):
            Affectation.objects.create(agent=agent, unite=unite, fonction=self.f_jur,
                                       date_effet=date(2020, 1, 1))  # fmt: skip
        Affectation.objects.create(agent=self.jean, unite=self.drh, fonction=self.f_jur,
                                   date_effet=date(AN, 6, 1))  # fmt: skip
        self.suivre(date(AN, 3, 4), {self.jean: "present", self.anne: "absent"})
        self.suivre(date(AN, 7, 1), {self.jean: "partiel"}, formation=self.anglais, cout=None)
        self.suivre(date(AN, 9, 2), {self.marc: None}, cout=Decimal(100))

    def test_who_is_trained(self):  # A2, A3, A4, A5
        self.assertEqual(
            self.lire("sexe"), {"Féminin": (0, 0, 0, 450), "Masculin": (1, 2, 26, 550)}
        )
        self.assertEqual(self.lire("service"), {
            "Unité DRH": (1, 1, 5, 450), "Unité SCAR": (1, 1, 21, 450),
            "Sans service": (0, 0, 0, 100),
        })  # fmt: skip
        self.assertEqual(
            self.lire("formation"), {"Anglais": (1, 1, 5, 0), "Excel": (1, 1, 21, 1000)}
        )
        self.assertEqual(list(self.lire("categorie")), ["Sans catégorie"])
        lues = statistiques(AN)
        self.assertEqual((lues.a_saisir, lues.sans_cout, lues.total.cout), (1, 1, 1000))
        feminin, masculin = lues.lectures["sexe"]
        self.assertEqual((len(feminin.effectif), feminin.part), (1, 0.0))
        self.assertEqual(masculin.part, round(100 / len(masculin.effectif), 1))

    def test_what_counts(self):  # A1
        avant = statistiques(AN).total
        sessions.annuler(self.session(date(AN, 10, 1), date(AN, 10, 2)), "Reportée", self.saisie)
        self.inscrire(self.session(date(AN, 11, 4), date(AN, 11, 5)), self.jean)  # not validated
        self.assertEqual(statistiques(AN).total, avant)
        self.assertEqual(statistiques(AN).sans_participant, 900)
        jour = timezone.localdate()
        futur = jour + timedelta(days=400)
        self.session(futur, futur)
        self.assertEqual(statistiques(futur.year).sans_cout, 0)
        self.assertEqual(statistiques(futur.year).jour, jour)

    def test_the_api_and_the_file(self):  # A6, A7
        lue = self.api(self.directeur).get(f"{URL}?annee={AN}").json()
        self.assertEqual((lue["total"]["cout"], lue["total"]["agents"]), ("1000.00", 1))
        self.assertEqual([r["nom"] for r in lue["lectures"]["sexe"]], ["Féminin", "Masculin"])
        self.assertEqual(self.api(member("s", "Social")).get(URL).status_code, 403)
        reponse = self.api().get(f"{URL}excel/?annee={AN}")
        wb = load_workbook(BytesIO(reponse.content))
        self.assertEqual(wb.sheetnames, ["Par service", "Par sexe", "Par catégorie",
                                         "Par formation", "Participations"])  # fmt: skip
        self.assertEqual([c.value for c in wb["Par sexe"][4]][3:], [1, 2, 26, 1000])
        self.assertEqual(wb["Participations"].max_row, 5)
