"""The figures saved with the closing of a month (payroll run, specs/2026-12-16-payroll-run). The
expected amounts of ChiffresTests are the hand-worked ones of validation.md, written as they are
there and never computed here."""

from collections import defaultdict
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from apps.accounts.roles import GROUPS
from apps.agents.models import Agent, Classement
from apps.audit.models import EntreeAudit
from apps.referentiels.models import Cle, MajorationHeures, Parametre, TypeSanction
from apps.validations import services
from apps.validations.models import Operation

from . import periodes, saisies
from . import test_prestation as cas
from .baremes import enregistrer
from .calcul_views import MOIS_CLOTURE
from .models import (
    RUBRIQUE_PAYEE,
    BulletinPaie,
    CloturePaie,
    LigneBulletin,
    RubriquePaie,
)
from .test_elements import ElementsBase
from .test_periodes import MOTIF, PaieHierarchie, message
from .test_prestation import D2015, DEC, NOV


class BulletinsBase(ElementsBase, PaieHierarchie):
    """A month that can be closed: the staff has a grade and a CNSS number too."""

    PAYE = True

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        for agent in Agent.objects.all():
            Classement.objects.create(agent=agent, echelon=cls.ea, date_effet=D2015)
        cls.periode = periodes.demarrer(periodes.ouvrir(NOV, cls.agent_rem), cls.agent_rem)

    def soumettre(self, periode=None) -> CloturePaie:
        """With the month's statement, which freezes the absences entered before."""
        self.transmettre((periode or self.periode).mois)
        return periodes.soumettre(periode or self.periode, self.agent_rem)

    def rejeter(self, cloture) -> None:
        services.rejeter(cloture.operation, self.chef_rem, MOTIF)

    def approuver(self, cloture) -> None:
        services.valider(cloture.operation, self.chef_rem)
        services.valider(cloture.operation, self.directeur)

    def bulletin(self, agent, cloture=None) -> BulletinPaie:
        choix = {"cloture": cloture} if cloture else {"cloture__remplace": False}
        return BulletinPaie.objects.get(agent=agent, **choix)

    def lignes(self, bulletin) -> list[tuple]:
        return [
            (li.rubrique.code, li.jours, str(li.montant))
            for li in bulletin.lignes.select_related("rubrique")
            if li.nature != "cotisation_patronale"
        ]

    def compte(self, groupe):
        user = get_user_model().objects.create_user(f"b-{groupe}", password="x")
        user.groups.set(Group.objects.filter(name=groupe))
        return user

    def api(self, user=None):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client

    def calcul(self, agent=None, user=None, mois="2026-11") -> dict:
        chemin = f"{agent.pk}/" if agent else ""
        reponse = self.api(user or self.agent_rem).get(f"/api/paie/calcul/{chemin}?mois={mois}")
        self.assertEqual(reponse.status_code, 200, reponse.content)
        return reponse.json()


