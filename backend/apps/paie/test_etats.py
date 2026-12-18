"""The payroll registers (specs/2026-12-17-registers-and-returns). The expected amounts of the cases
are the hand-worked ones of validation.md, written as they are there and never computed here."""

import io
from decimal import Decimal
from importlib import import_module

from django.apps import apps as django_apps
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from openpyxl import load_workbook
from rest_framework.test import APIClient

from apps.accounts.roles import GROUPS
from apps.agents.models import Affectation

from . import declarations, documents, etats_fichiers, impression
from .etats import Etat
from .models import ORGANISME_INUTILE, CloturePaie, PeriodePaie, RubriquePaie
from .test_decomptes import DecomptesBase
from .test_prestation import DEC, NOV
from .test_rappels import RappelsBase
from .testing import pages

organismes = import_module("apps.paie.migrations.0026_rubriques_organismes")
URL = "/api/paie/etats/"
LECTEURS = {"Rémunération", "Chef de service — Rémunération", "Direction RH"}


class EtatsMixin:
    """November is closed; the staff of the base is in grade A and paid too."""

    def etat(self, code, mois=NOV) -> Etat:
        return documents.dresser(code, PeriodePaie.objects.get(mois=mois))[0]

    def rangs(self, code, genre="ligne", mois=NOV, tableau=0) -> list[list]:
        return [
            [str(v) if isinstance(v, Decimal) else v for v in r.valeurs]
            for r in self.etat(code, mois).tableaux[tableau].rangs
            if r.genre == genre
        ]

    def au_journal(self, agent, mois=NOV) -> list[str]:
        (rang,) = [r for r in self.rangs("journal", mois=mois) if r[0] == agent.matricule]
        return rang[2:]

    def cloture(self, mois=NOV) -> CloturePaie:
        return CloturePaie.objects.get(periode__mois=mois, remplace=False)


