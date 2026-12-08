"""The day labourers' register. See specs/2026-12-08-day-labourers (validation A1 to A4). The
actions shared with the interns' register are also covered by apps.stagiaires.tests."""

from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO, StringIO

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.db import OperationalError, connection, connections, transaction
from django.test import TestCase, override_settings
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.test import APIClient

from apps.agents import releves
from apps.agents.jours_paie import fin_du_mois, mois_suivant
from apps.agents.models import Agent, Contrat
from apps.agents.test_access import member
from apps.audit.models import EntreeAudit
from apps.referentiels.models import Categorie, Cle, Echelon, Grade, Parametre
from apps.registres.models import FIN_AVANT_DEBUT, NEVER_DELETED
from apps.validations import services as circuit
from apps.validations.models import Operation, RegleApprobation
from apps.validations.models import StatutOperation as S
from apps.validations.testing import D2015, Hierarchie, unite

from . import jours
from .models import (
    ENGAGEMENT_FIGE,
    RELEVE_FIGE,
    TAUX_POSITIF,
    DocumentJournalier,
    Engagement,
    Journalier,
    JourPreste,
    ReleveJournaliers,
)
from .services import JOURS_PRESTES, registre

URL = "/api/journaliers/"
JOUR = timedelta(days=1)


def jour(n: int) -> date:
    return timezone.localdate() + n * JOUR


def mois(n: int) -> date:
    """The first day of the month n months ago."""
    premier = timezone.localdate().replace(day=1)
    for _ in range(n):
        premier = (premier - JOUR).replace(day=1)
    return premier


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

    def cocher(self, engagement, *dates, preste=True):
        """Tick or untick days; what was refused."""
        changements = {engagement.journalier_id: dict.fromkeys(dates, preste)}
        return jours.enregistrer(changements, self.personnel)

    def transmettre(self, debut, *, valider=True) -> ReleveJournaliers:
        releve = jours.soumettre(debut, self.personnel)
        if valider:
            circuit.valider(releve.operation, self.chef_perso)
        return releve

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


