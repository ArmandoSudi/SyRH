"""Overtime. See specs/2026-12-07-overtime (validation A1, A2, A4)."""

from datetime import date, datetime, time, timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.audit.models import EntreeAudit
from apps.referentiels.models import Cle, JourFerie, Parametre, TypeDocument
from apps.validations import services
from apps.validations.models import Operation, TypeOperation
from apps.validations.models import StatutOperation as S
from apps.validations.testing import D2015

from . import heures_sup
from .heures_sup import DATE_REQUISE, NOM_REQUIS, PIECE_REQUISE, Calendrier
from .models import (
    HEURES_AUTORISATION_TARDIVE,
    HEURES_FUTURES,
    HEURES_HORS_CONTRAT,
    HEURES_NEVER_DELETED,
    HEURES_PAR_QUART,
    HEURES_SUSPENDU,
    HEURES_TROP_LONGUES,
    HEURES_VALIDEES,
    Document,
    HeuresSup,
)
from .test_access import member
from .test_jours_paie import Base as JoursBase

URL = "/api/agents/heures-sup/"
MARS, AVRIL = date(2025, 3, 1), date(2025, 4, 1)
MARDI = date(2025, 3, 11)


def pdf(contenu=b"autorisation"):
    return SimpleUploadedFile("autorisation.pdf", b"%PDF-1.4 " + contenu)


