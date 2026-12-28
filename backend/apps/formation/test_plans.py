"""The training plan and its budget. The criteria A are those of
specs/2026-12-28-training-plan/validation.md."""

from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction

from apps.referentiels.test_access import member
from apps.validations import services

from . import plans, sessions
from .models import PLAN_FIGE, UNE_FOIS, Besoin, Formation, Inscription, LignePlan, PlanFormation
from .test_sessions import Base

AN = 2030


class PlanTests(Base):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.anglais = Formation.objects.create(intitule="Anglais", domaine="Langues")

    def besoin(self, formation=None, agents=3, unite=None, annee=AN):
        return Besoin.objects.create(annee=annee, unite=unite or self.bcar, agents=agents,
                                     formation=formation or self.excel)  # fmt: skip

    def approuver(self, plan):
        plans.soumettre(plan, self.saisie)
        for qui in (self.chef_bureau, self.directeur):
            services.valider(plan.operation, qui)

    def lignes(self, plan):
        return [(li.formation, li.agents, li.cout) for li in plan.lignes.all()]

    def test_from_the_needs(self):  # A2, A3
        self.besoin()
        self.besoin(agents=2, unite=self.baut)
        ecarte = self.besoin(self.anglais)
        plans.ecarter(ecarte, "Déjà suivie", self.saisie)
        plan = plans.creer(AN, self.saisie)
        self.assertEqual(self.lignes(plan), [(self.excel, 5, None)])
        self.assertEqual(self.erreurs(plans.soumettre, plan, self.saisie),
                         {"": [plans.COUT_MANQUANT.format(formations="Excel")]})  # fmt: skip
        plans.reprendre(ecarte, self.saisie)
        self.assertEqual(plans.ajouter_besoins(plan, self.saisie), 1)
        self.assertEqual(plans.ajouter_besoins(plan, self.saisie), 0)
        ligne = {"formation": self.excel, "agents": 1, "cout": 1}
        self.assertEqual(self.erreurs(plans.enregistrer, plan, [ligne, ligne], self.saisie),
                         {"lignes": [UNE_FOIS]})  # fmt: skip
        plans.enregistrer(plan, [], self.saisie)
        self.assertEqual(self.erreurs(plans.soumettre, plan, self.saisie), {"": [plans.PLAN_VIDE]})
        with self.assertRaises(IntegrityError), transaction.atomic():
            LignePlan.objects.create(plan=plan, formation=self.excel, agents=0)

    def test_the_circuit_and_the_versions(self):  # A4, A5
        plan = plans.creer(AN, self.saisie)
        ligne = {"formation": self.excel, "agents": 4, "cout": Decimal(800), "trimestre": 2}
        plans.enregistrer(plan, [ligne], self.saisie)
        plans.soumettre(plan, self.saisie)
        self.assertEqual(self.erreurs(plans.enregistrer, plan, [], self.saisie), {"": [PLAN_FIGE]})
        services.rejeter(plan.operation, self.chef_bureau, "Trop cher pour cette année")
        plans.soumettre(plan, self.saisie)
        self.assertEqual(services.valider(plan.operation, self.chef_bureau).statut, "a_approuver")
        self.assertIsNone(plans.en_vigueur(AN))
        self.assertIn("version 1", str(self.erreurs(plans.creer, AN, self.saisie)))
        services.valider(plan.operation, self.directeur)
        with self.assertRaisesMessage(PermissionError, PLAN_FIGE):
            LignePlan.objects.get(plan=plan).save()
        with self.assertRaisesMessage(PermissionError, PLAN_FIGE):
            LignePlan.objects.get(plan=plan).delete()
        suivant = plans.creer(AN, self.saisie)
        self.assertEqual((suivant.numero, self.lignes(suivant)), (2, self.lignes(plan)))
        self.assertEqual(plans.en_vigueur(AN), plan)
        plans.enregistrer(suivant, [ligne | {"cout": 900}], self.saisie)
        self.approuver(suivant)
        self.assertEqual((plans.en_vigueur(AN), plans.en_preparation(AN)), (suivant, None))
        self.assertEqual(plans.en_vigueur(AN).budget, 900)

    def test_the_budget(self):  # A6
        self.planifier(2024, self.excel, self.anglais)
        hors = Formation.objects.create(intitule="Zumba", domaine="Sport")
        mars = {"debut": date(2024, 3, 4), "fin": date(2024, 3, 5)}
        une = self.session(**mars, cout=Decimal(700))
        self.inscrire(une, self.jean, self.anne, valider=True)
        self.session(**mars, cout=Decimal(560000), devise="CDF", taux=Decimal(2800))
        self.session(**mars, cout=None)
        self.session(**mars, formation=hors, cout=Decimal(50))
        sessions.annuler(self.session(**mars), "Formateur malade", self.saisie)
        lu = plans.suivi(2024)
        excel = next(li for li in lu["lignes"] if li["formation"] == self.excel.pk)
        self.assertEqual((excel["realise"], excel["engage"], excel["reste"]), (900, 0, 100))
        self.assertEqual((excel["sessions"], excel["sans_cout"], excel["agents"]), (3, 1, 2))
        self.assertEqual([li["au_plan"] for li in lu["lignes"]], [True, True, False])
        total = lu["total"]
        self.assertEqual((total["budget"], total["realise"], total["reste"]), (2000, 950, 1050))
        self.planifier(AN, self.excel)
        self.session(date(AN, 3, 4), date(AN, 3, 5), cout=Decimal(1200))
        total = plans.suivi(AN)["total"]
        self.assertEqual((total["engage"], total["reste"]), (1200, -200))
        self.assertEqual(plans.suivi(1999 + 2)["total"], {})

    def test_an_enrolment_outside_the_plan(self):  # A7, A8
        jours = date(2026, 5, 4), date(2026, 5, 5)
        session = self.session(*jours, formation=self.anglais)
        self.inscrire(session, self.jean)
        operation = Inscription.objects.get().operation
        self.assertEqual(operation.motif_approbation, plans.HORS_PLAN.format(annee=2026))
        sessions.valider(session, self.chef_bureau)
        url = f"/api/formation/sessions/{session.pk}/"
        directeur = self.api(self.directeur)
        self.assertEqual(directeur.get(url).json()["a_valider"], 1)
        self.assertEqual(directeur.post(f"{url}valider/").json()["valides"], 1)
        self.assertEqual(self.api(member("s", "Social")).post(f"{url}valider/").status_code, 403)
        [i] = self.inscrire(self.session(*jours), self.anne, valider=True)
        self.assertTrue(i.validee)
        [i] = self.inscrire(self.session(date(2022, 5, 4), date(2022, 5, 5)), self.anne)
        self.assertEqual(i.operation.motif_approbation, plans.SANS_PLAN.format(annee=2022))

    def test_the_api(self):  # A1, A9
        client = self.api()
        besoins = "/api/formation/besoins/"
        corps = {"annee": AN, "unite": self.bcar.pk, "formation": self.excel.pk, "agents": 3,
                 "priorite": "haute"}  # fmt: skip
        self.assertEqual(set(client.post(besoins, {}, format="json").json()),
                         {"annee", "unite", "formation", "agents"})  # fmt: skip
        besoin = client.post(besoins, corps, format="json").json()
        url, etats = f"{besoins}{besoin['id']}/", [besoin["etat"]]

        def etat():
            [lu] = client.get(f"{besoins}?annee={AN}").json()
            etats.append(lu["etat"])

        self.assertEqual(client.post(f"{url}ecarter/", {}, format="json").status_code, 400)
        client.post(f"{url}ecarter/", {"motif": "Trop tôt"}, format="json")
        etat()
        client.post(f"{url}reprendre/")
        base = "/api/formation/plans/"
        lu = client.post(base, {"annee": AN}, format="json").json()
        plan = lu["en_preparation"]
        self.assertEqual((plan["lignes"][0]["agents"], lu["en_vigueur"]), (3, None))
        etat()
        lignes = [{"formation": self.excel.pk, "agents": 3, "cout": "450.00", "trimestre": 1}]
        lu = client.post(f"{base}{plan['id']}/lignes/", {"lignes": lignes}, format="json").json()
        self.assertEqual(lu["en_preparation"]["budget"], "450.00")
        lu = client.post(f"{base}{plan['id']}/soumettre/").json()
        self.assertEqual(lu["en_preparation"]["statut"], "soumise")
        operation = PlanFormation.objects.get(pk=plan["id"]).operation
        self.assertIsNone(
            self.api(self.chef_bureau).get(f"/api/validations/{operation.pk}/").json()["plan"]
        )
        vue = self.api(self.directeur).get(f"/api/validations/{operation.pk}/").json()
        self.assertEqual((vue["plan"]["budget"], vue["plan"]["formations"]), (450, 1))
        services.valider(operation, self.chef_bureau)
        services.valider(operation, self.directeur)
        etat()
        self.assertEqual(etats, ["a_etudier", "ecarte", "en_preparation", "au_plan"])
        for user, code in ((self.directeur, 200), (member("s2", "Social"), 403)):
            self.assertEqual(self.api(user).get(f"{base}?annee={AN}").status_code, code)
            self.assertEqual(self.api(user).post(base, {}, format="json").status_code, 403)
            self.assertEqual(self.api(user).post(besoins, corps, format="json").status_code, 403)