class JoursTests(Base):
    """A2: the days worked, and what they close in the register (D5, D6)."""

    def poster(self, engagement, *changements, debut=None):
        return self.api(self.personnel).post(f"{URL}jours/", {
            "mois": f"{debut or mois(1):%Y-%m}",
            "changements": [
                {"journalier": engagement.journalier_id, "jour": jour_, "preste": preste}
                for jour_, preste in changements
            ],
        }, format="json")  # fmt: skip

    def test_ticked_unticked_and_ticked_again(self):
        engagement = self.engagement(mois(2), jour(30))
        a, b = mois(1), mois(1) + 4 * JOUR
        data = self.poster(engagement, (a, True), (b, True)).json()
        rangee = data["journaliers"][0]["engagements"][0]
        self.assertEqual(rangee["jours"], [a.isoformat(), b.isoformat()])
        self.assertEqual((rangee["du"], rangee["au"]),
                         (a.isoformat(), fin_du_mois(a).isoformat()))  # fmt: skip
        self.assertEqual((data["total_jours"], data["total"]), (2, "15.00"))
        self.assertEqual(self.poster(engagement, (a, False)).json()["total"], "7.50")
        self.poster(engagement, (a, False), (b, True))  # already so: nothing more in the audit log
        self.assertEqual(self.poster(engagement, (a, True)).json()["total"], "15.00")
        entrees = EntreeAudit.objects.filter(table__model="jourpreste")
        self.assertEqual(sorted(e.action for e in entrees),
                         ["creation"] * 2 + ["modification"] * 2)  # fmt: skip
        with self.assertRaisesMessage(PermissionError, NEVER_DELETED):
            JourPreste.objects.first().delete()

    def test_a_refused_day_saves_nothing(self):
        bon = self.engagement(mois(1), jour(10))
        for autre, refuse in (
            (self.engagement(mois(1) + 3 * JOUR, jour(10), nom="Tard"), mois(1) + 2 * JOUR),
            (self.engagement(mois(1), nom="Brouillon", statut=S.BROUILLON), mois(1)),
            (self.engagement(mois(1), nom="Soumis", statut=S.SOUMISE), mois(1)),
        ):
            with self.subTest(autre.journalier.nom):
                api = self.api(self.personnel)
                corps = {"mois": f"{mois(1):%Y-%m}", "changements": [
                    {"journalier": bon.journalier_id, "jour": mois(1), "preste": True},
                    {"journalier": autre.journalier_id, "jour": refuse, "preste": True},
                ]}  # fmt: skip
                response = api.post(f"{URL}jours/", corps, format="json")
                self.assertEqual(response.status_code, 400)
                refus = response.json()["journaliers"]
                self.assertEqual([r["nom"] for r in refus], [autre.journalier.nom])
                self.assertFalse(JourPreste.objects.exists())

    def test_up_to_today(self):
        engagement = self.engagement(jour(-1), jour(10))
        self.assertEqual(self.cocher(engagement, jour(0)), {})
        refus = self.cocher(engagement, jour(-1), jour(1))
        self.assertIn("n'est pas encore passé", refus[engagement.journalier_id][0])
        self.assertEqual(JourPreste.objects.count(), 1)

    def test_the_days_are_those_of_the_month(self):
        engagement = self.engagement(mois(2), jour(10))
        response = self.poster(engagement, (mois(2), True))
        self.assertEqual(response.json(), {"changements": ["Les jours doivent être dans le mois."]})
        self.assertEqual(self.poster(engagement).status_code, 400)

    def test_sundays_and_holidays_are_open(self):
        engagement = self.engagement(mois(1), jour(10))
        tous = [mois(1) + n * JOUR for n in range(fin_du_mois(mois(1)).day)]
        self.assertEqual(self.cocher(engagement, *tous), {})
        self.assertEqual(jours.lignes_du_mois(mois(1))[0].jours, len(tous))

    def test_an_end_before_a_day_worked_is_refused_and_so_is_the_cancellation(self):
        engagement = self.engagement(jour(-10), jour(20))
        self.cocher(engagement, jour(-5))
        api = self.api(self.personnel)
        url = self.url(engagement, "changements/")
        response = api.post(url, {"date_fin": jour(-6), "motif": "x"})
        self.assertIn("déjà presté", response.json()["date_fin"][0])
        annulation = self.url(engagement, "annulation/")
        response = api.post(annulation, {"motif_annulation": "x"})
        self.assertEqual(response.json(), {"non_field_errors": [JOURS_PRESTES]})
        changement = self.changer(engagement, jour(-5), valider=False)
        # The early end already closes the days after it.
        self.assertIn(engagement.journalier_id, self.cocher(engagement, jour(-4)))
        circuit.rejeter(changement.operation, self.chef_perso, "Pas encore")
        self.assertEqual(self.cocher(engagement, jour(-4)), {})
        self.cocher(engagement, jour(-5), jour(-4), preste=False)
        response = api.post(annulation, {"motif_annulation": "x"})
        self.assertEqual(response.status_code, 200)

    def test_a_pending_extension_opens_no_day(self):
        engagement = self.engagement(jour(-10), jour(-3))
        changement = self.changer(engagement, jour(5), valider=False)
        self.assertTrue(self.cocher(engagement, jour(-1)))
        circuit.valider(changement.operation, self.chef_perso)
        self.assertEqual(self.cocher(engagement, jour(-1)), {})


