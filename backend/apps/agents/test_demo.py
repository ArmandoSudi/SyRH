"""create_demo_agents (agent identity D20, contact details D19, contract D20, position
history D22, bank account D19)."""

from datetime import date, timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.audit.models import EntreeAudit

from .models import Affectation, Agent, Classement, CompteBancaire, Contrat, Coordonnees


class DemoAgentsTests(TestCase):
    def run_command(self):
        out = StringIO()
        call_command("create_demo_agents", stdout=out)
        return out.getvalue()

    @override_settings(DEBUG=False)
    def test_refuses_without_debug(self):
        with self.assertRaises(CommandError):
            self.run_command()
        self.assertFalse(Agent.objects.exists())

    @override_settings(DEBUG=True)
    def test_creates_valid_agents_once(self):
        self.assertIn("16 créés", self.run_command())
        for obj in Agent.objects.all():
            obj.full_clean()  # every rule holds
        self.assertEqual(set(Agent.objects.values_list("sexe", flat=True)), {"M", "F"})
        self.assertTrue(Agent.objects.filter(postnom="").exists())
        self.assertTrue(Agent.objects.exclude(nationalite="Congolaise").exists())
        self.assertFalse(
            EntreeAudit.objects.filter(table__model="agent").exclude(auteur=None).exists()
        )

        before = (Agent.objects.count(), EntreeAudit.objects.count())
        self.assertIn("0 créés", self.run_command())
        self.assertEqual((Agent.objects.count(), EntreeAudit.objects.count()), before)

    @override_settings(DEBUG=True)
    def test_gives_fifteen_agents_valid_contact_details_once(self):
        self.assertIn("15 fiches de coordonnées créées", self.run_command())
        rows = Coordonnees.objects.all()
        self.assertEqual(rows.count(), 15)
        for row in rows:
            row.full_clean()  # every rule holds
        self.assertEqual(
            list(
                Agent.objects.filter(coordonnees__isnull=True).values_list("matricule", flat=True)
            ),
            ["ARPTC/0012/2024"],
        )
        for empty in ("courriel", "telephone_secondaire", "urgence_nom"):
            with self.subTest(empty):
                self.assertTrue(rows.filter(**{empty: ""}).exists())
        self.assertTrue(rows.exclude(urgence_nom="").exists())
        self.assertFalse(
            EntreeAudit.objects.filter(table__model="coordonnees").exclude(auteur=None).exists()
        )

        before = (Coordonnees.objects.count(), EntreeAudit.objects.count())
        self.assertIn("0 fiches de coordonnées créées", self.run_command())
        self.assertEqual((Coordonnees.objects.count(), EntreeAudit.objects.count()), before)

    @override_settings(DEBUG=True)
    def test_loads_the_types_then_valid_contracts_once(self):
        self.assertIn("20 contrats créés", self.run_command())
        for row in Contrat.objects.select_related("type_contrat"):
            row.full_clean()  # every rule holds, the type open on the start date

        def shape(matricule):
            agent = Agent.objects.get(matricule=matricule)
            return [c.type_contrat.code for c in agent.contrats.order_by("date_debut")]

        self.assertEqual(shape("ARPTC/0006/2014"), ["CDD", "CDD", "CDI"])
        self.assertEqual(shape("ARPTC/0012/2024"), [])
        self.assertTrue(Contrat.objects.exclude(fin_periode_essai=None).exists())

        # Kabeya's current CDD ends 60 days from today (career alerts).
        today = timezone.localdate()
        current = Agent.objects.get(matricule="ARPTC/0011/2022").contrat_au(today)
        self.assertEqual((current.type_contrat.code, current.date_fin),
                         ("CDD", today + timedelta(days=60)))  # fmt: skip
        ruth = Agent.objects.get(matricule="ARPTC/0016/2026").contrat_au(today)
        self.assertEqual((ruth.date_debut, ruth.fin_periode_essai),
                         (today - timedelta(days=60), today + timedelta(days=20)))  # fmt: skip

        hired = {a.matricule: a.date_engagement for a in Agent.objects.all()}
        self.assertEqual(hired["ARPTC/0001/2008"], date(2015, 1, 1))  # demo types open in 2015
        self.assertEqual(hired["ARPTC/0008/2016"], date(2016, 2, 1))
        self.assertIsNone(hired["ARPTC/0012/2024"])
        self.assertFalse(
            EntreeAudit.objects.filter(table__model="contrat").exclude(auteur=None).exists()
        )

        before = (Contrat.objects.count(), EntreeAudit.objects.count())
        self.assertIn("0 contrats créés", self.run_command())
        self.assertEqual((Contrat.objects.count(), EntreeAudit.objects.count()), before)

    @override_settings(DEBUG=True)
    def test_loads_the_reference_data_then_valid_positions_once(self):
        out = self.run_command()
        self.assertIn("19 affectations créées", out)
        self.assertIn("21 classements créés", out)
        for model in (Affectation, Classement):
            for row in model.objects.all():
                row.full_clean()  # references open and the date under contract

        agents = Agent.objects.prefetch_related("contrats", "affectations", "classements")
        for agent in agents:
            with self.subTest(agent.matricule):
                hired = agent.date_engagement
                if hired is None:  # ARPTC/0012/2024: no contract, no position
                    self.assertEqual(agent.matricule, "ARPTC/0012/2024")
                    self.assertFalse(agent.affectations.all() or agent.classements.all())
                    continue
                self.assertEqual(agent.affectations.all()[0].date_effet, hired)
                self.assertEqual(agent.classements.all()[0].date_effet, hired)

        def history(matricule, related, label):
            agent = Agent.objects.get(matricule=matricule)
            return [label(row) for row in getattr(agent, related).order_by("date_effet")]

        def where(row):
            return (row.unite.code, row.unite.type, row.fonction.code)

        def grade(row):
            return (row.echelon.grade.code, row.echelon.numero)

        # A transfer to another site with a function change.
        self.assertEqual(
            history("ARPTC/0005/2012", "affectations", where),
            [("DT-TEL-FRQ", "service", "ING"), ("RP-NK-TEC", "service", "CS")],
        )
        # The same code, before and after the restructuring of 1 July 2025.
        self.assertEqual(
            history("ARPTC/0008/2016", "affectations", where),
            [("DT-CTL", "service", "ING"), ("DT-CTL", "departement", "CDEP")],
        )
        # A promotion.
        self.assertEqual(history("ARPTC/0004/2011", "classements", grade), [("AT1", 2), ("ATP", 1)])

        # A future promotion is not current on the day this phase was written.
        future = Agent.objects.get(matricule="ARPTC/0010/2020")
        self.assertEqual(grade(future.classement_au(date(2026, 11, 21))), ("AT2", 1))
        self.assertEqual(grade(future.classement_au(date(2027, 1, 1))), ("AT1", 1))

        self.assertFalse(
            EntreeAudit.objects.filter(table__model__in=["affectation", "classement"])
            .exclude(auteur=None)
            .exists()
        )

        before = (Affectation.objects.count(), Classement.objects.count(),
                  EntreeAudit.objects.count())  # fmt: skip
        out = self.run_command()
        self.assertIn("0 affectations créées, 0 classements créés", out)
        self.assertEqual(
            (Affectation.objects.count(), Classement.objects.count(), EntreeAudit.objects.count()),
            before,
        )

    @override_settings(DEBUG=True)
    def test_loads_the_banks_then_valid_accounts_once(self):
        self.assertIn("18 comptes bancaires créés", self.run_command())
        for row in CompteBancaire.objects.all():
            row.full_clean()  # format, bank open on the date, number held by one agent
        numbers = CompteBancaire.objects.values_list("banque_id", "numero", "agent_id")
        self.assertEqual(len({(b, n) for b, n, _ in numbers}), len(numbers))

        for agent in Agent.objects.prefetch_related("contrats", "comptes_bancaires"):
            with self.subTest(agent.matricule):
                hired, comptes = agent.date_engagement, agent.comptes_bancaires.all()
                if hired is None:  # ARPTC/0012/2024: no contract, no account
                    self.assertEqual(agent.matricule, "ARPTC/0012/2024")
                    self.assertFalse(comptes)
                    continue
                self.assertEqual(comptes[0].date_effet, hired)

        def history(matricule):
            agent = Agent.objects.get(matricule=matricule)
            return [(row.banque.code, row.banque.nom, row.date_effet)
                    for row in agent.comptes_bancaires.order_by("date_effet")]  # fmt: skip

        # A change of bank.
        self.assertEqual([code for code, _, _ in history("ARPTC/0005/2012")], ["BCF", "CEQ"])
        # The same bank code, before and after its merger.
        self.assertEqual(
            [(code, nom) for code, nom, _ in history("ARPTC/0003/2010")],
            [("UBK", "Union des Banques du Kasaï"), ("UBK", "Union Bank Kivu-Kasaï")],
        )
        # A future change is not current on the day this phase was written.
        future = Agent.objects.get(matricule="ARPTC/0002/2008")
        self.assertEqual(future.compte_bancaire_au(date(2026, 11, 22)).banque.code, "BCF")
        self.assertEqual(future.compte_bancaire_au(date(2027, 1, 1)).banque.code, "BIK")

        entries = EntreeAudit.objects.filter(table__model="comptebancaire")
        self.assertEqual(set(entries.values_list("module", flat=True)), {"paie"})
        self.assertFalse(entries.exclude(auteur=None).exists())

        before = (CompteBancaire.objects.count(), EntreeAudit.objects.count())
        self.assertIn("0 comptes bancaires créés", self.run_command())
        self.assertEqual((CompteBancaire.objects.count(), EntreeAudit.objects.count()), before)


