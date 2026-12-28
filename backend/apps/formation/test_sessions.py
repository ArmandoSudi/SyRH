"""Sessions and participants. The criteria A are those of
specs/2026-12-28-training-sessions/validation.md."""

from datetime import date, timedelta
from decimal import Decimal
from io import StringIO

from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.agents.models import Contrat
from apps.referentiels.test_access import member
from apps.validations import services
from apps.validations.testing import D2015, Hierarchie

from . import plans, sessions
from .models import SESSION_ANNULEE, TAUX_REQUIS, Formation, Inscription, Organisme, Session

URL = "/api/formation/sessions/"
LUNDI, VENDREDI = date(2026, 3, 2), date(2026, 3, 6)


class Base(Hierarchie):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.saisie = cls.personne("saisie", cls.bcar, cls.f_atb, "Formation")
        cls.excel = Formation.objects.create(
            intitule="Excel", domaine="Informatique", competences="Tableaux croisés"
        )
        cls.institut = Organisme.objects.create(nom="Institut", type="public", ville="Kinshasa")
        for annee in {2025, 2026, timezone.localdate().year, timezone.localdate().year + 1}:
            cls.planifier(annee, cls.excel)
        cls.jean, cls.anne = cls.engager("Jean"), cls.engager("Anne")

    @classmethod
    def planifier(cls, annee, *formations, cout=1000):
        """An approved plan (training plan)."""
        plan = plans.creer(annee, cls.saisie)
        plans.enregistrer(
            plan, [{"formation": f, "agents": 5, "cout": cout} for f in formations], cls.saisie
        )
        plans.soumettre(plan, cls.saisie)
        for qui in (cls.chef_bureau, cls.directeur):
            services.valider(plan.operation, qui)
        return plan

    @classmethod
    def engager(cls, nom, debut=D2015):
        agent = cls.agent(nom)
        Contrat.objects.create(agent=agent, type_contrat=cls.cdi, date_debut=debut)
        return agent

    def session(self, debut=LUNDI, fin=VENDREDI, **champs) -> Session:
        return sessions.enregistrer(self.saisie, None, **{
            "formation": self.excel, "organisme": self.institut, "ville": "Kinshasa",
            "date_debut": debut, "date_fin": fin, "heures": 21, "cout": Decimal(900),
        } | champs)  # fmt: skip

    def inscrire(self, session, *agents, valider=False):
        faites = sessions.inscrire(session, agents, self.saisie)
        if valider:
            sessions.valider(session, self.chef_bureau)
        return [Inscription.objects.get(pk=i.pk) for i in faites]

    def erreurs(self, faire, *args, **kwargs) -> dict:
        with self.assertRaises(ValidationError) as ctx:
            faire(*args, **kwargs)
        e = ctx.exception
        return e.message_dict if hasattr(e, "error_dict") else {"": e.messages}

    def api(self, user=None):
        client = APIClient()
        client.force_authenticate(user or self.saisie)
        return client