class Base(JoursBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        if not Parametre.objects.filter(cle=Cle.TAILLE_MAX_PIECE).exists():
            Parametre.objects.create(cle=Cle.TAILLE_MAX_PIECE, valeur=5, date_ouverture=D2015)

    def saisie(self, jour=MARDI, debut="17:00", fin="20:00", agents=None, **changes):
        data = {
            "agents": [a.pk for a in (agents or [self.lui])],
            "date": jour.isoformat(), "heure_debut": debut, "heure_fin": fin,
            "travail": "Inventaire", "date_autorisation": MARDI.replace(day=1).isoformat(),
            "autorise_par": "Chef de service", "fichier": pdf(), **changes,
        }  # fmt: skip
        return {name: value for name, value in data.items() if value is not None}

    def saisir(self, *args, user=None, **kwargs):
        return self.api(user or self.personnel).post(URL, self.saisie(*args, **kwargs),
                                                     format="multipart")  # fmt: skip

    def heures(self, jour=MARDI, debut="17:00", fin="20:00", *, agent=None, statut=S.VALIDEE):
        """An entry in a given state, with its authorisation."""
        agent = agent or self.lui
        kwargs = {"date": jour, "heure_debut": time.fromisoformat(debut),
                  "heure_fin": time.fromisoformat(fin), "travail": "Inventaire",
                  "date_autorisation": jour, "autorise_par": "Chef"}  # fmt: skip
        operation = self.operation(self.personnel, TypeOperation.HEURES_SUP, agent)
        row = HeuresSup(agent=agent, operation=operation, **kwargs)
        row.full_clean()
        row.save()
        row.document, _ = heures_sup.deposer(agent, pdf(), jour, self.personnel)
        row.save(update_fields=["document"])
        operation.statut = statut
        operation.save()
        return row

    def plafonner(self, heures):
        Parametre.objects.create(cle=Cle.PLAFOND_HEURES_SUP, valeur=heures, date_ouverture=D2015)


class RepartitionTests(Base):
    """A1."""

    def repartir(self, debut, fin):
        debut, fin = datetime.fromisoformat(debut), datetime.fromisoformat(fin)
        resultat = Calendrier(debut.date(), fin.date()).repartir(debut, fin)
        self.assertEqual(sum(resultat.values()) * 60, (fin - debut).total_seconds())
        return {(mois.month, tranche): minutes for (mois, tranche), minutes in resultat.items()}

    def test_a_weekday_evening_and_early_morning(self):
        self.assertEqual(self.repartir("2025-03-11T17:30", "2025-03-11T21:15"),
                         {(3, "jour"): 90, (3, "nuit"): 135})  # fmt: skip
        self.assertEqual(self.repartir("2025-03-11T04:00", "2025-03-11T06:00"),
                         {(3, "nuit"): 60, (3, "jour"): 60})  # fmt: skip
        self.assertEqual(self.repartir("2025-03-11T16:00", "2025-03-11T19:00"), {(3, "jour"): 180})

    def test_saturday_is_a_working_day_and_its_night_enters_sunday(self):
        self.assertEqual(self.repartir("2025-03-15T09:00", "2025-03-15T12:00"), {(3, "jour"): 180})
        self.assertEqual(self.repartir("2025-03-15T18:00", "2025-03-16T02:00"),
                         {(3, "jour"): 60, (3, "nuit"): 300, (3, "repos"): 120})  # fmt: skip

    def test_sunday_takes_its_night_and_gives_way_to_monday_night(self):
        self.assertEqual(self.repartir("2025-03-16T22:00", "2025-03-17T06:00"),
                         {(3, "repos"): 120, (3, "nuit"): 300, (3, "jour"): 60})  # fmt: skip

    def test_a_holiday_wins_over_a_sunday(self):
        JourFerie.objects.create(nom="Deuil", jour=16, mois=3, annee=2025, date_ouverture=D2015)
        self.assertEqual(self.repartir("2025-03-15T23:00", "2025-03-16T03:00"),
                         {(3, "nuit"): 60, (3, "ferie"): 180})  # fmt: skip

    def test_over_two_months(self):
        self.assertEqual(self.repartir("2025-03-31T22:00", "2025-04-01T06:00"),
                         {(3, "nuit"): 120, (4, "nuit"): 300, (4, "jour"): 60})  # fmt: skip

    def test_a_night_period_changed_from_a_date(self):
        for cle, valeur in ((Cle.NUIT_DEBUT, 21), (Cle.NUIT_FIN, 4)):
            ancien = Parametre.objects.get(cle=cle)
            ancien.date_fermeture = date(2025, 3, 12)
            ancien.save()
            Parametre.objects.create(cle=cle, valeur=valeur, date_ouverture=date(2025, 3, 12))
        self.assertEqual(self.repartir("2025-03-11T18:00", "2025-03-12T05:00"),
                         {(3, "jour"): 120, (3, "nuit"): 540})  # fmt: skip
        self.assertEqual(self.repartir("2025-03-12T19:00", "2025-03-12T22:00"),
                         {(3, "jour"): 120, (3, "nuit"): 60})  # fmt: skip

    def test_a_missing_night_period_is_a_clear_400(self):
        self.heures()
        row = Parametre.objects.get(cle=Cle.NUIT_DEBUT)
        row.date_fermeture = MARS
        row.save()
        response = self.api(self.personnel).get(URL)
        self.assertEqual(response.status_code, 400)
        self.assertIn("11/03/2025", response.json()["non_field_errors"][0])


class SaisieTests(Base):
    """A2: entry."""

    def test_several_agents_saved_submitted_with_a_copy_each(self):
        response = self.saisir(fin="05:00", agents=[self.lui, self.elle])
        self.assertEqual((response.status_code, response.json()), (201, {"heures": 2}))
        for agent in (self.lui, self.elle):
            row = HeuresSup.objects.get(agent=agent)
            self.assertEqual((row.statut, row.minutes, row.document.agent), ("soumise", 720, agent))
            self.assertEqual(row.document.type_document.code, "AHS")
            self.assertFalse(row.operation.approbation_requise)
            self.assertTrue(
                EntreeAudit.objects.filter(
                    table__model="heuressup", objet_id=row.pk, auteur=self.personnel
                ).exists()
            )

    def test_one_document_for_two_days_is_stored_once(self):
        self.assertEqual(self.saisir().status_code, 201)
        self.assertEqual(self.saisir(date(2025, 3, 12)).status_code, 201)
        self.assertEqual(Document.objects.filter(agent=self.lui).count(), 1)

    def test_one_refused_agent_saves_nothing_and_is_named(self):
        sans_contrat = self.agent("Sans contrat")
        avant = (Operation.objects.count(), Document.objects.count())
        response = self.saisir(agents=[self.lui, sans_contrat])
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["agents"], [
            {"agent": sans_contrat.pk, "nom": "Sans contrat", "erreurs": [HEURES_HORS_CONTRAT]}
        ])  # fmt: skip
        self.assertFalse(HeuresSup.objects.exists())
        self.assertEqual((Operation.objects.count(), Document.objects.count()), avant)

    def test_the_authorisation_is_complete_and_given_before(self):
        response = self.saisir(date_autorisation=None, autorise_par="", fichier=None)
        self.assertEqual(response.json(), {
            "date_autorisation": [DATE_REQUISE], "autorise_par": [NOM_REQUIS],
            "fichier": [PIECE_REQUISE],
        })  # fmt: skip
        response = self.saisir(date_autorisation="2025-03-12")
        self.assertEqual(response.json(), {"date_autorisation": [HEURES_AUTORISATION_TARDIVE]})

    def test_the_basic_checks(self):
        demain = timezone.localdate() + timedelta(days=1)
        for kwargs, champ, message in (
            ({"debut": "17:10"}, "heure_debut", HEURES_PAR_QUART),
            ({"fin": "05:15"}, "heure_fin", HEURES_TROP_LONGUES),
            ({"fin": "17:00"}, "heure_fin", HEURES_TROP_LONGUES),  # the next day: 24 hours
            ({"jour": demain}, "date", HEURES_FUTURES),
        ):
            with self.subTest(**kwargs):
                response = self.saisir(**kwargs)
                self.assertEqual((response.status_code, response.json()[champ]), (400, [message]))
        self.assertEqual(self.saisir(agents=[self.lui, self.lui]).status_code, 400)

    def test_overlap_across_midnight_but_not_end_to_end(self):
        self.heures(MARDI, "22:00", "02:00", statut=S.SOUMISE)
        response = self.saisir(date(2025, 3, 12), "01:45", "03:00")
        self.assertIn("le 11/03/2025 de 22:00 à 02:00", response.json()["agents"][0]["erreurs"][0])
        self.assertEqual(self.saisir(date(2025, 3, 12), "02:00", "03:00").status_code, 201)

    def test_rejected_or_cancelled_entries_free_their_time(self):
        self.heures(statut=S.REJETEE)
        row = self.heures()
        heures_sup.annuler(row, "Erreur", self.personnel)
        self.assertEqual(self.saisir().status_code, 201)

    def test_not_during_an_absence_nor_the_other_way_round(self):
        absence = self.injustifier(MARDI)
        response = self.saisir()
        self.assertIn("Absence injustifiée", response.json()["agents"][0]["erreurs"][0])
        from . import absences

        absences.annuler(absence, "Erreur", self.personnel)
        row = self.heures(fin="02:00")
        nouvelle = self.absence(self.injustifiee, MARDI, MARDI, agent=self.lui)
        errors: dict = {}
        nouvelle.check_heures_sup(errors)
        self.assertIn("11/03/2025", errors["date_debut"][0])
        # The day the work ends on is free.
        self.injustifier(date(2025, 3, 12))
        heures_sup.annuler(row, "Erreur", self.personnel)
        self.injustifier(MARDI)

    def test_a_rejected_absence_or_entry_meets_what_came_since(self):
        absence = self.injustifier(MARDI, statut=S.REJETEE)
        self.heures()
        self.assertIn("11/03/2025", heures_sup.verifier_heures(absence.operation)[0])
        row = self.heures(date(2025, 3, 13), statut=S.REJETEE)
        self.assertEqual(heures_sup.verifier_heures(row.operation), [])
        self.injustifier(date(2025, 3, 13))
        self.assertIn("absent", heures_sup.verifier_heures(row.operation)[0])

    def test_not_while_suspended(self):
        from unittest import mock

        from .models import Agent

        with mock.patch.object(Agent, "suspension_au", return_value=object()):
            response = self.saisir()
        self.assertEqual(response.json()["agents"][0]["erreurs"], [HEURES_SUSPENDU])

    def test_a_retired_document_stops_the_validation(self):
        row = self.heures(statut=S.SOUMISE)
        row.document.retirer("Mauvais fichier", auteur=self.personnel)
        row = HeuresSup.objects.get(pk=row.pk)
        self.assertEqual(heures_sup.verifier_heures(row.operation), [PIECE_REQUISE])

    def test_without_the_document_type(self):
        TypeDocument.objects.get(code="AHS")  # seeded
        type_ = TypeDocument.objects.get(code="AHS")
        type_.date_fermeture = date(2020, 1, 1)
        type_.save()
        self.assertEqual(self.saisir().json(), {"fichier": [heures_sup.TYPE_ABSENT]})
        self.assertFalse(HeuresSup.objects.exists())