class DemoDocumentsTests(TestCase):
    """Demo documents (document storage D23)."""

    @override_settings(DEBUG=True)
    def test_documents_of_every_shape_once(self):
        from .management.commands.demo_files import pdf, png
        from .models import Document

        out = StringIO()
        call_command("create_demo_agents", stdout=out)
        self.assertIn("16 pièces déposées", out.getvalue())
        rows = Document.objects.select_related("type_document")
        self.assertEqual({row.type_mime for row in rows}, {"application/pdf", "image/png"})
        self.assertTrue(any(row.type_document.confidentiel for row in rows))
        self.assertEqual(rows.filter(retire=True).count(), 2)  # one before, one after its link
        for row in rows:
            row.full_clean()
            with row.fichier.open() as opened:
                self.assertEqual(len(opened.read()), row.taille)
        self.assertFalse(
            EntreeAudit.objects.filter(table__model="document").exclude(auteur=None).exists()
        )
        self.assertTrue(pdf("Test").startswith(b"%PDF-1.4"))
        self.assertTrue(png().startswith(b"\x89PNG"))

        before = (Document.objects.count(), EntreeAudit.objects.count())
        out = StringIO()
        call_command("create_demo_agents", stdout=out)
        self.assertIn("0 pièces déposées", out.getvalue())
        self.assertEqual((Document.objects.count(), EntreeAudit.objects.count()), before)