class ReleveTests(Base):
    """A2: the statement (D11 to D14)."""

    def contenu(self, releve):
        return [
            (li.mois, li.nom, li.tache, li.jours, str(li.montant)) for li in releve.lignes.all()
        ]

    def test_two_rates_in_a_month_to_the_cent_then_frozen(self):
        debut = mois(1)
        premier = self.engagement(debut, debut + 9 * JOUR, taux="7.35")
        second = self.engagement(debut + 10 * JOUR, jour(10), taux="8.15", tache="Peinture",
                                 journalier=premier.journalier)  # fmt: skip
        self.cocher(premier, *(debut + n * JOUR for n in (1, 2, 9, 10, 11)))
        releve = self.transmettre(debut)
        attendu = [(debut, "Mabiala", "Jardins", 3, "22.05"),
                   (debut, "Mabiala", "Peinture", 2, "16.30")]  # fmt: skip
        self.assertEqual(self.contenu(releve), attendu)
        registre.corriger_identite(premier.journalier, {"nom": "Autre"}, self.chef_perso)
        self.cocher(second, debut + 12 * JOUR)
        self.assertEqual(self.contenu(releve), attendu)
        data = self.api(self.personnel).get(f"{URL}jours/?mois={debut:%Y-%m}").json()
        self.assertEqual((data["fige"], data["total"], data["releve"]["statut"]),
                         (True, "38.35", "validee"))  # fmt: skip
        self.assertEqual(len(data["journaliers"][0]["engagements"][1]["jours"]), 3)
        for row in (releve, releve.lignes.first()):
            with self.assertRaisesMessage(PermissionError, RELEVE_FIGE):
                row.save()
            with self.assertRaisesMessage(PermissionError, RELEVE_FIGE):
                row.delete()

    def test_validated_by_the_superior_in_the_order_of_the_months(self):
        api = self.api(self.personnel)

        def soumettre(debut):
            return api.post(f"{URL}jours/soumettre/", {"mois": f"{debut:%Y-%m}"}, format="json")

        self.assertEqual(soumettre(mois_suivant(mois(0))).json(),
                         {"non_field_errors": [releves.MOIS_FUTUR]})  # fmt: skip
        # A month without days is submitted too.
        data = soumettre(mois(2)).json()
        self.assertEqual((data["lignes"], data["total"], data["releve"]["statut"]),
                         ([], "0.00", "soumise"))  # fmt: skip
        self.assertEqual(soumettre(mois(1)).status_code, 400)
        row = self.api(self.chef_perso).get("/api/validations/").json()[0]
        self.assertEqual((row["type_libelle"], row["agent"], row["mois"]),
                         ("Relevé des journaliers", None, f"{mois(2):%Y-%m}"))  # fmt: skip
        url = f"/api/validations/{row['id']}/valider/"
        self.assertEqual(api.post(url).status_code, 403)
        self.assertEqual(self.api(self.chef_perso).post(url).status_code, 200)
        for debut in (mois(3), mois(2), mois(0)):
            self.assertEqual(soumettre(debut).status_code, 400)
        self.assertEqual(soumettre(mois(1)).status_code, 201)

    def test_a_rejected_one_is_kept_and_its_month_sent_again(self):
        engagement = self.engagement(mois(1), jour(10))
        self.cocher(engagement, mois(1))
        rejete = self.transmettre(mois(1), valider=False)
        circuit.rejeter(rejete.operation, self.chef_perso, "Un jour manque")
        url = f"/api/validations/{rejete.operation_id}/soumettre/"
        self.assertEqual(self.api(self.personnel).post(url).status_code, 400)
        self.cocher(engagement, mois(1) + JOUR)
        releve = self.transmettre(mois(1))
        rejete.refresh_from_db()
        self.assertTrue(rejete.remplace)
        self.assertEqual([self.contenu(r)[0][3] for r in (rejete, releve)], [1, 2])

    def test_a_late_change_comes_once_in_the_next_statement_at_its_own_rate(self):
        debut = mois(3)
        ancien = self.engagement(debut, debut + 9 * JOUR, taux="7.50")
        nouveau = self.engagement(debut + 10 * JOUR, jour(10), taux="9", tache="Peinture",
                                  journalier=ancien.journalier)  # fmt: skip
        self.cocher(ancien, debut, debut + JOUR)
        self.transmettre(debut)
        self.cocher(ancien, debut, debut + JOUR, preste=False)
        self.cocher(nouveau, debut + 12 * JOUR, mois(2))
        releve = self.transmettre(mois(2))
        self.assertEqual(self.contenu(releve), [
            (debut, "Mabiala", "Jardins", -2, "-15.00"),
            (debut, "Mabiala", "Peinture", 1, "9.00"),
            (mois(2), "Mabiala", "Peinture", 1, "9.00"),
        ])  # fmt: skip
        self.assertEqual(self.contenu(self.transmettre(mois(1))), [])
        # All its days withdrawn, a sent engagement may be cancelled: the correction stayed.
        registre.annuler(ancien, "Erreur", self.personnel)
        self.assertEqual(jours.corrections(mois(0)), [])

    def test_a_month_before_the_first_statement_is_never_sent(self):
        self.cocher(self.engagement(mois(3), jour(10)), mois(3))
        self.transmettre(mois(2))
        self.assertEqual(self.contenu(self.transmettre(mois(1))), [])

    def test_the_excel_file_has_the_same_figures(self):
        engagement = self.engagement(mois(2), jour(10), taux="7.35")
        self.cocher(engagement, mois(2))
        self.transmettre(mois(2))
        self.cocher(engagement, mois(2), preste=False)
        self.cocher(engagement, mois(1), mois(1) + JOUR)
        self.transmettre(mois(1), valider=False)
        response = self.api(self.personnel).get(f"{URL}jours/export/?mois={mois(1):%Y-%m}")
        rows = list(load_workbook(BytesIO(response.content)).active.values)
        self.assertEqual([(r[0], r[3] and r[3].date(), r[4], r[6]) for r in rows[2:-1]],
                         [("Mabiala", mois(2), -1, -7.35),
                          ("Mabiala", mois(1), 2, 14.7)])  # fmt: skip
        self.assertEqual((rows[-1][4], rows[-1][6]), (1, 7.35))

    def test_one_statement_under_concurrent_submissions(self):
        """A second submission waits for the lock the first one holds until its commit."""
        autre = connections.create_connection("default")
        try:
            with autre.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_lock(%s)", [jours.VERROU])
            with self.assertRaises(OperationalError), transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute("SET LOCAL lock_timeout = '200ms'")
                self.transmettre(mois(1), valider=False)
        finally:
            autre.close()
        self.assertFalse(ReleveJournaliers.objects.exists())
        self.transmettre(mois(1), valider=False)
        with self.assertRaises(ValidationError), transaction.atomic():
            self.transmettre(mois(1), valider=False)
        self.assertEqual(ReleveJournaliers.objects.count(), 1)

    def test_the_agents_statement_is_apart(self):
        self.cocher(self.engagement(mois(1), jour(10)), mois(1))
        self.transmettre(mois(1))
        self.assertEqual(releves.blocage(mois(3)), "")
        self.assertEqual(releves.lignes_du_mois(mois(1)), [])


