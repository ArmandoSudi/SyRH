"""The payroll registers (specs/2026-12-17-registers-and-returns). The expected amounts of the cases
are the hand-worked ones of validation.md, written as they are there and never computed here."""

import io
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import connection
from django.test.utils import CaptureQueriesContext
from openpyxl import load_workbook

from apps.accounts.roles import GROUPS
from apps.agents.models import Affectation

from . import etats, etats_fichiers, impression
from .models import CloturePaie, PeriodePaie
from .test_decomptes import DecomptesBase
from .test_prestation import DEC, NOV
from .test_rappels import RappelsBase
from .testing import pages

URL = "/api/paie/etats/"
LECTEURS = {"Rémunération", "Chef de service — Rémunération", "Direction RH"}


class EtatsMixin:
    """November is closed; the staff of the base is in grade A and paid too."""

    def etat(self, code, mois=NOV) -> etats.Etat:
        return etats.dresser(code, PeriodePaie.objects.get(mois=mois))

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
        for code in etats.MODELES:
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
        avant = {code: self.etat(code) for code in etats.MODELES}
        self.bareme("SAL-BASE", DEC, a="900", b="1100")
        self.promouvoir(agent)
        Affectation.objects.create(
            agent=agent, unite=self.baut, fonction=self.f_jur, date_effet=NOV
        )
        self.assertEqual({code: self.etat(code) for code in etats.MODELES}, avant)

    def test_b9_the_files(self):
        agent = self.engager()
        agent.nom = "=Formule"
        agent.save()
        self.fermer(NOV)
        etat = self.etat("journal")
        feuille = load_workbook(io.BytesIO(etats_fichiers.excel(etat))).worksheets[0]
        rangs = list(feuille.iter_rows(min_row=2, values_only=True))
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
            for code in etats.MODELES:
                with CaptureQueriesContext(connection) as requetes:
                    self.etat(code, mois)
                releve.append(len(requetes))
            nombres.append(releve)
        self.assertEqual(*nombres)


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


class ApiTests(EtatsMixin, RappelsBase):
    def test_the_list_and_the_documents(self):
        self.engager()
        self.fermer(NOV)
        self.ouvrir()
        client = self.api(self.agent_rem)
        corps = client.get(URL).json()
        self.assertEqual(corps["mois"], [{"mois": "2026-11", "provisoire": False}])
        self.assertEqual([e["code"] for e in corps["etats"]], list(etats.MODELES))
        for code, modele in etats.MODELES.items():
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
        chemins += [f"{URL}{c}/{s}?mois=2026-11" for c in etats.MODELES for s in suites]
        for groupe in GROUPS:
            client = self.api(self.compte(groupe))
            for chemin in chemins if groupe in LECTEURS else chemins[:4]:
                attendu = 200 if groupe in LECTEURS else 403
                self.assertEqual(client.get(chemin).status_code, attendu, (groupe, chemin))
        self.assertEqual(self.api().get(chemins[1]).status_code, 401)