class DemoLinksTests(TestCase):
    """Demo links between documents and events (documents on events D25)."""

    @override_settings(DEBUG=True)
    def test_four_shapes_once(self):
        from .models import PieceJointe
        from .pieces import etats_pieces_de

        out = StringIO()
        call_command("create_demo_agents", stdout=out)
        self.assertIn("15 pièces jointes à des événements", out.getvalue())

        def statuses(matricule):
            agent = Agent.objects.get(matricule=matricule)
            return {
                str(e.evenement.evenement): (e.complet, e.manquantes)
                for e in etats_pieces_de(agent.pk)
                if e.evenement.evenement
            }

        self.assertEqual(statuses("ARPTC/0001/2008")["engagement"], (True, []))
        self.assertEqual(statuses("ARPTC/0002/2008")["engagement"], (False, ["DIP"]))
        self.assertEqual(statuses("ARPTC/0005/2012")["mutation"], (True, []))
        self.assertEqual(statuses("ARPTC/0005/2012")["promotion"], (True, []))
        self.assertEqual(statuses("ARPTC/0004/2011")["mutation"], (False, ["DEC"]))
        self.assertFalse(
            EntreeAudit.objects.filter(table__model="piecejointe").exclude(auteur=None).exists()
        )

        before = (PieceJointe.objects.count(), EntreeAudit.objects.count())
        out = StringIO()
        call_command("create_demo_agents", stdout=out)
        self.assertIn("0 pièces jointes", out.getvalue())
        self.assertEqual((PieceJointe.objects.count(), EntreeAudit.objects.count()), before)