class ChiffresTests(BulletinsBase):
    """B1: F1 to F8."""

    def verifier(self, agent, lignes, retenues, net) -> BulletinPaie:
        self.soumettre()
        bulletin = self.bulletin(agent)
        self.assertEqual(self.lignes(bulletin), lignes)
        self.assertEqual((str(bulletin.total_retenues), str(bulletin.net)), (retenues, net))
        return bulletin

    def test_f1_a_full_month(self):
        bulletin = self.verifier(
            self.engager(),
            [("SAL-BASE", 26, "780.00"), ("CNSS", None, "39.00"), ("IPR", None, "93.60"),
             ("SYN", None, "15.60"), ("LOG", 26, "260.00"), ("TRA", 26, "130.00")],
            "148.20", "1021.80",
        )  # fmt: skip
        ligne = bulletin.lignes.get(rubrique__code="CNSS")
        self.assertEqual((str(ligne.base), str(ligne.taux)), ("780.00", "5.00"))
        ligne = bulletin.lignes.get(nature="cotisation_patronale")
        self.assertEqual((ligne.rubrique.code, str(ligne.montant)), ("CNSS-P", "101.40"))

    def test_f2_promoted_in_the_month(self):
        agent = self.engager()
        self.classer(agent, self.eb, self.N16)
        bulletin = self.verifier(
            agent,
            [("SAL-BASE", 12, "360.00"), ("SAL-BASE", 14, "538.46"), ("CNSS", None, "44.92"),
             ("IPR", None, "134.77"), ("SYN", None, "17.97"), ("LOG", 12, "120.00"),
             ("LOG", 14, "161.54"), ("TRA", 12, "60.00"), ("TRA", 14, "53.85")],
            "197.66", "1096.19",
        )  # fmt: skip
        self.assertEqual((bulletin.grade_code, bulletin.echelon), ("GB", 1))

    def test_f3_three_unjustified_days(self):
        agent = self.engager()
        self.trois_jours(agent)
        self.verifier(
            agent,
            [("SAL-BASE", 26, "780.00"), ("ABS", 3, "105.00"), ("CNSS", None, "34.50"),
             ("IPR", None, "82.80"), ("SYN", None, "13.80"), ("LOG", 26, "260.00"),
             ("TRA", 26, "130.00")],
            "236.10", "933.90",
        )  # fmt: skip

    def test_f4_five_days_of_sickness(self):
        agent = self.engager()
        self.absent(agent, date(2026, 11, 9), date(2026, 11, 13), self.maladie)
        bulletin = self.verifier(
            agent,
            [("SAL-BASE", 26, "780.00"), ("CNSS", None, "39.00"), ("IPR", None, "93.60"),
             ("SYN", None, "15.60"), ("LOG", 26, "260.00"), ("TRA", 21, "105.00")],
            "148.20", "996.80",
        )  # fmt: skip
        self.assertEqual(str(bulletin.avantages), "365.00")

    def test_f5_the_affiliation_pending(self):
        bulletin = self.verifier(
            self.engager(affilie=False),
            [("SAL-BASE", 26, "780.00"), ("CNSS", None, "0.00"), ("IPR", None, "93.60"),
             ("SYN", None, "15.60"), ("LOG", 26, "260.00"), ("TRA", 26, "130.00")],
            "109.20", "1060.80",
        )  # fmt: skip
        ligne = bulletin.lignes.get(rubrique__code="CNSS")
        self.assertEqual(
            (ligne.en_attente, str(ligne.base), str(ligne.taux)), (True, "780.00", "5.00")
        )

    def test_f6_f7_f8_what_changes_after_the_submission(self):
        agent = self.engager()
        premiere = self.soumettre()
        self.bareme("SAL-BASE", NOV, a="900", b="1000")
        agent.nom = "Nouveau"
        agent.save()
        self.enfant(agent)

        def fige():
            bulletin = self.bulletin(agent, premiere)
            self.assertEqual(
                (bulletin.nom, bulletin.enfants, str(bulletin.net)), ("Paye", 0, "1021.80")
            )

        fige()
        self.assertEqual(self.calcul(agent)["net"], "1021.80")
        services.valider(premiere.operation, self.chef_rem)
        fige()
        services.rejeter(premiere.operation, self.directeur, MOTIF)  # F7
        corps = self.calcul(agent)
        self.assertEqual(
            (corps["salaire_base"], corps["agent_nom"], corps["famille"]["enfants"]),
            ("900.00", "Nouveau", 1),
        )
        deuxieme = self.soumettre()  # F8
        bulletin = self.bulletin(agent, deuxieme)
        self.assertEqual((bulletin.nom, bulletin.enfants), ("Nouveau", 1))
        self.assertEqual(str(bulletin.lignes.first().montant), "900.00")
        fige()
        self.approuver(deuxieme)
        self.assertEqual(self.calcul(agent)["salaire_base"], "900.00")

    def test_who_the_agent_was(self):
        self.soumettre()
        bulletin = self.bulletin(self.attache.agent)
        self.assertEqual(
            (bulletin.matricule, bulletin.date_engagement, bulletin.annees, bulletin.fonction,
             bulletin.unite, bulletin.unite_nom, bulletin.grade, bulletin.numero_cnss),
            (self.attache.agent.matricule, D2015, 11, "Fonction ATB", self.bcar, "Unité BCAR",
             self.a, ""),
        )  # fmt: skip


