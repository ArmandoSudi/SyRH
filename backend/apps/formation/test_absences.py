"""Training and absences. The criteria A are those of
specs/2026-12-28-training-absences/validation.md."""

from datetime import date, timedelta

from django.utils import timezone

from apps.agents import releves
from apps.agents.formations import Periode, hors_formation
from apps.agents.jours_paie import decompte
from apps.agents.models import Absence, Sortie
from apps.agents.presences import presences
from apps.referentiels.models import Cle, MotifSortie, Parametre, TypeAbsence, TypeDocument
from apps.referentiels.test_access import member
from apps.validations import services
from apps.validations.models import StatutOperation as S
from apps.validations.models import TypeOperation
from apps.validations.testing import D2015

from . import resultats, sessions
from .test_sessions import LUNDI, VENDREDI, Base

MARDI, MERCREDI = date(2026, 3, 3), date(2026, 3, 4)
MARS = date(2026, 3, 1)


class AbsenceTests(Base):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        Parametre.objects.get_or_create(
            cle=Cle.JOURS_BASE_PAIE, defaults={"valeur": 26, "date_ouverture": D2015}
        )
        types = {
            "injustifiee": {"effet_paie": "non_remuneree", "compte_absenteisme": True},
            "maladie": {"compte_absenteisme": True},
            "conge": {"compte_conge": True},
        }
        for nom, champs in types.items():
            setattr(cls, nom, TypeAbsence.objects.create(
                code=f"T{nom[:3]}".upper(), nom=nom.capitalize(), date_ouverture=D2015, **champs
            ))  # fmt: skip

    def absenter(self, type_, debut=LUNDI, fin=VENDREDI, agent=None, statut=S.VALIDEE):
        row = Absence(agent=agent or self.jean, type=type_, date_debut=debut, date_fin=fin)
        row.full_clean()
        row.save()
        row.operation = self.operation(self.saisie, TypeOperation.ABSENCE, row.agent, statut=statut)
        row.save(update_fields=["operation"])
        return row

    def former(self, debut=MARDI, fin=MERCREDI, *agents):
        session = self.session(debut, fin)
        return session, self.inscrire(session, *(agents or [self.jean]), valider=True)[0]

    def jours(self) -> int:
        comptes = decompte(MARS, MARS)[MARS].get(self.jean.pk, {})
        return sum(c.jours for c in comptes.values())

    def test_the_days_left(self):
        def restes(*formations):
            lues = [Periode(date(2026, 3, a), date(2026, 3, b), "") for a, b in formations]
            return [(a.day, b.day) for a, b in hors_formation(LUNDI, VENDREDI, lues)]

        self.assertEqual(restes(), [(2, 6)])
        self.assertEqual(restes((3, 4)), [(2, 2), (5, 6)])
        self.assertEqual(restes((5, 9), (1, 2)), [(3, 4)])
        self.assertEqual(restes((1, 9)), [])
        self.assertEqual(restes((8, 9)), [(2, 6)])

    def test_unpaid_days_for_pay(self):  # A1, A2
        self.absenter(self.injustifiee)
        self.assertEqual(self.jours(), 5)
        session, i = self.former()
        self.assertEqual(self.jours(), 3)
        resultats.enregistrer(session, [{"id": i.pk, "presence": "absent"}], self.saisie)
        self.assertEqual(self.jours(), 5)
        ligne = {"id": i.pk, "presence": "present", "resultat": "reussite"}
        resultats.enregistrer(session, [ligne], self.saisie)
        self.assertEqual(self.jours(), 3)
        autre, i = self.former(LUNDI, LUNDI)
        self.assertEqual(self.jours(), 2)
        sessions.retirer(i, "Malade", self.saisie)
        self.assertEqual(self.jours(), 3)
        autre, _ = self.former(LUNDI, LUNDI)
        sessions.annuler(autre, "Salle fermée", self.saisie)
        self.assertEqual(self.jours(), 3)

    def test_a_month_already_sent(self):  # A3
        self.absenter(self.injustifiee)
        services.valider(releves.soumettre(MARS, self.saisie).operation, self.chef_bureau)
        avril = date(2026, 4, 1)
        self.assertEqual(releves.corrections(avril), [])
        self.former()
        [ligne] = releves.corrections(avril)
        self.assertEqual((ligne.mois, ligne.jours, ligne.calendaires), (MARS, -2, -2))

    def test_the_attendance_report(self):  # A4
        self.absenter(self.injustifiee)
        self.former(MARDI, date(2026, 3, 11))
        self.absenter(self.maladie, date(2026, 3, 10), date(2026, 3, 12))
        ligne = next(li for li in presences(MARS)["agents"] if li["agent"] == self.jean.pk)
        self.assertEqual(ligne["formation"], 5)  # Tuesday to Friday, then Monday
        self.assertEqual(ligne["absents"], {self.injustifiee.pk: 1, self.maladie.pk: 3})
        self.assertEqual(ligne["attendus"], ligne["presents"] + 5 + 4)
        self.assertEqual(ligne["taux"], round(400 / ligne["attendus"], 1))

    def test_what_cannot_be_entered(self):  # A5
        self.former()
        message = "L'agent est en formation du 03/03/2026 au 04/03/2026 : Excel."
        for type_ in (self.injustifiee, self.conge):
            self.assertEqual(self.erreurs(self.absenter, type_), {"date_debut": [message]})
        self.absenter(self.injustifiee, LUNDI, LUNDI)
        self.absenter(self.maladie, MARDI, MARDI)

    def test_an_absence_waiting(self):  # A5
        row = self.absenter(self.injustifiee, statut=S.SOUMISE)
        self.former()
        with self.assertRaisesMessage(Exception, "L'agent est en formation"):
            services.valider(row.operation, self.chef_bureau)
        self.assertEqual(self.jours(), 0)

    def test_an_agent_on_leave(self):  # A6
        jour = timezone.localdate() + timedelta(days=30)
        self.absenter(self.conge, jour, jour)
        session = self.session(jour, jour + timedelta(days=2))
        refus = self.erreurs(sessions.inscrire, session, [self.jean], self.saisie)
        self.assertIn("Jean est absent du", str(refus))
        [i] = self.inscrire(session, self.anne)
        self.absenter(self.maladie, jour, jour, agent=self.anne)
        refus = self.erreurs(sessions.valider, session, self.chef_bureau)
        self.assertIn("Anne est absent du", str(refus))
        self.absenter(self.conge)
        self.former()  # a past session

    def test_an_agent_gone_since(self):  # A7
        session, _ = self.former()
        document = TypeDocument.objects.create(code="TLET", nom="Lettre", date_ouverture=D2015)
        motif = MotifSortie.objects.create(
            code="TDEM", nom="Démission", type_document=document, date_ouverture=D2015
        )
        Sortie.objects.create(agent=self.jean, motif=motif, date_sortie=LUNDI)
        sessions.enregistrer(self.saisie, session, cout=1200)
        self.assertIn("n'est pas en service", str(self.erreurs(
            sessions.enregistrer, self.saisie, session, date_fin=date(2026, 3, 5)
        )))  # fmt: skip

    def test_the_list(self):  # A8
        jour = timezone.localdate()
        self.former(jour, jour)
        self.former(jour + timedelta(days=9), jour + timedelta(days=9), self.anne)
        self.former()
        self.inscrire(self.session(jour + timedelta(days=20), jour + timedelta(days=20)), self.jean)
        url = "/api/formation/en-cours/"
        lues = self.api(member("ap", "Administration du personnel")).get(url).json()
        self.assertEqual([(li["agent"], li["en_cours"]) for li in lues],
                         [(self.jean.pk, True), (self.anne.pk, False)])  # fmt: skip
        self.assertEqual(
            self.api(member("adm", "Administrateur technique")).get(url).status_code, 403
        )