class LoadAgentsTests(TestCase):
    """create_load_agents (agent list D18)."""

    def run_command(self, nombre=60):
        out = StringIO()
        call_command("create_load_agents", nombre=nombre, stdout=out)
        return out.getvalue()

    @override_settings(DEBUG=False)
    def test_refuses_without_debug(self):
        with self.assertRaises(CommandError):
            self.run_command()

    @override_settings(DEBUG=True)
    def test_creates_valid_agents_with_histories_and_audit_once(self):
        self.assertIn("60 créés", self.run_command())
        agents = Agent.objects.filter(matricule__startswith="CHARGE/")
        self.assertEqual(agents.count(), 60)
        for model in (Agent, Contrat, Affectation, Classement):
            rows = model.objects.all()[:40]
            for row in rows:
                row.full_clean()  # every rule holds
        self.assertTrue(Affectation.objects.exists() and Classement.objects.exists())
        self.assertEqual(
            EntreeAudit.objects.filter(
                table__model="agent", objet_libelle__startswith="CHARGE/"
            ).count(),
            60,
        )
        before = (Agent.objects.count(), EntreeAudit.objects.count())
        self.assertIn("0 créés, 60 déjà présents", self.run_command())
        self.assertEqual((Agent.objects.count(), EntreeAudit.objects.count()), before)


class DemoCircuitTests(TestCase):
    """The validation circuit of the demo accounts (validation workflow)."""

    @override_settings(DEBUG=True)
    def test_demo_accounts_sit_in_the_hr_circuit(self):
        from django.utils import timezone

        from apps.validations import circuit

        call_command("create_demo_users", password="demo-pass-2026", stdout=StringIO())
        call_command("create_demo_agents", stdout=StringIO())
        users = {
            u.username: u for u in get_user_model().objects.filter(username__startswith="demo.")
        }
        jour = timezone.localdate()

        def chain(username):
            return [u.username for u in circuit.validateurs(users[username], jour)]

        self.assertEqual(chain("demo.carriere"), ["demo.chef-bureau-carriere"])
        self.assertEqual(chain("demo.chef-bureau-carriere"), ["demo.chef-carriere"])
        self.assertEqual(chain("demo.chef-carriere"), ["demo.direction"])
        self.assertEqual(chain("demo.direction"), [])
        self.assertEqual(chain("demo.personnel"), ["demo.chef-personnel"])

    @override_settings(DEBUG=True)
    def test_a_demo_wife_already_a_dependant(self):
        call_command("create_demo_agents", stdout=StringIO())
        agent = Agent.objects.get(matricule="ARPTC/0001/2008")
        self.assertEqual(agent.conjoint_a_charge(date.today()).nom, "Mbuyi")
        out = StringIO()
        call_command("create_demo_agents", stdout=out)
        self.assertIn("0 épouses créées", out.getvalue())

    @override_settings(DEBUG=True)
    def test_demo_children_already_dependants(self):
        out = StringIO()
        call_command("create_demo_agents", stdout=out)
        self.assertIn("5 enfants créés", out.getvalue())
        pere = Agent.objects.get(matricule="ARPTC/0001/2008")
        self.assertEqual(
            [e.prenom for e in pere.enfants_a_charge(date.today())], ["Daniel", "Sarah"]
        )
        mere = Agent.objects.get(matricule="ARPTC/0002/2008")
        self.assertEqual([e.prenom for e in mere.enfants_a_charge(date.today())], ["Michée"])
        out = StringIO()
        call_command("create_demo_agents", stdout=out)
        self.assertIn("0 enfants créés", out.getvalue())

    @override_settings(DEBUG=True)
    def test_a_demo_divorce(self):
        out = StringIO()
        call_command("create_demo_agents", stdout=out)
        self.assertIn("1 fins de qualité de dépendant créées", out.getvalue())
        bahati = Agent.objects.get(matricule="ARPTC/0005/2012")
        self.assertIsNone(bahati.conjoint_a_charge(date.today()))
        self.assertEqual(bahati.conjoint_a_charge(date(2020, 1, 1)).nom, "Kavira")
        out = StringIO()
        call_command("create_demo_agents", stdout=out)
        self.assertIn("0 fins de qualité de dépendant créées", out.getvalue())

    @override_settings(DEBUG=True)
    def test_the_demo_computes_the_alerts_once(self):
        from apps.alertes.models import Alerte

        out = StringIO()
        call_command("create_demo_agents", stdout=out)
        self.assertIn("9 ouverte(s)", out.getvalue())
        enfants = Alerte.objects.filter(type__code="ENFANT_LIMITE_AGE")
        self.assertEqual(sorted((a.objet.prenom, a.delai_jours) for a in enfants),
                         [("David", 90), ("Esther", 30), ("Esther", 90)])  # fmt: skip
        carriere = Alerte.objects.exclude(type__code="ENFANT_LIMITE_AGE")
        rows = sorted((a.type.code, a.agent.matricule, a.delai_jours) for a in carriere)
        self.assertEqual(rows, [
            ("FIN_CONTRAT", "ARPTC/0011/2022", 90),
            ("FIN_PERIODE_ESSAI", "ARPTC/0016/2026", 30),
            ("RETRAITE", "ARPTC/0003/2010", 90),
            ("RETRAITE", "ARPTC/0003/2010", 180),
            ("RETRAITE", "ARPTC/0003/2010", 365),
            ("RETRAITE", "ARPTC/0006/2014", 365),
        ])  # fmt: skip
        out = StringIO()
        call_command("create_demo_agents", stdout=out)
        self.assertIn("0 ouverte(s)", out.getvalue())