class EngagementAgentTests(Base):
    """A3: hiring a day labourer."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        categorie = Categorie.objects.create(code="ZA", nom="Z", rang=90, date_ouverture=D2015)
        grade = Grade.objects.create(code="ZA1", nom="Z 1", categorie=categorie, rang=90,
                                     date_ouverture=D2015)  # fmt: skip
        cls.echelon = Echelon.objects.create(grade=grade, numero=1, date_ouverture=D2015)

    def engager(self, engagement, debut, **changes):
        return self.api(self.attache).post("/api/agents/", {
            "matricule": "AR/9001/26", "nom": "Mabiala", "sexe": "M",
            "date_naissance": "1990-03-02", "lieu_naissance": "Boma",
            "contrat": {"type_contrat": self.cdi.pk, "date_debut": debut},
            "affectation": {"unite": self.bcar.pk, "fonction": self.f_atb.pk},
            "classement": {"echelon": self.echelon.pk}, "journalier": engagement.journalier_id,
            **changes,
        }, format="json")  # fmt: skip

    def test_identity_filled_in_then_both_files_linked_once(self):
        engagement = self.engagement()
        self.cocher(engagement, jour(-8))
        url = f"{URL}{engagement.journalier_id}/engagement/"
        data = self.api(self.attache).get(url).json()
        self.assertEqual((data["nom"], data["dernier_jour"]), ("Mabiala", jour(-8).isoformat()))
        self.assertEqual(self.api(self.personnel).get(url).status_code, 403)
        # After the last day worked, even within the engagement.
        response = self.engager(engagement, jour(-8))
        self.assertIn("dernier jour presté", response.json()["contrat"]["date_debut"][0])
        self.assertFalse(Agent.objects.filter(matricule="AR/9001/26").exists())
        agent = self.engager(engagement, jour(-5)).json()
        self.assertEqual(agent["journalier"], engagement.journalier_id)
        fiche = self.api(self.personnel).get(f"{URL}{engagement.journalier_id}/").json()
        self.assertEqual(fiche["agent"], {"id": agent["id"], "matricule": "AR/9001/26"})
        self.assertEqual(fiche["engagements"][0]["statut"], "termine")
        encore = self.engager(engagement, jour(-5), matricule="AR/9002/26")
        self.assertEqual(encore.json(), {"journalier": [registre.ENGAGE_DEJA]})

    def test_then_no_engagement_and_no_day_from_the_contract(self):
        engagement = self.engagement()
        self.cocher(engagement, jour(-8))
        self.assertEqual(self.engager(engagement, jour(-5)).status_code, 201)
        self.assertIn(
            "contrat d'agent", self.cocher(engagement, jour(-5))[engagement.journalier_id][0]
        )
        self.assertEqual(self.cocher(engagement, jour(-6)), {})
        self.assertEqual(self.cocher(engagement, jour(-8), preste=False), {})
        response = self.api(self.personnel).post(
            f"{URL}{engagement.journalier_id}/engagements/",
            self.donnees_engagement(jour(30), jour(40)), format="json",
        )  # fmt: skip
        self.assertEqual(response.status_code, 400)
        with self.assertRaises(ValidationError):
            registre.changer_fin(engagement, jour(40), "x", self.personnel)

    def test_refused_while_pending_and_nothing_linked_on_an_error(self):
        soumis = self.engagement(statut=S.SOUMISE)
        self.assertEqual(self.engager(soumis, jour(0)).json(),
                         {"journalier": [registre.ENGAGEMENT_EN_ATTENTE]})  # fmt: skip
        prolonge = self.engagement(nom="Prolongé")
        changement = self.changer(prolonge, jour(40), valider=False)
        self.assertEqual(self.engager(prolonge, jour(0)).status_code, 400)
        circuit.rejeter(changement.operation, self.chef_perso, "Pas maintenant")
        self.assertEqual(self.engager(prolonge, jour(0), nom="").status_code, 400)
        prolonge.journalier.refresh_from_db()
        self.assertIsNone(prolonge.journalier.agent)

    def test_a_contract_moved_back_stops_the_circuit(self):
        engagement = self.engagement()
        self.cocher(engagement, jour(-3))
        agent = Agent.objects.get(pk=self.engager(engagement, jour(-2)).json()["id"])
        contrat = agent.contrats.get()
        self.assertEqual(registre.verifier(contrat.operation), [])
        Contrat.objects.filter(pk=contrat.pk).update_audited(None, date_debut=jour(-3))
        self.assertIn("dernier jour presté", registre.verifier(contrat.operation)[0])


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
                self.assertEqual("jours_prestes" in fiche["engagements"][0], taux)
                for url in (f"{URL}jours/", f"{URL}jours/export/"):
                    self.assertEqual(api.get(url).status_code, 200 if taux else 403)
                saisie = groupe.endswith("Administration du personnel")
                for url in (f"{URL}jours/", f"{URL}jours/soumettre/"):
                    self.assertEqual(api.post(url, {}).status_code, 400 if saisie else 403)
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
        self.cocher(self.engagement(mois(1), jour(5), nom="Ilunga"), mois(1))
        self.transmettre(mois(1))
        for user, visible in ((member("aud", "Auditeur"), False), (self.directeur, True)):
            champs = set()
            for table in ("engagement", "journalier", "jourpreste", "lignejournalier"):
                entree = EntreeAudit.objects.filter(table__app_label="journaliers",
                                                    table__model=table).earliest("pk")  # fmt: skip
                detail = self.api(user).get(f"/api/audit/entrees/{entree.pk}/").json()
                champs |= {c["champ"] for c in detail["changements"]}
            with self.subTest(user.username):
                self.assertLessEqual({"nom", "tache"}, champs)
                for champ in (
                    "taux",
                    "telephone",
                    "courriel",
                    "jour",
                    "preste",
                    "jours",
                    "montant",
                ):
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


class DemoTests(TestCase):
    @override_settings(DEBUG=True)
    def test_day_labourers_once(self):
        call_command("create_demo_users", password="demo-pass-2026", stdout=StringIO())
        call_command("create_demo_sorties", stdout=StringIO())
        for _ in range(2):
            call_command("create_demo_journaliers", stdout=StringIO())
            engagements = Engagement.objects.complets()
            self.assertEqual(
                sorted(e.statut for e in engagements), ["en_cours", "en_cours", "soumis", "termine"]
            )
        self.assertEqual(ReleveJournaliers.objects.get().mois, mois(1))
        self.assertEqual([li.jours for li in jours.corrections(mois(0))], [1])

    def test_refused_without_debug(self):
        with self.assertRaises(CommandError):
            call_command("create_demo_journaliers", stdout=StringIO())