class PlafondTests(Base):
    """A2: the ceiling."""

    def motif(self, jour):
        return HeuresSup.objects.get(agent=self.lui, date=jour).operation.motif_approbation

    def test_the_hour_that_passes_needs_the_direction_rh(self):
        self.plafonner(6)
        self.heures(date(2025, 3, 3), statut=S.SOUMISE)  # 3 h pending
        heures_sup.annuler(self.heures(date(2025, 3, 4)), "Erreur", self.personnel)
        self.heures(date(2025, 3, 5), statut=S.REJETEE)
        self.saisir(date(2025, 3, 6))  # 6 h: the ceiling itself
        self.assertEqual(self.motif(date(2025, 3, 6)), "")
        self.saisir(date(2025, 3, 7), "18:00", "18:30")
        row = HeuresSup.objects.get(date=date(2025, 3, 7))
        self.assertEqual(
            (row.operation.motif_approbation, row.operation.approbation_requise),
            ("Au-delà du plafond mensuel : 6 h 30 sur 6 h.", True),
        )
        services.valider(row.operation, self.chef_bureau)
        row.operation.refresh_from_db()
        self.assertEqual(row.operation.statut, S.A_APPROUVER)
        services.valider(row.operation, self.directeur)
        row.operation.refresh_from_db()
        self.assertEqual((row.operation.statut, row.operation.approbation_requise),
                         (S.VALIDEE, True))  # fmt: skip

    def test_work_over_two_months_is_checked_against_both(self):
        self.plafonner(3)
        self.heures(date(2025, 4, 2))  # 3 h in April
        self.saisir(date(2025, 3, 31), "23:00", "01:00")
        self.assertEqual(self.motif(date(2025, 3, 31)),
                         "Au-delà du plafond mensuel : 4 h sur 3 h.")  # fmt: skip
        self.assertEqual(heures_sup.total_du_mois(self.lui.pk, MARS, [S.SOUMISE, S.VALIDEE]), 60)

    def test_the_preview_splits_and_warns_without_saving(self):
        self.plafonner(5)
        self.heures(date(2025, 3, 3))
        response = self.api(self.personnel).post(f"{URL}apercu/", {
            "date": "2025-03-15", "heure_debut": "18:00", "heure_fin": "02:00",
            "agents": [self.lui.pk, self.elle.pk],
        }, format="json")  # fmt: skip
        corps = response.json()
        self.assertEqual(
            (corps["minutes"], corps["lendemain"], corps["tranches"]),
            (480, True, {"jour": 60, "nuit": 300, "repos": 120, "ferie": 0}),
        )
        self.assertEqual([a["motif"] for a in corps["au_dela"]], [
            "Au-delà du plafond mensuel : 11 h sur 5 h.",
            "Au-delà du plafond mensuel : 8 h sur 5 h.",
        ])  # fmt: skip
        self.assertEqual(HeuresSup.objects.count(), 1)