class DemoPromotionsTests(TestCase):
    """The demo promotions and advancements (promotions, group 5)."""

    @override_settings(DEBUG=True)
    def test_decisions_and_a_promotion_awaiting_approval_once(self):
        from apps.validations.models import StatutOperation

        call_command("create_demo_users", password="demo-pass-2026", stdout=StringIO())
        call_command("create_demo_agents", stdout=StringIO())
        retro = Classement.objects.get(
            agent__matricule="ARPTC/0004/2011", date_effet=date(2021, 7, 1)
        )
        self.assertEqual(retro.reference_decision, "DEC/DG/2021/112")
        self.assertGreater(retro.date_decision, retro.date_effet)
        avancement = Classement.objects.get(
            agent__matricule="ARPTC/0008/2016", date_effet=date(2025, 1, 1)
        )
        self.assertEqual(avancement.reference_decision, "")

        attente = Classement.objects.select_related("operation").get(
            agent__matricule="ARPTC/0011/2022", date_effet=date(2026, 10, 1)
        )
        self.assertEqual(attente.operation.type_operation, "promotion")
        self.assertEqual(attente.operation.statut, StatutOperation.A_APPROUVER)
        self.assertEqual(attente.pieces_jointes.count(), 1)
        self.assertEqual(attente.agent.classement_au(date(2026, 12, 1)).echelon.grade.code, "AGM")

        call_command("create_demo_agents", stdout=StringIO())
        self.assertEqual(Classement.objects.filter(agent__matricule="ARPTC/0011/2022").count(), 2)


class DemoMutationsTests(TestCase):
    """The demo transfers (transfers, group 5)."""

    @override_settings(DEBUG=True)
    def test_decisions_and_a_transfer_awaiting_validation_once(self):
        from apps.validations.models import StatutOperation

        call_command("create_demo_users", password="demo-pass-2026", stdout=StringIO())
        call_command("create_demo_agents", stdout=StringIO())
        tresorerie = Affectation.objects.get(
            agent__matricule="ARPTC/0004/2011", date_effet=date(2021, 7, 1)
        )
        self.assertEqual(tresorerie.reference_decision, "DEC/DG/2021/098")
        attente = Affectation.objects.select_related("operation").get(
            agent__matricule="ARPTC/0006/2014", date_effet=date(2026, 11, 15)
        )
        self.assertEqual(attente.operation.type_operation, "mutation")
        self.assertEqual(attente.operation.statut, StatutOperation.SOUMISE)
        self.assertEqual(attente.pieces_jointes.count(), 1)
        call_command("create_demo_agents", stdout=StringIO())
        self.assertEqual(Affectation.objects.filter(agent__matricule="ARPTC/0006/2014").count(), 2)