class RegistresTests(EtatsMixin, RappelsBase):
    def test_g1_g2_the_journal(self):
        a, b = self.engager(), self.engager(self.eb)
        self.fermer(NOV)
        self.assertEqual(
            self.au_journal(a),
            [26, "780.00", "0.00", "780.00", "39.00", "93.60", "15.60", "148.20", "390.00",
             "1021.80", "101.40"],
        )  # fmt: skip
        self.assertEqual(
            self.au_journal(b),
            [26, "1000.00", "0.00", "1000.00", "50.00", "150.00", "20.00", "220.00", "400.00",
             "1180.00", "130.00"],
        )  # fmt: skip

    def test_b2_the_totals_are_those_of_the_closing(self):
        agent = self.engager(self.eb)
        self.famille(agent)
        self.fermer(NOV)
        self.ouvrir()
        self.engager(debut=DEC)
        self.trois_jours_tardifs(agent)
        self.clore()
        for mois in (NOV, DEC):
            c = self.cloture(mois)
            self.assertTrue(c.nombre_agents)
            (total,) = self.rangs("journal", "total", mois)
            self.assertEqual(total[1], f"Total, {c.nombre_agents} agents")
            self.assertEqual(
                (total[5], total[9], total[11]), (str(c.total_brut), str(c.total_retenues),
                                                  str(c.net)),
            )  # fmt: skip
            livre = [r[-1] for r in self.rangs("livre", "total", mois)]
            self.assertEqual(
                (livre[0], livre[1], livre[3]),
                (str(c.total_brut), str(c.total_retenues), str(c.net)),
            )
            self.assertEqual((livre[2], livre[4]), (total[10], total[12]))
            (net,) = self.rangs("recapitulatif", "total", mois)
            self.assertEqual((net[2], net[5]), (c.nombre_agents, str(c.net)))
            (services,) = self.rangs("recapitulatif", "total", mois, tableau=1)
            self.assertEqual(
                services[1:],
                [c.nombre_agents, str(c.total_brut), total[10], str(c.total_retenues), str(c.net),
                 total[12]],
            )  # fmt: skip
            nets = self.rangs("recapitulatif", "sous_total", mois, tableau=2)
            self.assertEqual(sum(Decimal(r[-1]) for r in nets), c.net)

    def test_b3_the_livre_has_every_line(self):
        agent = self.engager()
        self.fermer(NOV)
        self.ouvrir()
        self.promouvoir(agent)
        self.clore()
        rangs = self.etat("livre", DEC).tableaux[0].rangs
        siens = [r for r in rangs if r.groupe and r.groupe[0] == agent.matricule]
        self.assertIn(f"{agent.matricule} ", siens[0].valeurs[0])
        self.assertIn("GB, échelon 1", siens[0].valeurs[0])
        bulletin = self.bulletin(agent, self.cloture(DEC))
        lues = sorted(str(r.valeurs[-1]) for r in siens if r.genre == "ligne")
        self.assertEqual(lues, sorted(str(li.montant) for li in bulletin.lignes.all()))
        libelles = {r.valeurs[1]: r.valeurs for r in siens[1:]}
        self.assertEqual(
            libelles["Salaire de base"],
            ["Gain", "Salaire de base", "26 j", "38,4615", Decimal("1000.00")],
        )
        rappel = libelles["Rappel, Cotisation CNSS, novembre 2026"]
        self.assertEqual(rappel[3:], ["220,00 × 5\xa0%", Decimal("11.00")])

    def test_b4_the_adjustments_and_the_services(self):
        agent = self.engager()
        Affectation.objects.create(
            agent=agent, unite=self.bcar, fonction=self.f_jur, date_effet=NOV
        )
        self.fermer(NOV)
        self.ouvrir()
        self.promouvoir(agent)
        self.clore()
        (salaire,) = [r for r in self.rangs("recapitulatif", mois=DEC) if r[0] == "SAL-BASE"]
        # The eight of the staff at 780, and the agent at 1 000; 220 for November.
        self.assertEqual(salaire[2:], [9, "7240.00", "220.00", "7460.00"])
        par_service = {r[0]: r[1] for r in self.rangs("recapitulatif", mois=DEC, tableau=1)}
        # The bureaux BCAR and BAUT count for SCAR; the directeur for the DRH.
        self.assertEqual(
            par_service, {self.drh.nom: 1, self.scar.nom: 6, self.srem.nom: 2}
        )  # fmt: skip

    def test_b5_only_the_figures_of_a_closing(self):
        self.engager()
        self.ouvrir(NOV)
        for code in documents.MODELES:
            with self.assertRaisesMessage(ValidationError, impression.PAS_ENCORE):
                self.etat(code)
        cloture = self.soumettre()
        self.assertTrue(self.rangs("journal"))
        self.rejeter(cloture)
        with self.assertRaisesMessage(ValidationError, impression.REJETEE):
            self.etat("journal")
        self.soumettre()
        with connection.cursor() as cursor:
            cursor.execute("UPDATE paie_cloturepaie SET calcul = NULL")
        with self.assertRaisesMessage(ValidationError, impression.SANS_CHIFFRES):
            self.etat("journal")

    def test_b6_provisional_until_approved(self):
        self.engager()
        self.ouvrir(NOV)
        cloture = self.soumettre()
        etat = self.etat("livre")
        self.assertEqual(etats_fichiers.nom(etat, "pdf"), "livre-de-paie-2026-11-provisoire.pdf")
        self.assertIn("novembre 2026 — PROVISOIRE", pages(etats_fichiers.pdf(etat))[0])
        self.approuver(cloture)
        etat = self.etat("livre")
        self.assertEqual(etats_fichiers.nom(etat, "pdf"), "livre-de-paie-2026-11.pdf")
        self.assertNotIn("PROVISOIRE", "".join(pages(etats_fichiers.pdf(etat))))

    def test_b7_a_closed_month_never_changes(self):
        agent = self.engager()
        self.fermer(NOV)
        avant = {code: self.etat(code) for code in documents.MODELES}
        self.bareme("SAL-BASE", DEC, a="900", b="1100")
        self.promouvoir(agent)
        Affectation.objects.create(
            agent=agent, unite=self.baut, fonction=self.f_jur, date_effet=NOV
        )
        self.assertEqual({code: self.etat(code) for code in documents.MODELES}, avant)

    def test_b9_the_files(self):
        agent = self.engager()
        agent.nom = "=Formule"
        agent.save()
        self.fermer(NOV)
        etat = self.etat("journal")
        feuille = load_workbook(io.BytesIO(etats_fichiers.excel(etat))).worksheets[0]
        rangs = list(feuille.iter_rows(min_row=3, values_only=True))  # after the notice
        self.assertEqual(rangs[0][:4], ("Unité", "Matricule", "Agent", "Jours"))
        self.assertEqual(len(rangs), 1 + self.cloture().nombre_agents + 1)  # no subtotal
        (cellule,) = [c for row in feuille.iter_rows() for c in row
                      if str(c.value).startswith("=")]  # fmt: skip
        self.assertEqual(cellule.data_type, "s")
        self.assertEqual(rangs[-1][12], float(self.cloture().net))
        classeur = load_workbook(io.BytesIO(etats_fichiers.excel(self.etat("recapitulatif"))))
        self.assertEqual(
            classeur.sheetnames, ["Par rubrique", "Par service", "Rubriques des services"]
        )
        texte = "\n".join(pages(etats_fichiers.pdf(self.etat("livre"))))
        self.assertIn(agent.matricule, texte)
        self.assertIn("Page 2", texte)
        self.assertIn("(suite)", texte)

    def test_b11_a_fixed_number_of_queries(self):
        nombres = []
        for n, mois in ((2, NOV), (20, DEC)):
            for _ in range(n):
                self.engager(debut=mois)
            self.ouvrir(mois)
            self.clore()
            releve = []
            for code in documents.MODELES:
                with CaptureQueriesContext(connection) as requetes:
                    self.etat(code, mois)
                releve.append(len(requetes))
            nombres.append(releve)
        self.assertEqual(*nombres)