class SoumissionTests(BulletinsBase):
    def test_an_agent_to_complete_stops_it(self):
        """B3."""
        sans = [self.agent("Sans") for _ in range(6)]
        for agent in sans:
            cas.Contrat.objects.create(agent=agent, type_contrat=self.cdi, date_debut=D2015)
        self.engager()
        refus = message(self.soumettre)
        self.assertIn("6 agents à compléter avant la clôture", refus)
        for agent in sans[:5]:
            self.assertIn(agent.matricule, refus)
        self.assertNotIn(sans[5].matricule, refus)
        for modele in (CloturePaie, BulletinPaie, LigneBulletin):
            self.assertFalse(modele.objects.exists())
        self.assertFalse(Operation.objects.filter(type_operation="cloture_paie").exists())
        for agent in sans[1:]:
            self.classer(agent, self.ea, D2015)
        self.assertIn("1 agent à compléter", message(self.soumettre))
        self.classer(sans[0], self.ea, D2015)
        self.soumettre()

    def test_what_does_not_stop_it(self):
        """B4."""
        self.item("PSR", "taux_base", "cotisation_patronale", base="salaire_base")
        parti = self.engager()
        prime = self.item("PRX", "montant_saisi")
        saisies.enregistrer(
            self.periode, prime, [parti], {"montant": "50", "motif": "Décision"}, self.agent_rem
        )
        self.sortir(parti, date(2026, 10, 20))
        self.soumettre()
        corps = self.calcul()
        self.assertEqual([s["agent"] for s in corps["saisies_sans_service"]], [parti.pk])
        self.assertFalse(BulletinPaie.objects.filter(agent=parti).exists())
        self.assertFalse(LigneBulletin.objects.filter(rubrique__code="PSR").exists())

    def test_the_lines_add_up_over_every_mix(self):
        """B5."""
        for tranche, taux in (("jour", 30), ("nuit", 60), ("repos", 100), ("ferie", 100)):
            MajorationHeures.objects.create(tranche=tranche, taux=taux, date_ouverture=D2015)
        self.bareme("INT", a="130", b="200")
        self.bareme("SCO", a="120", b="200")
        Parametre.objects.filter(cle=Cle.ENFANTS_MAX)._raw_delete("default")
        Parametre.objects.create(cle=Cle.ENFANTS_MAX, valeur=6, date_ouverture=D2015)
        self.type_sanction = TypeSanction.objects.create(
            code="TRET", nom="Retenue sur traitement", type_document=self.dec, retenue=True,
            date_ouverture=D2015,
        )  # fmt: skip
        self.par_grade()
        self.au_taux("PRB", "10", base="brut")
        self.au_taux("AVX", "3", nature="avantage_legal")
        self.au_taux("RTX", "1.5", base="brut", nature="retenue")
        prime = self.item("PRX", "montant_saisi")
        jours = self.item("JRS", "quantite_taux", nature="retenue")
        periodes.verser_scolarite(self.periode, self.agent_rem)
        agents = [
            self.engager(debut=date(2019, 11, 10)),
            self.engager(self.eb),
            self.engager(debut=date(2026, 11, 12)),
            self.engager(affilie=False, fin=date(2026, 11, 20)),
        ]
        for agent in agents:
            self.classer(agent, self.eb if agent != agents[1] else self.ea, self.N16)
            self.famille(agent)
            cas.CarriereTests.sanction(self, agent, 20, effet=date(2026, 11, 14))
        cas.CarriereTests.interim(self, agents[0], debut=date(2026, 11, 13))
        self.heures(agents[0], date(2026, 11, 5), 17, (20, 15))
        self.heures(agents[1], date(2026, 11, 17), 18, 23)
        self.absent(agents[0], date(2026, 11, 13), date(2026, 11, 17))
        self.absent(agents[1], date(2026, 11, 9), date(2026, 11, 11), self.maladie)
        self.absent(agents[1], date(2026, 11, 24))
        saisies.enregistrer(
            self.periode, prime, agents, {"montant": "33.33", "motif": "Prime"}, self.agent_rem
        )
        saisies.enregistrer(
            self.periode, jours, agents,
            {"quantite": "1.5", "taux_unitaire": "3.35", "motif": "Retenue"}, self.agent_rem,
        )  # fmt: skip
        self.transmettre(NOV)
        avant = self.calcul()
        self.assertEqual(avant["problemes"], 0, [a["problemes"] for a in avant["agents"]])
        details = {a.pk: self.calcul(a) for a in agents}
        cloture = self.soumettre()
        lus = {li["agent"]: li for li in avant["agents"]}
        tous = cloture.bulletins.prefetch_related("lignes")
        self.assertEqual(len(tous), len(lus))
        for bulletin in tous:
            sommes = defaultdict(Decimal)
            for ligne in bulletin.lignes.all():
                sommes[ligne.nature] += ligne.montant
            self.assertEqual(
                (sommes["gain"], sommes["avantage_legal"], sommes["retenue"]),
                (bulletin.total_brut, bulletin.avantages, bulletin.total_retenues),
            )
            lu = lus[bulletin.agent_id]
            self.assertEqual(
                (lu["total_brut"], lu["total_retenues"], lu["net"]),
                tuple(map(str, (bulletin.total_brut, bulletin.total_retenues, bulletin.net))),
            )
        codes = set(LigneBulletin.objects.values_list("rubrique__code", flat=True))
        for code in ("SAL-BASE", "ANC", "INT", "SCO", "FON", "PRB", "PRX", "JRS", "AVX", "RTX"):
            self.assertIn(code, codes)
        roles = set(LigneBulletin.objects.values_list("rubrique__role", flat=True))
        for role in ("heures_sup", "absence", "decision", "allocations_familiales"):
            self.assertIn(role, roles)
        # S2: read again as it was.
        apres = self.calcul()
        for corps in (avant, apres):
            corps.pop("enregistre")
        self.assertEqual(apres, avant)
        self.assertEqual({a.pk: self.calcul(a) for a in agents}, details)

    def test_never_changed(self):
        """B6."""
        agent = self.engager()
        self.soumettre()
        bulletin = self.bulletin(agent)
        for objet in (bulletin, bulletin.lignes.first()):
            for faire in (objet.save, objet.delete):
                with self.assertRaises(PermissionError):
                    faire()
        faux = BulletinPaie.objects.get(pk=bulletin.pk)
        faux.pk, faux.agent, faux.net = None, self.agent("Faux"), Decimal("1.00")
        with self.assertRaises(IntegrityError), transaction.atomic():
            BulletinPaie.objects.bulk_create([faux])

    def test_a_closing_without_figures(self):
        """B7, D5: submitted before the phase, as the migration leaves it."""
        cloture = self.soumettre()
        with connection.cursor() as cursor:
            cursor.execute("UPDATE paie_cloturepaie SET calcul = NULL WHERE id = %s", [cloture.pk])
        operation = Operation.objects.get(pk=cloture.operation_id)
        self.assertIsNone(self.calcul()["enregistre"])  # live
        refus = message(lambda: services.valider(operation, self.chef_rem))
        self.assertEqual(refus, periodes.SANS_CHIFFRES)
        services.rejeter(operation, self.chef_rem, MOTIF)
        self.approuver(self.soumettre())
        self.assertEqual(self.calcul()["enregistre"]["statut"], "validee")

    def test_one_audit_entry(self):
        """B11."""
        self.engager()
        avant = EntreeAudit.objects.filter(module="paie").count()
        cloture = self.soumettre()
        entrees = EntreeAudit.objects.filter(module="paie")
        self.assertEqual(entrees.count(), avant + 1)
        valeurs = {c["champ"]: c["apres"] for c in entrees.latest("pk").changements}
        self.assertEqual(valeurs["nombre_agents"], Agent.objects.count())
        self.assertEqual(valeurs["net"], str(cloture.net))
        self.assertNotIn("calcul", valeurs)

    def test_the_same_number_of_queries(self):
        """B12."""

        def compter(faire):
            with CaptureQueriesContext(connection) as requetes:
                faire()
            return len(requetes)

        def mesurer():
            self.calcul()
            direct = compter(self.calcul)
            clotures = []
            soumission = compter(lambda: clotures.append(self.soumettre()))
            enregistre = compter(self.calcul)
            self.rejeter(clotures[0])
            return direct, soumission, enregistre

        self.famille(self.engager())
        mesurer()  # a first rejection: the next submissions all replace one
        peu = mesurer()
        for _ in range(18):
            self.famille(self.engager())
        self.assertEqual(mesurer(), peu)