class DemoInterimsTests(TestCase):
    """The demo interims (interims, group 5)."""

    @override_settings(DEBUG=True)
    def test_one_in_force_one_submitted_once(self):
        from django.utils import timezone

        from apps.validations import circuit
        from apps.validations.models import StatutOperation

        from .models import Interim

        call_command("create_demo_users", password="demo-pass-2026", stdout=StringIO())
        call_command("create_demo_agents", stdout=StringIO())
        today = timezone.localdate()
        en_cours = Interim.objects.select_related("operation", "titulaire_remplace").get(
            agent__matricule="ARPTC/0004/2011"
        )
        self.assertEqual(en_cours.operation.statut, StatutOperation.VALIDEE)
        self.assertEqual(en_cours.titulaire_remplace.matricule, "ARPTC/0003/2010")
        self.assertEqual(list(Interim.objects.en_vigueur(today)), [en_cours])
        self.assertEqual(en_cours.pieces_jointes.count(), 1)
        attente = Interim.objects.select_related("operation").get(
            agent__matricule="ARPTC/0005/2012"
        )
        self.assertEqual(attente.operation.statut, StatutOperation.SOUMISE)
        # The demo validations keep their validators.
        carriere = get_user_model().objects.get(username="demo.carriere")
        self.assertEqual([u.username for u in circuit.validateurs(carriere, today)],
                         ["demo.chef-bureau-carriere"])  # fmt: skip
        call_command("create_demo_agents", stdout=StringIO())
        self.assertEqual(Interim.objects.count(), 2)


class DemoSuspensionsTests(TestCase):
    """The demo suspensions (suspensions, group 5)."""

    @override_settings(DEBUG=True)
    def test_one_renewed_to_the_limit_one_awaiting_reprise_once(self):
        from django.utils import timezone

        from apps.validations import circuit

        from .models import StatutAgent, Suspension

        call_command("create_demo_users", password="demo-pass-2026", stdout=StringIO())
        call_command("create_demo_sorties", stdout=StringIO())
        call_command("create_demo_agents", stdout=StringIO())
        today = timezone.localdate()
        ngalula = Agent.objects.get(matricule="ARPTC/0010/2020")
        kahindo = Agent.objects.get(matricule="ARPTC/0008/2016")
        self.assertEqual(ngalula.statut_au(today), StatutAgent.EN_DISPONIBILITE)
        self.assertEqual(ngalula.suspensions.count(), 2)
        self.assertEqual(kahindo.statut_au(today), StatutAgent.DETACHE)
        self.assertLess(kahindo.suspension_au(today).date_fin, today)
        self.assertTrue(all(s.pieces_jointes.exists() for s in Suspension.objects.all()))
        carriere = get_user_model().objects.get(username="demo.carriere")
        self.assertEqual([u.username for u in circuit.validateurs(carriere, today)],
                         ["demo.chef-bureau-carriere"])  # fmt: skip
        call_command("create_demo_agents", stdout=StringIO())
        self.assertEqual(Suspension.objects.count(), 3)


class DemoSanctionTests(TestCase):
    """The demo sanctions and distinctions (sanctions and distinctions, group 5)."""

    @override_settings(DEBUG=True)
    def test_a_validated_blame_a_pending_retenue_and_a_distinction_once(self):
        from apps.validations.models import StatutOperation as S

        from .models import Distinction, Sanction

        call_command("create_demo_users", password="demo-pass-2026", stdout=StringIO())
        call_command("create_demo_sorties", stdout=StringIO())
        call_command("create_demo_agents", stdout=StringIO())
        bahati = Agent.objects.get(matricule="ARPTC/0005/2012")
        sanctions = {s.type.code: s for s in bahati.sanctions.select_related("operation")}
        self.assertEqual(sanctions["BLA"].operation.statut, S.VALIDEE)
        self.assertEqual(sanctions["RET"].operation.statut, S.A_APPROUVER)
        self.assertEqual(sanctions["RET"].retenue_au(sanctions["RET"].date_effet), 0)
        distinction = bahati.distinctions.get()
        self.assertEqual((distinction.type.code, distinction.operation.statut),
                         ("FEL", S.VALIDEE))  # fmt: skip
        rows = [*Sanction.objects.all(), *Distinction.objects.all()]
        self.assertTrue(all(row.pieces_jointes.exists() for row in rows))
        call_command("create_demo_agents", stdout=StringIO())
        self.assertEqual((Sanction.objects.count(), Distinction.objects.count()), (2, 1))