class SessionTests(Base):
    def test_required_and_the_rate(self):  # A1
        lue = self.api().post(URL, {}, format="json")
        self.assertEqual(set(lue.json()), {"formation", "organisme", "ville", "date_debut",
                                           "date_fin", "heures"})  # fmt: skip
        francs = {"cout": Decimal(2800000), "devise": "CDF"}
        self.assertEqual(self.erreurs(self.session, **francs), {"taux": [TAUX_REQUIS]})
        self.assertEqual(self.session(**francs, taux=Decimal(2800)).cout_usd, 1000)
        self.assertIsNone(self.session(taux=Decimal(2800)).taux)
        self.assertIn("date_fin", self.erreurs(self.session, fin=date(2026, 3, 1)))
        with self.assertRaises(IntegrityError), transaction.atomic():
            Session.objects.create(formation=self.excel, organisme=self.institut, ville="K",
                                   date_debut=LUNDI, date_fin=LUNDI, heures=1,
                                   devise="CDF")  # fmt: skip

    def test_state_and_place(self):  # A2
        jour = timezone.localdate()
        un = timedelta(days=1)
        for debut, fin, etat in ((jour - 2 * un, jour - un, "terminee"), (jour, jour, "en_cours"),
                                 (jour + un, jour + un, "prevue")):  # fmt: skip
            self.assertEqual(self.session(debut, fin).etat(), etat)
        self.assertFalse(self.session(pays="rd congo").a_l_etranger)
        self.assertTrue(self.session(pays="Suisse").a_l_etranger)
        self.assertFalse(self.session(pays="Suisse", a_distance=True).a_l_etranger)

    def test_new_dates_suit_the_agents(self):  # A7
        autre = self.session(date(2026, 3, 9), date(2026, 3, 13))
        self.inscrire(autre, self.jean)
        session = self.session(places=2)
        self.inscrire(session, self.jean, self.anne, valider=True)
        for champs, champ in (({"date_fin": date(2026, 3, 9)}, "date_debut"),
                              ({"places": 1}, "places")):  # fmt: skip
            self.assertIn(champ, self.erreurs(sessions.enregistrer, self.saisie, session, **champs))
            session.refresh_from_db()
            self.assertEqual((session.date_fin, session.places), (VENDREDI, 2))
        sessions.enregistrer(self.saisie, session, date_fin=date(2026, 3, 7), places=None)

    def test_cancelled(self):  # A8
        session = self.session()
        [i] = self.inscrire(session, self.jean)
        self.assertIn("motif", self.erreurs(sessions.annuler, session, " ", self.saisie))
        sessions.annuler(session, "Formateur malade", self.saisie)
        for faire in (lambda: sessions.enregistrer(self.saisie, session, heures=3),
                      lambda: sessions.inscrire(session, [self.anne], self.saisie),
                      lambda: services.valider(i.operation, self.chef_bureau)):  # fmt: skip
            self.assertEqual(self.erreurs(faire), {"": [SESSION_ANNULEE]})
        with self.assertRaises(PermissionError):
            Session.objects.get().save()
        self.inscrire(self.session(), self.jean)  # the same days are free again