class VerrouTests(BulletinsBase):
    def test_a_used_scale_version(self):
        """B8."""
        item = RubriquePaie.objects.get(code="SAL-BASE")
        version = item.baremes.get()

        def corriger(bareme=version, a="800"):
            montants = [
                {"grade": self.a.pk, "montant": a}, {"grade": self.b.pk, "montant": "1000"},
            ]  # fmt: skip
            enregistrer(item, {"date_effet": bareme.date_effet, "montants": montants}, None, bareme)

        corriger()
        cloture = self.soumettre()
        refus = message(corriger)
        self.assertIn("La paie de novembre 2026 utilise cette version", refus)
        reponse = self.api(self.agent_rem).get(f"/api/paie/baremes/?rubrique={item.pk}").json()
        self.assertEqual(reponse[0]["correction_refusee"], refus)
        self.rejeter(cloture)
        corriger()
        self.approuver(self.soumettre())
        with self.assertRaises(ValidationError):
            corriger()
        # A new version, even within the closed month (D14); the next month's is corrected.
        self.bareme("SAL-BASE", self.N16, a="850", b="1000")
        decembre = self.bareme("SAL-BASE", DEC, a="850", b="1000")
        corriger(decembre, "860")

    def test_a_used_item(self):
        """B9."""
        prime = self.au_taux("PRB", "10")
        cloture = self.soumettre()

        def changer(**champs):
            item = RubriquePaie.objects.get(pk=prime.pk)
            for champ, valeur in champs.items():
                setattr(item, champ, valeur)
            item.save()

        self.assertEqual(
            message(lambda: changer(nature="retenue")), RUBRIQUE_PAYEE.format(regle="sa nature")
        )
        self.assertEqual(
            message(lambda: changer(base="brut")), RUBRIQUE_PAYEE.format(regle="sa base")
        )
        changer(libelle="Autre libellé", ordre=77, date_fermeture=DEC)
        self.assertEqual(LigneBulletin.objects.filter(libelle="Rubrique PRB").count(),
                         cloture.nombre_agents)  # fmt: skip
        self.rejeter(cloture)
        changer(nature="retenue")