class DemoSortieTests(TestCase):
    """The demo exit (exit, group 5)."""

    @override_settings(DEBUG=True)
    def test_a_retired_agent_once(self):
        from django.utils import timezone

        from apps.validations.models import StatutOperation

        from .models import Sortie, StatutAgent

        call_command("create_demo_users", password="demo-pass-2026", stdout=StringIO())
        call_command("create_demo_sorties", stdout=StringIO())
        call_command("create_demo_agents", stdout=StringIO())
        sortie = Sortie.objects.select_related("operation", "agent").get()
        self.assertEqual(sortie.agent.matricule, "ARPTC/0009/2018")
        self.assertEqual(sortie.operation.statut, StatutOperation.VALIDEE)
        self.assertEqual(sortie.pieces_jointes.count(), 1)
        agent = Agent.objects.get(pk=sortie.agent_id)
        self.assertEqual(agent.statut_au(timezone.localdate()), StatutAgent.SORTI)
        call_command("create_demo_agents", stdout=StringIO())
        self.assertEqual(Sortie.objects.count(), 1)


class DemoRetraitesTests(TestCase):
    """The demo retirement forecast (retirement forecast, group 4)."""

    @override_settings(DEBUG=True)
    def test_due_soon_and_overdue(self):
        from django.utils import timezone

        from .retraites import prevision

        call_command("create_demo_users", password="demo-pass-2026", stdout=StringIO())
        call_command("create_demo_sorties", stdout=StringIO())
        call_command("create_demo_agents", stdout=StringIO())
        data = prevision(timezone.localdate(), horizon=2)
        marques = {row["matricule"]: row["retraite"]["marque"]
                   for rows in [data["en_retard"], *(g["agents"] for g in data["annees"])]
                   for row in rows}  # fmt: skip
        self.assertEqual(marques, {"ARPTC/0012/2024": "retard", "ARPTC/0003/2010": "3",
                                   "ARPTC/0006/2014": "12"})  # fmt: skip
        self.assertNotIn("ARPTC/0009/2018", marques)  # retired (Mavungu)


class DemoAbsencesTests(TestCase):
    """The demo absences (absences, group 5): one per status, with their pieces."""

    @override_settings(DEBUG=True)
    def test_one_absence_per_status_once(self):
        from .models import Absence

        call_command("create_demo_users", password="demo-pass-2026", stdout=StringIO())
        call_command("create_demo_absences", stdout=StringIO())
        rows = Absence.objects.with_statut().select_related("type")
        self.assertEqual(
            sorted((row.type.code, row.statut) for row in rows),
            [("AUT", "rejetee"), ("CA", "annulee"), ("CA", "validee"), ("CC", "brouillon"),
             ("MAL", "validee"), ("MAL", "validee"), ("MIS", "soumise")],
        )  # fmt: skip
        raccourcie = rows.get(date_fin_reelle__isnull=False)
        self.assertEqual(raccourcie.type.code, "MAL")
        self.assertTrue(all(row.pieces_jointes.exists() for row in rows if row.piece_exigee))
        out = StringIO()
        call_command("create_demo_absences", stdout=out)
        self.assertIn("0 créées", out.getvalue())
        self.assertEqual(Absence.objects.count(), 7)


class DemoCongesTests(TestCase):
    """The demo annual leave (annual leave, group 6): validated opening balances, and leave
    validated, awaiting validation and beyond the balance."""

    @override_settings(DEBUG=True)
    def test_balances_and_leave_once(self):
        from apps.validations.models import Operation

        from .models import Absence, SoldeConge

        call_command("create_demo_users", password="demo-pass-2026", stdout=StringIO())
        call_command("create_demo_conges", stdout=StringIO())
        soldes = SoldeConge.objects.select_related("operation")
        self.assertEqual(soldes.count(), 5)
        self.assertTrue(all(row.operation.statut == "validee" for row in soldes))
        from .management.commands.create_demo_conges import CONGES_DEMO

        conges = Absence.objects.filter(motif__in=[c[3] for c in CONGES_DEMO]).with_statut()
        statuts = sorted((row.agent.matricule, row.statut) for row in conges)
        self.assertEqual(statuts, [("ARPTC/0002/2008", "soumise"), ("ARPTC/0006/2014", "validee"),
                                   ("ARPTC/0013/2019", "a_approuver"),
                                   ("ARPTC/0014/2021", "validee")])  # fmt: skip
        au_dela = Operation.objects.get(
            absences__in=conges.filter(agent__matricule="ARPTC/0013/2019")
        )
        self.assertEqual(au_dela.statut, "a_approuver")
        self.assertTrue(au_dela.motif_approbation.startswith("Au-delà du solde"))
        out = StringIO()
        call_command("create_demo_conges", stdout=out)
        self.assertIn("0 soldes initiaux et 0 congés", out.getvalue())


