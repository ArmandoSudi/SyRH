"""What the care cost. The criteria A are those of
specs/2026-12-28-medical-consumption/validation.md."""

from datetime import date
from decimal import Decimal
from io import BytesIO
from time import perf_counter

from django.db import models
from openpyxl import load_workbook

from apps.referentiels.test_access import member

from . import consommation, factures, tarifs
from .consommation import SANS_BON, Demande, Groupe
from .models import FactureSoins, LigneFacture, OrigineGrille
from .test_circuit_facture import MOTIF, SANS, Base
from .test_controle import acte

URL = "/api/social/consommation/"
NOVEMBRE = date(2026, 11, 1)
PERIODE = "du=2026-11&au=2026-11"


class ConsommationTests(Base):
    def lire(self, groupe=Groupe.AGENT, du=NOVEMBRE, au=NOVEMBRE, **autres):
        return consommation.consommation(Demande(groupe, du, au, **autres))

    def rangs(self, *args, devise="USD", **kwargs):
        return [(r.nom, r.montants[devise]) for r in self.lire(*args, **kwargs).rangs]

    def test_once_validated(self):  # A1, A2
        facture = self.recue({"prix_unitaire": Decimal(25), "montant": Decimal(25)})
        self.assertEqual(self.rangs(), [])
        facture = factures.soumettre(facture, self.social)
        self.assertEqual(self.rangs(), [])
        self.valider(facture)
        self.assertEqual([m for _, m in self.rangs()], [20])
        autres = {"du": date(2026, 9, 1), "au": date(2026, 10, 1)}
        self.assertEqual(self.rangs(**autres), [])
        self.assertEqual(len(self.rangs(du=date(2026, 9, 1))), 1)
        self.assertEqual(len(self.rangs(au=date(2027, 1, 1))), 1)

    def famille(self):
        """An agent, their child and somebody else, in two months, two providers and currencies."""
        enfant = self.enfant(self.agent, date(2015, 3, 3), prenom="Aline")
        chez_lui = self.emettre(self.agent, enfant)
        autre = self.emettre(self.engager("Ngoy"))
        self.valider(self.soumise(
            {}, {"numero_bon": chez_lui.numero, "patient": chez_lui.beneficiaire_nom},
            {"numero_bon": autre.numero, "patient": autre.beneficiaire_nom}, numero="A",
        ))  # fmt: skip
        tarifs.creer(self.php, date(2026, 1, 1), OrigineGrille.VIDE, None,
                     [acte("P1", "5000", "CDF")])  # fmt: skip
        chez = self.emettre(self.agent, chez=self.php)
        self.valider(self.soumise(
            {"numero_bon": chez.numero, "code": "P1", "prix_unitaire": 5000,
             "montant": Decimal(5000)},
            numero="B", prestataire=self.php, devise="CDF", mois=date(2026, 12, 1),
        ))  # fmt: skip

    def test_four_readings(self):  # A3, A4
        self.famille()
        for groupe in Groupe:
            lue = self.lire(groupe, au=date(2026, 12, 1))
            with self.subTest(groupe):
                self.assertEqual(lue.totaux, {"USD": 60, "CDF": 5000})
                for devise in ("USD", "CDF"):
                    somme = sum(r.montants[devise] for r in lue.rangs)
                    self.assertEqual(somme, lue.totaux[devise])
                self.assertEqual(sum(r.actes for r in lue.rangs), 4)
        lue = self.lire(au=date(2026, 12, 1))
        self.assertEqual([(len(r.bons), r.montants["USD"]) for r in lue.rangs], [(3, 40), (1, 20)])
        famille = self.lire(Groupe.BENEFICIAIRE, au=date(2026, 12, 1), agent=self.agent.pk)
        self.assertEqual(famille.totaux, {"USD": 40, "CDF": 5000})
        self.assertEqual(len(famille.rangs), 2)
        php = self.lire(Groupe.MOIS, au=date(2026, 12, 1), prestataire=self.php.pk)
        self.assertEqual([(r.cle, r.montants["CDF"]) for r in php.rangs], [("2026-12", 5000)])

    def test_no_voucher(self):  # A5
        facture = self.recue(SANS, {"patient": "Quelqu'un d'autre"}, {})
        for ligne in facture.lignes.all():
            factures.decider_ligne(ligne, Decimal(20), MOTIF, self.social)
        self.valider(factures.soumettre(facture, self.social))
        self.assertEqual([m for _, m in self.rangs()], [20, 40])
        self.assertEqual(self.rangs()[-1][0], SANS_BON)
        self.assertEqual([m for _, m in self.rangs(Groupe.PRESTATAIRE)], [60])
        self.assertEqual(self.lire(agent=self.agent.pk).totaux["USD"], 20)

    def test_a_total_below_its_lines(self):  # A6
        lignes = ({}, {"date_soins": date(2026, 3, 21)})
        facture = self.valider(self.soumise(*lignes, total_annonce=Decimal(30)))
        self.assertEqual(facture.a_payer, 30)
        lue = self.lire()
        self.assertEqual((lue.rangs[0].montants["USD"], lue.reductions["USD"], lue.totaux["USD"]),
                         (40, 10, 30))  # fmt: skip
        for groupe in (Groupe.PRESTATAIRE, Groupe.MOIS):
            self.assertEqual([m for _, m in self.rangs(groupe)], [30])

    def test_the_file(self):  # A7
        self.famille()
        reponse = self.api().get(f"{URL}excel/?groupe=beneficiaire&du=2026-11&au=2026-12")
        self.assertIn("consommation-beneficiaire-2026-11-2026-12.xlsx",
                      reponse["Content-Disposition"])  # fmt: skip
        wb = load_workbook(BytesIO(b"".join(reponse) if reponse.streaming else reponse.content))
        rangs = list(wb["Consommation"].iter_rows(min_row=2, values_only=True))
        self.assertEqual((len(rangs), rangs[-1][0], rangs[-1][4:]), (4, "Total", (60, 5000)))
        actes = list(wb["Actes"].iter_rows(min_row=2, values_only=True))
        self.assertEqual(sum(a[9] for a in actes if a[10] == "USD"), 60)

    def test_on_screen(self):  # A8
        self.valider(self.soumise({}))
        for user, code in ((self.directeur, 200), (member("r", "Rémunération"), 403),
                           (member("a", "Auditeur"), 403)):  # fmt: skip
            for suite in ("", "excel/"):
                lue = self.api(user).get(f"{URL}{suite}?groupe=mois&{PERIODE}")
                self.assertEqual(lue.status_code, code)
        client = self.api()
        lue = client.get(f"{URL}?groupe=agent&{PERIODE}").json()
        self.assertEqual((lue["count"], lue["totaux"]), (1, {"USD": "20.00", "CDF": "0.00"}))
        self.assertEqual((lue["results"][0]["agent"], lue["results"][0]["bons"]),
                         (self.agent.pk, 1))  # fmt: skip
        for faux in ("groupe=x&" + PERIODE, "groupe=mois", "groupe=mois&du=2026-12&au=2026-11"):
            self.assertEqual(client.get(f"{URL}?{faux}").status_code, 400)

    def test_five_thousand_lines(self):  # A9
        facture = self.valider(self.soumise({}))
        modele = LigneFacture.objects.get(facture=facture)
        nouvelles = []
        for rang in range(2, 5001):
            ligne = LigneFacture.objects.get(pk=modele.pk) if rang == 2 else nouvelles[-1]
            champs = {f.attname: getattr(ligne, f.attname) for f in LigneFacture._meta.fields}
            nouvelles.append(LigneFacture(**champs | {"id": None, "rang": rang}))
        models.QuerySet(LigneFacture).bulk_create(nouvelles)
        models.QuerySet(FactureSoins).filter(pk=facture.pk).update(a_payer=100000)
        debut = perf_counter()
        with self.assertNumQueries(3):
            lue = self.lire()
        self.assertEqual((lue.rangs[0].actes, lue.totaux["USD"]), (5000, 100000))
        consommation.classeur(lue)
        self.assertLess(perf_counter() - debut, 2)