class LectureTests(BulletinsBase):
    def test_simulation_or_saved(self):
        """D21, D23."""
        self.engager()
        self.assertIsNone(self.calcul()["enregistre"])
        url = f"/api/paie/periodes/{self.periode.pk}/"
        lire = self.api(self.directeur)
        self.assertIsNone(lire.get(url).json()["chiffres"])
        cloture = self.soumettre()
        corps = self.calcul()
        self.assertEqual((corps["etat"], corps["enregistre"]["statut"]), ("en_cours", "soumise"))
        self.assertEqual(
            lire.get(url).json()["chiffres"],
            {"agents": cloture.nombre_agents, "total_brut": corps["total"]["total_brut"],
             "total_retenues": corps["total"]["total_retenues"], "net": corps["total"]["net"]},
        )  # fmt: skip
        self.rejeter(cloture)
        self.assertIsNone(lire.get(url).json()["chiffres"])
        self.assertIsNone(self.calcul()["enregistre"])
        self.approuver(self.soumettre())
        corps = self.calcul()
        self.assertEqual((corps["etat"], corps["enregistre"]["statut"]), ("cloturee", "validee"))
        inconnu = self.api(self.agent_rem).get("/api/paie/calcul/999999/?mois=2026-11")
        self.assertEqual(inconnu.status_code, 404)

    def test_a_month_closed_without_figures(self):
        cloture = self.soumettre()
        self.approuver(cloture)
        with connection.cursor() as cursor:
            cursor.execute("UPDATE paie_cloturepaie SET calcul = NULL")
        reponse = self.api(self.agent_rem).get("/api/paie/calcul/?mois=2026-11")
        self.assertEqual((reponse.status_code, reponse.json()), (400, {"mois": [MOIS_CLOTURE]}))

    def test_who_reads_a_saved_month(self):
        """P1, P2, P4."""
        agent = self.engager()
        self.soumettre()
        lecteurs = {"Rémunération", "Chef de service — Rémunération", "Direction RH"}
        for groupe in GROUPS:
            client = self.api(self.compte(groupe))
            for chemin in ("", f"{agent.pk}/"):
                reponse = client.get(f"/api/paie/calcul/{chemin}?mois=2026-11")
                attendu = 200 if groupe in lecteurs else 403
                self.assertEqual(reponse.status_code, attendu, (groupe, chemin))
        self.assertEqual(self.api().get("/api/paie/calcul/?mois=2026-11").status_code, 401)
        with CaptureQueriesContext(connection) as requetes:
            self.calcul()
        self.assertFalse([q for q in requetes if not q["sql"].lstrip().startswith("SELECT")])

    def test_the_operation_shows_no_amount(self):
        """S4."""
        cloture = self.soumettre()
        corps = self.api(self.chef_rem).get(f"/api/validations/{cloture.operation_id}/")
        for secret in (str(cloture.net), "total_brut", "net", "calcul"):
            self.assertNotIn(f'"{secret}"', corps.content.decode())