class SuiteTests(Base):
    """D10, D12, D14: correction, cancellation and the lists."""

    def url(self, row, suite=""):
        return f"/api/agents/{row.agent_id}/heures-sup/{row.pk}/{suite}"

    def test_a_rejected_entry_is_corrected_with_a_new_document_and_sent_again(self):
        row = self.heures(statut=S.REJETEE)
        ancien = row.document_id
        response = self.api(self.personnel).patch(
            self.url(row), {"heure_fin": "21:00", "fichier": pdf(b"autre")}, format="multipart"
        )
        self.assertEqual(response.status_code, 200, response.json())
        self.assertEqual(response.json()["minutes"], 240)
        self.assertNotEqual(response.json()["document"]["id"], ancien)
        services.soumettre(Operation.objects.get(pk=row.operation_id), self.personnel)

    def test_a_submitted_or_validated_entry_is_not_corrected(self):
        for statut in (S.SOUMISE, S.VALIDEE):
            row = self.heures(date(2025, 3, 12 if statut == S.SOUMISE else 13), statut=statut)
            response = self.api(self.personnel).patch(self.url(row), {"travail": "X"})
            self.assertEqual(response.status_code, 400)
        row = HeuresSup.objects.get(pk=row.pk)
        with self.assertRaisesMessage(Exception, HEURES_VALIDEES):
            row.save()
        with self.assertRaisesMessage(PermissionError, HEURES_NEVER_DELETED):
            row.delete()

    def test_cancelled_with_a_reason(self):
        row = self.heures()
        api = self.api(self.personnel)
        self.assertEqual(api.post(self.url(row, "annulation/"), {}).status_code, 400)
        response = api.post(self.url(row, "annulation/"), {"motif_annulation": "Non fait"})
        self.assertEqual((response.json()["statut"], response.json()["motif_annulation"]),
                         ("annulee", "Non fait"))  # fmt: skip
        self.assertEqual(
            api.post(self.url(row, "annulation/"), {"motif_annulation": "X"}).status_code, 400
        )

    def test_the_page_filters(self):
        self.heures(date(2025, 3, 31), "22:00", "02:00")
        self.heures(date(2025, 4, 2), agent=self.elle, statut=S.SOUMISE)
        api = self.api(self.personnel)

        def agents(params):
            return [r["agent"] for r in api.get(f"{URL}?{params}").json()["results"]]

        self.assertEqual(agents(""), [self.elle.pk, self.lui.pk])
        self.assertEqual(agents("mois=2025-03"), [self.lui.pk])
        self.assertEqual(agents("statut=soumise"), [self.elle.pk])
        self.assertEqual(agents(f"q={self.lui.matricule}"), [self.lui.pk])
        self.assertEqual(agents(f"unite={self.scar.pk}"), [self.elle.pk, self.lui.pk])
        self.assertEqual(agents(f"unite={self.baut.pk}"), [])

    def test_the_fiche_totals_the_current_month(self):
        self.heures()
        corps = self.api(self.personnel).get(f"/api/agents/{self.lui.pk}/heures-sup/").json()
        self.assertEqual((corps["validees"], corps["en_attente"], corps["plafond"]), (0, 0, None))
        self.assertEqual(corps["heures"][0]["tranches"]["nuit"], 60)