class InscriptionTests(Base):
    def test_all_or_none(self):  # A3, A4
        nouveau = self.engager("Nouveau", debut=date(2026, 3, 4))
        session = self.session()
        self.assertEqual(self.erreurs(sessions.inscrire, session, [], self.saisie),
                         {"agents": [sessions.AUCUN_AGENT]})  # fmt: skip
        lues = self.erreurs(sessions.inscrire, session, [self.jean, nouveau], self.saisie)
        self.assertEqual(lues, {"agents": ["Nouveau n'est pas en service le 02/03/2026."]})
        self.assertFalse(Inscription.objects.exists())
        self.inscrire(session, self.jean)
        self.assertIn("déjà sur la liste",
                      str(self.erreurs(sessions.inscrire, session, [self.jean], None)))  # fmt: skip
        autre = self.session(VENDREDI, date(2026, 3, 10), places=1)
        self.assertIn("Jean suit déjà « Excel »",
                      str(self.erreurs(sessions.inscrire, autre, [self.jean], None)))  # fmt: skip
        self.inscrire(autre, self.anne)
        troisieme = self.engager("Marc")
        self.assertIn("Il reste 0 place",
                      str(self.erreurs(sessions.inscrire, autre, [troisieme], None)))  # fmt: skip

    def test_validated_at_once(self):  # A5
        session = self.session()
        faites = self.inscrire(session, self.jean, self.anne)
        with self.assertRaises(PermissionDenied):
            services.valider(faites[0].operation, self.saisie)
        self.assertEqual(self.erreurs(sessions.valider, session, self.saisie),
                         {"": [sessions.RIEN_A_VALIDER]})  # fmt: skip
        self.assertEqual(sessions.valider(session, self.chef_bureau), 2)
        self.assertEqual({i.operation.statut for i in Inscription.objects.all()}, {"validee"})

    def test_rejected_or_withdrawn(self):  # A6
        session = self.session(places=1)
        [i] = self.inscrire(session, self.jean)
        self.assertEqual(self.erreurs(sessions.retirer, i, "x", self.saisie),
                         {"": [sessions.A_REJETER]})  # fmt: skip
        services.rejeter(i.operation, self.chef_bureau, "Service en sous-effectif")
        [i] = self.inscrire(session, self.jean, valider=True)
        self.assertIn("motif", self.erreurs(sessions.retirer, i, "", self.saisie))
        sessions.retirer(i, "Malade", self.saisie)
        self.assertEqual(self.erreurs(sessions.retirer, i, "x", self.saisie),
                         {"": [sessions.DEJA_RETIREE]})  # fmt: skip
        self.inscrire(session, self.jean)
        self.assertEqual(session.inscriptions.count(), 3)

    def test_the_api(self):  # A9
        client = self.api()
        corps = {"formation": self.excel.pk, "organisme": self.institut.pk, "ville": "Genève",
                 "pays": "Suisse", "date_debut": "2026-03-02", "date_fin": "2026-03-06",
                 "heures": 21, "cout": "900"}  # fmt: skip
        session = client.post(URL, corps, format="json")
        self.assertEqual(session.status_code, 201, session.content)
        url = f"{URL}{session.json()['id']}/"
        lue = client.post(f"{url}inscrire/", {"agents": [self.jean.pk, self.anne.pk]},
                          format="json").json()  # fmt: skip
        self.assertEqual((lue["inscrits"], lue["valides"], lue["a_valider"]), (2, 0, 0))
        operation = Inscription.objects.first().operation_id
        vue = self.api(self.chef_bureau).get(f"/api/validations/{operation}/").json()
        self.assertEqual(vue["inscription"]["lieu"], "Genève, Suisse")
        self.chef_bureau.groups.add(Group.objects.get(name="Chef de service — Formation"))
        chef = type(self.chef_bureau).objects.get(pk=self.chef_bureau.pk)  # its rights anew
        self.assertEqual(self.api(chef).get(url).json()["a_valider"], 2)
        self.assertEqual(self.api(chef).post(f"{url}valider/").json()["valides"], 2)
        i = Inscription.objects.first()
        retrait = f"/api/formation/inscriptions/{i.pk}/retirer/"
        self.assertEqual(client.post(retrait, {}, format="json").status_code, 400)
        self.assertEqual(client.post(retrait, {"motif": "Malade"}, format="json").status_code, 204)
        lue = client.get(url).json()
        self.assertEqual((lue["valides"], sum(p["retiree"] for p in lue["participants"])), (1, 1))
        self.assertEqual([len(client.get(f"{URL}?annee={a}").json()) for a in (2025, 2026)], [0, 1])
        avant, apres = (
            self.session(date(2026, 1, 5)),
            self.session(date(2026, 6, 1), date(2026, 6, 2)),
        )
        lues = [s["id"] for s in client.get(f"{URL}?annee=2026").json()]
        self.assertEqual(lues, [apres.pk, session.json()["id"], avant.pk])
        for user, code in ((self.directeur, 403), (member("s", "Social"), 403)):
            self.assertEqual(self.api(user).post(URL, corps, format="json").status_code, code)
            self.assertEqual(self.api(user).post(f"{url}annuler/").status_code, code)
        self.assertEqual(self.api(self.directeur).get(url).status_code, 200)
        self.assertEqual(self.api(member("s2", "Social")).get(url).status_code, 403)
        lue = client.patch(url, {"heures": 30}, format="json")
        self.assertEqual(lue.json()["heures"], 30)
        lue = client.post(f"{url}annuler/", {"motif": "Reportée"}, format="json")
        self.assertEqual(lue.json()["etat"], "annulee")


class DemoTests(TestCase):  # without Base: its own plans would keep the demo's away
    @override_settings(DEBUG=True)
    def test_demo(self):
        def lancer(nom, **options):
            call_command(nom, stdout=StringIO(), **options)

        lancer("create_demo_users", password="demo-pass-2026")
        for nom in ("organisation", "classification", "fonctions", "types_contrat", "pieces",
                    "sorties", "banques", "parametres", "agents"):  # fmt: skip
            lancer(f"create_demo_{nom}")
        for _ in range(2):
            lancer("create_demo_sessions")
            self.assertEqual(Session.objects.count(), 4)
        self.assertEqual(plans.en_preparation(timezone.localdate().year + 1).lignes.count(), 4)
        statuts = set(Inscription.objects.values_list("operation__statut", flat=True))
        self.assertEqual(statuts, {"validee", "soumise", "rejetee"})