class DemoMaladiesTests(TestCase):
    """The demo sick and maternity leave (maternity and sickness, group 6) open the three kinds
    of alert, and one leave past six months awaits the Direction RH."""

    @override_settings(DEBUG=True)
    def test_leave_and_alerts_once(self):
        from apps.alertes import moteur
        from apps.alertes.models import Alerte
        from apps.validations.models import Operation

        from .management.commands.create_demo_maladies import MALADIES_DEMO
        from .models import Absence

        call_command("create_demo_users", password="demo-pass-2026", stdout=StringIO())
        call_command("create_demo_maladies", stdout=StringIO())
        rows = Absence.objects.filter(motif__in=[m[-1] for m in MALADIES_DEMO]).with_statut()
        self.assertEqual(rows.count(), len(MALADIES_DEMO))
        attente = rows.get(statut="a_approuver")
        self.assertEqual(attente.agent.matricule, "ARPTC/0007/2015")
        motif = Operation.objects.get(absences=attente).motif_approbation
        self.assertTrue(motif.startswith("Au-delà de six mois de maladie"), motif)
        self.assertIsNotNone(rows.get(type__nature="maternite").naissance)
        moteur.calculer(timezone.localdate())
        codes = ("LIMITE_MALADIE", "MALADIES_REPETEES", "RETOUR_MATERNITE")
        alertes = Alerte.objects.filter(type__code__in=codes)
        self.assertEqual(sorted(alertes.values_list("type__code", "agent__matricule")), [
            ("LIMITE_MALADIE", "ARPTC/0005/2012"),
            ("MALADIES_REPETEES", "ARPTC/0004/2011"),
            ("RETOUR_MATERNITE", "ARPTC/0015/2017"),
        ])  # fmt: skip
        out = StringIO()
        call_command("create_demo_maladies", stdout=out)
        self.assertIn("0 créés", out.getvalue())


class DemoRelevesTests(TestCase):
    """The demo absence statement (days of absence for pay, group 5): last month validated, this
    month with a correction up, a correction down and a pending absence."""

    @override_settings(DEBUG=True)
    def test_statement_and_corrections_once(self):
        from . import releves
        from .models import ReleveAbsences

        call_command("create_demo_users", password="demo-pass-2026", stdout=StringIO())
        # The demo exits and suspensions need the reference data of create_demo_sorties.
        call_command("create_demo_sorties", stdout=StringIO())
        call_command("create_demo_maladies", stdout=StringIO())
        call_command("create_demo_releves", stdout=StringIO())
        self.assertEqual(ReleveAbsences.objects.get().operation.statut, "validee")
        ce_mois = timezone.localdate().replace(day=1)
        self.assertEqual(releves.blocage(ce_mois), "")
        self.assertEqual(len(releves.corrections(ce_mois)), 2)
        out = StringIO()
        call_command("create_demo_releves", stdout=out)
        self.assertIn("0 créé", out.getvalue())

    @override_settings(DEBUG=True)
    def test_overtime_once(self):
        from . import releves
        from .models import HeuresSup

        call_command("create_demo_users", password="demo-pass-2026", stdout=StringIO())
        call_command("create_demo_sorties", stdout=StringIO())
        call_command("create_demo_maladies", stdout=StringIO())
        call_command("create_demo_heures_sup", stdout=StringIO())
        rows = HeuresSup.objects.select_related("operation")
        self.assertEqual(
            sorted(row.statut for row in rows), ["a_approuver", "soumise", *["validee"] * 5]
        )
        motif = rows.get(operation__statut="a_approuver").operation.motif_approbation
        self.assertEqual(motif, "Au-delà du plafond mensuel : 11 h sur 10 h.")
        ce_mois = timezone.localdate().replace(day=1)
        self.assertTrue(releves.corrections_heures(ce_mois))
        call_command("create_demo_heures_sup", stdout=StringIO())
        self.assertEqual(rows.count(), 7)