class DeclarationsTests(EtatsMixin, RappelsBase):
    """G1 to G8, the ARPTC's shares having their rates: 13 % for the CNSS, from the base, then 3 %
    and 0.2 %."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.taux("INPP", "3")
        cls.taux("ONEM", "0.2")

    def declare(self, code, agent, mois=NOV) -> list[tuple]:
        """(part, month, base, then the rates and the amounts) of each row of the agent."""
        colonnes = {"cnss": 3, "dgi": 4}.get(code, 2)
        return [
            (r.groupe[0].split(" :")[0], *(str(v) if isinstance(v, Decimal) else v
                                           for v in r.valeurs[colonnes:]))
            for r in self.etat(code, mois).tableaux[0].rangs
            if r.genre == "ligne" and r.valeurs[0] == agent.matricule
        ]  # fmt: skip

    def test_g1_to_g5_two_full_months(self):
        a, b = self.engager(), self.engager(self.eb)
        self.fermer(NOV)
        self.assertEqual(self.au_journal(a)[-2:], ["1021.80", "126.36"])
        self.assertEqual(self.au_journal(b)[-2:], ["1180.00", "162.00"])
        M, m = "Novembre 2026", "novembre 2026"
        for code, agent, attendu in (
            ("cnss", a, ("780.00", "5.00", "39.00", "13.00", "101.40", "140.40")),
            ("cnss", b, ("1000.00", "5.00", "50.00", "13.00", "130.00", "180.00")),
            ("dgi", a, ("780.00", "12.00", "93.60")),
            ("dgi", b, ("1000.00", "15.00", "150.00")),
            ("inpp", a, ("780.00", "3.00", "23.40")),
            ("inpp", b, ("1000.00", "3.00", "30.00")),
            ("onem", a, ("780.00", "0.20", "1.56")),
            ("onem", b, ("1000.00", "0.20", "2.00")),
        ):
            self.assertEqual(self.declare(code, agent), [(M, m, *attendu)], code)
            self.assertEqual(self.etat(code).avis, [])

    def test_g6_a_late_promotion(self):
        agent = self.engager()
        self.fermer(NOV)
        self.ouvrir()
        self.promouvoir(agent)
        self.clore()
        for code, attendu in (
            ("cnss", ("220.00", "5.00", "11.00", "13.00", "28.60", "39.60")),
            ("dgi", ("220.00", None, "56.40")),
            ("inpp", ("220.00", "3.00", "6.60")),
            ("onem", ("220.00", "0.20", "0.44")),
        ):
            mois, rappel = self.declare(code, agent, DEC)
            self.assertEqual(mois[:3], ("Décembre 2026", "décembre 2026", "1000.00"))
            self.assertEqual(rappel, ("Mois antérieurs", "novembre 2026", *attendu), code)
            self.assertEqual(self.etat(code, DEC).avis, [])

    def test_g7_an_affiliation_pending(self):
        agent = self.en_attente(jour=DEC)
        self.fermer(NOV)
        self.assertEqual(
            self.declare("cnss", agent),
            [("Affiliation en cours", "novembre 2026", "780.00", "5.00", "0.00", "13.00",
              "101.40", "101.40")],
        )  # fmt: skip
        numeros = {r[0]: r[2] for r in self.rangs("cnss")}
        self.assertEqual(numeros[agent.matricule], "en cours")
        self.assertEqual(self.declare("inpp", agent)[0][0], "Novembre 2026")
        self.ouvrir()
        self.clore()
        mois, rattrapage = self.declare("cnss", agent, DEC)
        self.assertEqual(mois[-1], "140.40")
        self.assertEqual(
            rattrapage,
            ("Mois antérieurs", "novembre 2026", "780.00", "5.00", "39.00", None, None, "39.00"),
        )
        self.assertEqual(self.etat("cnss", DEC).avis, [declarations.DEJA_COMPTEE])

    def test_b2_the_parts_add_up(self):
        agent = self.engager()
        self.en_attente(jour=DEC)
        self.fermer(NOV)
        self.ouvrir()
        self.promouvoir(agent)
        self.clore()
        for mois in (NOV, DEC):
            du_recap = {r[0]: Decimal(r[5]) for r in self.rangs("recapitulatif", mois=mois)}
            for code, rubriques in (
                ("cnss", ("CNSS", "CNSS-P")), ("dgi", ("IPR",)), ("inpp", ("INPP",)),
                ("onem", ("ONEM",)),
            ):  # fmt: skip
                (total,) = self.rangs(code, "total", mois)
                sous_totaux = self.rangs(code, "sous_total", mois)
                self.assertEqual(sum(Decimal(r[-1]) for r in sous_totaux), Decimal(total[-1]))
                self.assertEqual(Decimal(total[-1]), sum(du_recap.get(r, 0) for r in rubriques))


class SansTauxTests(EtatsMixin, RappelsBase):
    def test_g8_a_rate_not_known(self):
        self.taux("INPP", "3")
        agent = self.engager()
        self.fermer(NOV)
        (rang,) = [r for r in self.rangs("onem") if r[0] == agent.matricule]
        self.assertEqual(rang[3:], ["780.00", None, "à renseigner"])
        (sous_total,) = self.rangs("onem", "sous_total")
        self.assertEqual(
            sous_total[3:], [str(780 * self.cloture().nombre_agents) + ".00", None, "à renseigner"]
        )
        (avis,) = self.etat("onem").avis
        self.assertIn("« Cotisation ONEM »", avis)
        for registre in ("livre", "journal", "recapitulatif"):
            (avis,) = self.etat(registre).avis
            self.assertIn("« Cotisation ONEM » à la clôture du mois", avis)
        self.assertEqual(self.etat("inpp").avis, [])
        # The rate entered since is for the months to come.
        self.taux("ONEM", "0.2", DEC)
        self.assertEqual(self.rangs("onem", "sous_total"), [sous_total])
        excel = load_workbook(io.BytesIO(etats_fichiers.excel(self.etat("onem")))).worksheets[0]
        self.assertIn("« Cotisation ONEM »", excel["A2"].value)

    def test_an_item_declared_to_another_body(self):
        """D8: the return follows « Rubriques », and the pay does not move."""
        agent = self.engager()
        self.fermer(NOV)
        syndicat = RubriquePaie.objects.get(code="SYN")
        syndicat.organisme = "onem"
        syndicat.save()
        (rang,) = [r for r in self.rangs("onem") if r[0] == agent.matricule]
        self.assertEqual(rang[3:], ["780.00", "2.00", "15.60", None, "à renseigner",
                                    "à renseigner"])  # fmt: skip
        RubriquePaie.objects.filter(organisme="onem").update_audited(None, organisme="")
        self.assertEqual(self.etat("onem").avis, [declarations.SANS_RUBRIQUE])


class OrganismeTests(TestCase):
    """B8, P3."""

    def test_who_changes_it(self):
        chemin = f"/api/paie/rubriques/{RubriquePaie.objects.get(code='SYN').pk}/"
        for groupe in GROUPS:
            user = get_user_model().objects.create_user(f"o-{groupe}", password="x")
            user.groups.set(Group.objects.filter(name=groupe))
            client = APIClient()
            client.force_authenticate(user)
            reponse = client.patch(chemin, {"organisme": "dgi"}, format="json")
            attendu = 200 if groupe in LECTEURS - {"Direction RH"} else 403
            self.assertEqual(reponse.status_code, attendu, groupe)
        self.assertEqual(RubriquePaie.objects.get(code="SYN").organisme, "dgi")

    def test_a_deduction_or_an_employer_share_only(self):
        for code in ("SAL-BASE", "LOG"):
            rubrique = RubriquePaie.objects.get(code=code)
            rubrique.organisme = "cnss"
            with self.assertRaises(ValidationError) as refus:
                rubrique.full_clean()
            self.assertEqual(refus.exception.message_dict["organisme"], [ORGANISME_INUTILE])

    def test_the_migration(self):
        lus = dict(RubriquePaie.objects.exclude(organisme="").values_list("code", "organisme"))
        attendu = {"CNSS": "cnss", "CNSS-P": "cnss", "IPR": "dgi", "INPP": "inpp", "ONEM": "onem"}
        self.assertEqual(lus, attendu)
        RubriquePaie.objects.get(code="ONEM").delete()
        inpp = RubriquePaie.objects.get(code="INPP")
        inpp.libelle = "Formation professionnelle"
        inpp.save()
        for _ in range(2):
            organismes.creer(django_apps, None)
            self.assertEqual(RubriquePaie.objects.filter(code="ONEM").count(), 1)
            inpp.refresh_from_db()
            self.assertEqual(inpp.libelle, "Formation professionnelle")


class DecomptesTests(EtatsMixin, DecomptesBase):
    def test_b10_a_settlement_without_a_day(self):
        agent = self.engager()
        self.sortir(agent, NOV.replace(day=10))
        self.fermer(NOV)
        self.ouvrir()
        self.regler(agent)
        self.clore()
        self.assertEqual(
            self.au_journal(agent, DEC),
            [0, "0.00", "360.00", "360.00", "0.00", "0.00", "0.00", "0.00", "0.00", "360.00",
             "0.00"],
        )  # fmt: skip
        titres = [r[0] for r in self.rangs("livre", "titre", DEC) if agent.matricule in r[0]]
        self.assertTrue(titres[0].endswith("0 jour dû — décompte final"))
        for code in ("cnss", "dgi", "inpp", "onem"):
            self.assertNotIn(agent.matricule, [r[0] for r in self.rangs(code, mois=DEC)])


class ApiTests(EtatsMixin, RappelsBase):
    def test_the_list_and_the_documents(self):
        self.engager()
        self.fermer(NOV)
        self.ouvrir()
        client = self.api(self.agent_rem)
        corps = client.get(URL).json()
        self.assertEqual(corps["mois"], [{"mois": "2026-11", "provisoire": False}])
        self.assertEqual([e["code"] for e in corps["etats"]], list(documents.MODELES))
        for code, modele in documents.MODELES.items():
            corps = client.get(f"{URL}{code}/?mois=2026-11").json()
            self.assertEqual((corps["libelle"], corps["provisoire"]), (modele.libelle, False))
            for tableau in corps["tableaux"]:
                for rang in tableau["rangs"]:
                    attendu = 1 if rang["genre"] == "titre" else len(tableau["colonnes"])
                    self.assertEqual(len(rang["valeurs"]), attendu)
            for format_, debut, extension in (("pdf", b"%PDF-", "pdf"), ("excel", b"PK", "xlsx")):
                reponse = client.get(f"{URL}{code}/{format_}/?mois=2026-11")
                self.assertTrue(reponse.content.startswith(debut))
                self.assertIn(
                    f'"{modele.fichier}-2026-11.{extension}"', reponse["Content-Disposition"]
                )
                self.assertEqual(reponse["Cache-Control"], "private, no-store")
        for chemin, statut in (
            ("journal/?mois=2026-12", 400), ("journal/?mois=2031-01", 404), ("journal/", 400),
            ("autre/?mois=2026-11", 404), ("journal/word/?mois=2026-11", 404),
        ):  # fmt: skip
            self.assertEqual(client.get(URL + chemin).status_code, statut, chemin)
        self.assertEqual(client.post(f"{URL}journal/?mois=2026-11").status_code, 405)

    def test_p1_p2_who_reads(self):
        self.fermer(NOV)
        suites = ("", "pdf/", "excel/")
        chemins = [URL]
        chemins += [f"{URL}{c}/{s}?mois=2026-11" for c in documents.MODELES for s in suites]
        for groupe in GROUPS:
            client = self.api(self.compte(groupe))
            for chemin in chemins if groupe in LECTEURS else chemins[:4]:
                attendu = 200 if groupe in LECTEURS else 403
                self.assertEqual(client.get(chemin).status_code, attendu, (groupe, chemin))
        self.assertEqual(self.api().get(chemins[1]).status_code, 401)