class AccesTests(Base):
    """A4."""

    def test_who_reads_and_who_writes(self):
        row = self.heures()
        fiche = f"/api/agents/{self.lui.pk}/heures-sup/"
        chef = member("chef_perso", "Chef de service — Administration du personnel")
        self.assertEqual(
            self.api(chef)
            .post(f"{fiche}{row.pk}/annulation/", {"motif_annulation": "Non fait"})
            .status_code,
            200,
        )
        for groupe in ("Gestion de carrière", "Rémunération", "Direction RH"):
            with self.subTest(groupe=groupe):
                api = self.api(member(f"lecteur {groupe}", groupe))
                self.assertEqual(api.get(URL).status_code, 200)
                self.assertEqual(api.get(fiche).status_code, 200)
                self.assertEqual(api.post(URL, {}).status_code, 403)
                self.assertEqual(api.post(f"{URL}apercu/", {}).status_code, 403)
                self.assertEqual(api.patch(f"{fiche}{row.pk}/", {}).status_code, 403)
                self.assertEqual(api.post(f"{fiche}{row.pk}/annulation/", {}).status_code, 403)

    def test_the_document_follows_its_type(self):
        from django.contrib.auth.models import Group

        self.heures()
        type_ = TypeDocument.objects.get(code="AHS")
        type_.confidentiel = True
        type_.save()
        type_.set_groupes([Group.objects.get(name="Administration du personnel")])
        lecteur = self.api(member("lecteur", "Rémunération"))
        self.assertIsNone(lecteur.get(URL).json()["results"][0]["document"])
