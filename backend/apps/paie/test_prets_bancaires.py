"""The bank loan deductions (specs/2026-12-18-bank-loan-deductions). The expected amounts of
CasTests are the hand-worked ones of validation.md, written as they are there and never computed
here."""

import io
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.db.models import Sum
from django.test.utils import CaptureQueriesContext
from openpyxl import load_workbook

from apps.accounts.roles import GROUPS
from apps.agents import comptes
from apps.audit.models import EntreeAudit
from apps.referentiels.models import Banque, Cle, MotifSortie, Parametre
from apps.validations import services
from apps.validations.models import StatutOperation as S

from . import controle, documents, etats, etats_fichiers, impression, prets
from .models import PRET_FIGE, BulletinPaie, LigneBulletin, PeriodePaie, Pret
from .test_decomptes import D10, DecomptesBase
from .test_periodes import MOTIF, message
from .test_prestation import D2015, DEC, NOV
from .test_prets import FEV, JAN, RAISON
from .testing import pages, rangees

PDF = b"%PDF-1.4\n1 0 obj << >> endobj\ntrailer << >>\n%%EOF\n"


def lettre(contenu=PDF, nom="courrier-banque.pdf"):
    return SimpleUploadedFile(nom, contenu, content_type="application/pdf")


class BancairesBase(DecomptesBase):
    """The agent is paid by B1 and owes B2; B3 lends too."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.b1, cls.b2, cls.b3 = (
            Banque.objects.create(code=code, nom=f"Banque {code}", date_ouverture=D2015)
            for code in ("B1", "B2", "B3")
        )
        Parametre.objects.create(cle=Cle.TAILLE_MAX_PIECE, valeur=1, date_ouverture=D2015)

    def payer_par(self, agent, banque=None, jour=date(2026, 1, 1)):
        compte = comptes.saisir(
            agent, {"banque": banque or self.b1, "numero": f"00100 {agent.pk:07}",
                    "date_effet": jour}, self.agent_rem,
        )  # fmt: skip
        services.valider(compte.operation, self.chef_rem)
        return compte

    def agent_paye(self):
        agent = self.engager()
        self.payer_par(agent)
        return agent

    def saisir_bq(self, agent, montant="1200", nombre=12, mois=DEC, banque="b2",
                  cause="changement_banque", **extra):  # fmt: skip
        banque = getattr(self, banque) if isinstance(banque, str) else banque
        donnees = {"nature": "pret_bancaire", "montant": montant, "nombre_mois": nombre,
                   "premier_mois": mois, "motif": RAISON, "banque": banque,
                   "cause": cause, "reference": "PR-2026-0042", "courrier": lettre()}  # fmt: skip
        return prets.saisir(agent, donnees | extra, self.agent_rem)

    def preter_bq(self, agent, *args, **extra) -> Pret:
        pret = self.saisir_bq(agent, *args, **extra)
        services.valider(pret.operation, self.chef_rem)
        return Pret.objects.get(pk=pret.pk)

    def mort(self, agent, jour=D10):
        return self.deces(agent, jour)


class SaisieTests(BancairesBase):
    """B2 to B4, B9."""

    def test_b3_entered_validated_with_its_letter(self):
        agent = self.agent_paye()
        pret = self.saisir_bq(agent)
        self.assertEqual(pret.operation.statut, S.SOUMISE)
        self.assertEqual(
            (pret.banque, pret.cause, pret.reference),
            (self.b2, "changement_banque", "PR-2026-0042"),
        )
        self.assertEqual((pret.courrier_nom, pret.courrier_type, pret.courrier_taille),
                         ("courrier-banque.pdf", "application/pdf", len(PDF)))  # fmt: skip
        with pret.courrier.open() as ouvert:
            self.assertEqual(ouvert.read(), PDF)
        self.assertFalse(pret.courrier.name.endswith(".pdf"))
        services.valider(pret.operation, self.chef_rem)
        self.assertEqual(str(Pret.objects.get(pk=pret.pk).mensualite), "100.00")

    def test_b2_refused_with_its_reason(self):
        agent = self.agent_paye()
        self.fermer(NOV)
        ferme = Banque.objects.create(
            code="BF", nom="Fermée", date_ouverture=D2015, date_fermeture=date(2026, 1, 1)
        )
        for valeurs, champ, texte in (
            ({"courrier": None}, "courrier", prets.COURRIER_REQUIS),
            ({"courrier": lettre(b"GIF89a")}, "courrier", "Format refusé"),
            ({"courrier": lettre(b"%PDF" + b"x" * 1024 * 1024)}, "courrier", "taille maximale"),
            ({"banque": None}, "banque", prets.BANQUE_REQUISE),
            ({"banque": ferme}, "banque", prets.BANQUE_FERMEE),
            ({"banque": self.b1}, "banque", prets.MEME_BANQUE),
            ({"cause": ""}, "cause", prets.CAUSE_REQUISE),
            ({"cause": "deces"}, "cause", prets.PAS_DECEDE),
            ({"reference": "x" * 51}, "reference", prets.REFERENCE_LONGUE),
            ({"montant": "0"}, "montant", "supérieur à zéro"),
            ({"nombre": 121}, "nombre_mois", "de 1 à 120"),
            ({"mois": NOV}, "premier_mois", "La paie de novembre 2026 est déjà"),
            ({"motif": "court"}, "motif", prets.MOTIF_COURT),
        ):
            with self.subTest(valeurs):
                erreurs = self.refus(lambda v=valeurs: self.saisir_bq(agent, **v))
                self.assertEqual(list(erreurs), [champ])
                self.assertIn(texte, erreurs[champ][0])
        self.assertFalse(Pret.objects.exists())

    def test_d6_a_new_account_waiting_is_enough(self):
        agent = self.engager()
        self.payer_par(agent, self.b2)
        self.assertEqual(self.refus(lambda: self.saisir_bq(agent))["banque"], [prets.MEME_BANQUE])
        comptes.saisir(agent, {"banque": self.b1, "numero": "00200 0000009",
                               "date_effet": DEC}, self.agent_rem)  # fmt: skip
        self.assertEqual(self.saisir_bq(agent).operation.statut, S.SOUMISE)

    def test_d5_after_a_death_no_months(self):
        agent = self.agent_paye()
        self.fermer(NOV)
        self.mort(agent)
        self.assertEqual(self.refus(lambda: self.saisir(agent, mois=JAN)), {
            "agent": [prets.PAS_PAYE]
        })  # fmt: skip
        pret = self.saisir_bq(agent, "500", cause="deces", mois=None, nombre=None)
        self.assertEqual((pret.premier_mois, pret.nombre_mois), (DEC, 1))

    def test_d5_the_death_is_checked_again_at_the_validation(self):
        agent = self.agent_paye()
        sortie = self.mort(agent)
        pret = self.saisir_bq(agent, "500", cause="deces")
        motif = MotifSortie.objects.get(pk=sortie.motif_id)
        motif.deces = False
        motif.save()
        self.assertEqual(
            message(lambda: services.valider(pret.operation, self.chef_rem)), prets.PAS_DECEDE
        )

    def test_b4_frozen_and_its_changes(self):
        agent = self.agent_paye()
        pret = self.preter_bq(agent)
        pret.montant = 10
        with self.assertRaisesMessage(ValidationError, PRET_FIGE):
            pret.save()
        self.changer(pret, "arret")
        self.assertEqual(self.reste(pret), "0.00")

    def test_a_rejected_loan_is_corrected_with_or_without_a_new_letter(self):
        agent = self.agent_paye()
        pret = self.saisir_bq(agent)
        services.rejeter(pret.operation, self.chef_rem, MOTIF)
        donnees = {"nature": "pret_bancaire", "montant": "600", "nombre_mois": 6,
                   "premier_mois": DEC, "motif": RAISON, "banque": self.b3,
                   "cause": "changement_banque"}  # fmt: skip
        pret = prets.corriger(pret, donnees, self.agent_rem)
        self.assertEqual((pret.banque, pret.courrier_nom), (self.b3, "courrier-banque.pdf"))
        services.rejeter(pret.operation, self.chef_rem, MOTIF)
        pret = prets.corriger(pret, donnees | {"courrier": lettre(nom="autre.pdf")}, self.agent_rem)
        self.assertEqual(pret.courrier_nom, "autre.pdf")
        services.rejeter(pret.operation, self.chef_rem, MOTIF)
        pret = prets.corriger(pret, donnees | {"nature": "pret"}, self.agent_rem)
        self.assertEqual((pret.banque, pret.cause, pret.courrier.name), (None, "", ""))

    def test_b9_the_letter_is_not_in_the_audit_log(self):
        agent = self.agent_paye()
        self.saisir_bq(agent)
        entree = EntreeAudit.objects.filter(
            module="paie", objet_libelle__startswith="Prêt bancaire"
        )
        self.assertTrue(entree.exists())
        self.assertNotIn("PDF-1.4", str(list(entree.values())))


class CasTests(BancairesBase):
    """B1: K1 to K11."""

    def suivre(self, agent, pret, *mois):
        """Each month: what is withheld for the bank, what is left, the net pay."""
        obtenus = []
        for m in mois:
            self.ouvrir(m)
            p = self.paie(agent)
            self.assertEqual(p.problemes, [])
            (retenue,) = [r for r in p.prets if r.pret == pret] or [None]
            self.clore()
            obtenus.append(
                (str(retenue.montant) if retenue else None, self.reste(pret), str(p.net))
            )
        return obtenus

    def test_k1_a_change_of_bank(self):
        agent = self.agent_paye()
        pret = self.preter_bq(agent)
        self.assertEqual(self.suivre(agent, pret, DEC), [("100.00", "1100.00", "921.80")])

    def test_k2_after_the_arptc_s_loan(self):
        agent = self.agent_paye()
        pret = self.preter(agent)
        bq = self.preter_bq(agent)
        self.ouvrir()
        p = self.paie(agent)
        self.assertEqual([(r.pret, str(r.montant)) for r in p.prets],
                         [(pret, "100.00"), (bq, "100.00")])  # fmt: skip
        self.assertEqual(str(p.net), "821.80")

    def test_k3_cut_to_the_net_pay(self):
        agent = self.agent_paye()
        pret = self.preter_bq(agent, "3000", 2)
        self.assertEqual(
            self.suivre(agent, pret, DEC, JAN, FEV),
            [("1021.80", "1978.20", "0.00"), ("1021.80", "956.40", "0.00"),
             ("956.40", "0.00", "65.40")],
        )  # fmt: skip

    def test_k4_the_arptc_first(self):
        agent = self.agent_paye()
        self.preter(agent, "2500", 2)
        bq = self.preter_bq(agent)
        self.assertEqual(self.suivre(agent, bq, DEC), [("0.00", "1200.00", "0.00")])

    def test_k5_a_month_suspended(self):
        agent = self.agent_paye()
        pret = self.preter_bq(agent)
        self.changer(pret, "suspension", premier_mois=JAN, nombre_mois=1)
        self.assertEqual(
            [r[:2] for r in self.suivre(agent, pret, DEC, JAN, FEV)],
            [("100.00", "1100.00"), ("0.00", "1100.00"), ("100.00", "1000.00")],
        )

    def test_k6_repaid_to_the_bank(self):
        agent = self.agent_paye()
        pret = self.preter_bq(agent)
        self.suivre(agent, pret, DEC)
        self.rembourser(pret, "1050")
        self.assertEqual(
            [r[:2] for r in self.suivre(agent, pret, JAN, FEV)],
            [("50.00", "0.00"), (None, "0.00")],
        )

    def mourir_avec(self, montant, pret_arptc=None):
        agent = self.agent_paye()
        if pret_arptc:
            self.preter(agent, pret_arptc, 1, mois=NOV)
        self.fermer(NOV)
        self.mort(agent)
        bq = self.preter_bq(agent, montant, cause="deces")
        self.ouvrir()
        self.regler(agent)
        return agent, bq

    def test_k7_a_death(self):
        agent, bq = self.mourir_avec("500")
        p = self.paie(agent)
        self.assertEqual(
            [(r.pret, str(r.montant), r.solde) for r in p.prets], [(bq, "500.00", True)]
        )
        self.assertEqual(str(p.net), "179.20")
        self.clore()
        self.assertEqual(self.reste(bq), "0.00")

    def test_k8_a_death_larger_than_the_pay(self):
        agent, bq = self.mourir_avec("1000")
        p = self.paie(agent)
        self.assertEqual((str(p.net), str(p.reste_du)), ("0.00", "320.80"))
        self.clore()
        self.assertEqual(self.reste(bq), "320.80")

    def test_k9_a_death_after_the_arptc_s_loan(self):
        agent, bq = self.mourir_avec("500", pret_arptc="1321.80")  # 300.00 left after November
        p = self.paie(agent)
        self.assertEqual([str(r.montant) for r in p.prets], ["300.00", "379.20"])
        self.assertEqual((str(p.net), str(p.reste_du)), ("0.00", "120.80"))

    def test_k10_two_banks(self):
        agent = self.agent_paye()
        b2 = self.preter_bq(agent)
        b3 = self.preter_bq(agent, "600", 6, banque=self.b3)
        self.ouvrir()
        p = self.paie(agent)
        self.assertEqual(
            [(r.pret, str(r.montant)) for r in p.prets], [(b2, "100.00"), (b3, "100.00")]
        )
        self.assertEqual(str(p.net), "821.80")

    def test_k11_a_rejected_closing(self):
        agent = self.agent_paye()
        pret = self.preter_bq(agent)
        self.ouvrir()
        cloture = self.soumettre()
        self.assertEqual(self.reste(pret), "1100.00")
        self.rejeter(cloture)
        self.assertEqual(self.reste(pret), "1200.00")
        self.clore()
        self.assertEqual(self.reste(pret), "1100.00")


class ApiTests(BancairesBase):
    """S1 (the loans), P1 to P3, B9, B10."""

    URL = "/api/paie/prets/"

    def envoi(self, agent, **extra):
        return {"agent": agent.pk, "nature": "pret_bancaire", "montant": "1200",
                "nombre_mois": "12", "premier_mois": "2026-12", "motif": RAISON,
                "banque": self.b2.pk, "cause": "changement_banque", "reference": "PR-1",
                "courrier": lettre(), **extra}  # fmt: skip

    def test_entered_as_multipart_and_read(self):
        agent = self.agent_paye()
        client = self.api(self.agent_rem)
        reponse = client.post(self.URL, self.envoi(agent), format="multipart")
        self.assertEqual(reponse.status_code, 201, reponse.content)
        pret = Pret.objects.get(pk=reponse.json()["id"])
        corps = client.get(self.URL).json()
        (ligne,) = corps["prets"]
        self.assertEqual(
            {k: ligne[k] for k in ("nature", "banque", "banque_libelle", "cause", "reference",
                                    "courrier", "mensualite")},
            {"nature": "pret_bancaire", "banque": self.b2.pk, "banque_libelle": "B2 — Banque B2",
             "cause": "changement_banque", "reference": "PR-1", "courrier": "courrier-banque.pdf",
             "mensualite": "100.00"},
        )  # fmt: skip
        self.assertIn({"id": self.b3.pk, "libelle": "B3 — Banque B3"}, corps["banques"])
        self.assertEqual([c["code"] for c in corps["causes"]], ["changement_banque", "deces"])
        fichier = client.get(f"{self.URL}{pret.pk}/courrier/?telechargement=1")
        self.assertEqual((fichier.status_code, fichier.content), (200, PDF))
        self.assertIn("courrier-banque.pdf", fichier["Content-Disposition"])
        # A loan of the ARPTC has no letter.
        autre = self.preter(agent)
        self.assertEqual(client.get(f"{self.URL}{autre.pk}/courrier/").status_code, 404)

    def test_a_refusal_is_keyed_by_field(self):
        agent = self.agent_paye()
        client = self.api(self.agent_rem)
        for extra, champ in (({"courrier": ""}, "courrier"), ({"banque": ""}, "banque"),
                             ({"banque": "99999"}, "banque")):  # fmt: skip
            reponse = client.post(self.URL, self.envoi(agent, **extra), format="multipart")
            self.assertEqual((reponse.status_code, list(reponse.json())), (400, [champ]))

    def test_a_dead_agent_can_be_chosen(self):
        agent = self.agent_paye()
        self.mort(agent, date(2026, 11, 2))
        envoi = self.envoi(agent, cause="deces", premier_mois="", nombre_mois="", montant="500")
        reponse = self.api(self.agent_rem).post(self.URL, envoi, format="multipart")
        self.assertEqual(reponse.status_code, 201, reponse.content)
        choix = next(a for a in self.api(self.agent_rem).get(self.URL).json()["agents"]
                     if a["id"] == agent.pk)  # fmt: skip
        self.assertTrue(choix["decede"])

    def test_p1_p2_who_may_read_the_letter(self):
        agent = self.agent_paye()
        pret = self.preter_bq(agent)
        lisent = {"Rémunération", "Chef de service — Rémunération", "Direction RH"}
        for groupe in GROUPS:
            client = self.api(self.compte(groupe))
            with self.subTest(groupe):
                self.assertEqual(client.get(f"{self.URL}{pret.pk}/courrier/").status_code,
                                 200 if groupe in lisent else 403)  # fmt: skip
                if groupe == "Direction RH":
                    reponse = client.post(self.URL, self.envoi(agent), format="multipart")
                    self.assertEqual(reponse.status_code, 403)
        self.assertEqual(self.api().get(f"{self.URL}{pret.pk}/courrier/").status_code, 401)

    def test_p3_validations_shows_the_bank_to_the_pay_profiles(self):
        agent = self.agent_paye()
        pret = self.saisir_bq(agent)
        URL = f"/api/validations/{pret.operation_id}/"
        vu = self.api(self.chef_rem).get(URL).json()["pret"]
        self.assertEqual(
            (vu["banque_libelle"], vu["cause"], vu["courrier"]),
            ("B2 — Banque B2", "changement_banque", "courrier-banque.pdf"),
        )
        self.assertIsNone(self.api(self.compte("Gestion de carrière")).get(URL).json()["pret"])

    def test_b10_the_queries_do_not_grow(self):
        client = self.api(self.agent_rem)
        agents = [self.agent_paye() for _ in range(20)]
        self.ouvrir()

        def requetes(chemin):
            with CaptureQueriesContext(connection) as contexte:
                self.assertEqual(client.get(chemin).status_code, 200)
            return len(contexte)

        chemins = (self.URL, "/api/paie/calcul/?mois=2026-12")
        for agent in agents[:2]:
            self.preter_bq(agent)
        for chemin in chemins:
            requetes(chemin)
        avant = [requetes(c) for c in chemins]
        for n, agent in enumerate(agents[2:]):
            self.preter_bq(agent, banque=(self.b2, self.b3)[n % 2])
        self.assertEqual([requetes(c) for c in chemins], avant)


class EffetsTests(BancairesBase):
    """B5, B8."""

    def test_b5_a_closed_month_computed_again_ignores_it(self):
        agent = self.agent_paye()
        pret = self.preter_bq(agent, mois=NOV)
        self.ouvrir(NOV)
        self.clore()
        self.ouvrir()
        self.promouvoir(agent)
        p = self.verifier(agent, ["158.20"], "1238.20")
        self.assertNotIn("PRET-BQ", self.montants(p.rappels[0]))
        self.clore()
        self.assertEqual(self.reste(pret), "1000.00")

    def test_b8_the_payslip_and_the_control_report(self):
        agent = self.agent_paye()
        self.fermer(NOV)
        self.preter_bq(agent)
        self.ouvrir()
        rapport = controle.lire(self.periode).rapport
        (ligne,) = [li for li in rapport["agents"] if li["agent"] == agent.pk]
        self.assertEqual(
            [(c["code"], c["detail"], c["anomalie"]) for c in ligne["causes"]],
            [("pret", "Prêt bancaire B2 de 1 200,00 USD : nouvelle retenue, reste 1 100,00 USD",
              False)],
        )  # fmt: skip
        self.clore()
        lignes = rangees(impression.imprimer(self.periode, agent.pk).contenu)
        self.assertTrue(
            any("Retenue pour prêt bancaire" in li and "reste / left 1 100,00" in li
                and li.endswith("100,00") for li in lignes),
            lignes,
        )  # fmt: skip
        self.assertTrue(any("Net à payer" in li and "921,80" in li for li in lignes))


class ReleveTests(BancairesBase):
    """B6, B7, B10 and S1: the statement to each bank."""

    def releve(self, banque=None, mois=DEC):
        etat, banques = documents.dresser("banques", PeriodePaie.objects.get(mois=mois), banque)
        rangs = [
            [str(v) if isinstance(v, Decimal) else v for v in r.valeurs]
            for r in etat.tableaux[0].rangs
        ]
        return etat, [b.code for b in banques], rangs

    def test_b6_one_bank_its_borrowers_provisional_then_final(self):
        ann, ben = self.agent_paye(), self.agent_paye()
        self.preter_bq(ann)
        self.preter_bq(ben, "600", 6, banque=self.b3)
        self.preter(ann)  # the ARPTC's: in no statement
        self.ouvrir()
        cloture = self.soumettre()
        etat, banques, rangs = self.releve()
        self.assertEqual((banques, etat.officiel), (["B2", "B3"], False))
        nom = BulletinPaie.objects.get(cloture=cloture, agent=ann).nom
        self.assertEqual(rangs, [
            [ann.matricule, nom, "PR-2026-0042", "Changement de banque", "100.00",
             "1100.00"],
            ["", "Total à verser, 1 agent", "", "", "100.00", "1100.00"],
        ])  # fmt: skip
        self.assertEqual(etats_fichiers.nom(etat, "pdf"),
                         "retenues-prets-bancaires-b2-2026-12-provisoire.pdf")  # fmt: skip
        _, _, autre = self.releve(self.b3.pk)
        self.assertEqual([r[0] for r in autre[:-1]], [ben.matricule])
        total_bq = LigneBulletin.objects.filter(
            bulletin__cloture=cloture, rubrique__code="PRET-BQ", pret__banque=self.b2
        ).aggregate(Sum("montant"))["montant__sum"]
        self.assertEqual(rangs[-1][4], str(total_bq))
        self.approuver(cloture)
        etat, _, final = self.releve()
        self.assertEqual((etat.officiel, final), (True, rangs))
        with self.assertRaisesMessage(ValidationError, documents.BANQUE_INCONNUE):
            self.releve(self.b1.pk)

    def test_d14_a_month_without_a_bank_loan(self):
        self.agent_paye()
        self.ouvrir()
        self.soumettre()
        etat, banques, rangs = self.releve()
        self.assertEqual((banques, rangs, etat.avis), ([], [], [etats.SANS_RETENUE_BANCAIRE]))

    def test_k7_after_a_death(self):
        agent = self.agent_paye()
        self.fermer(NOV)
        self.mort(agent)
        self.preter_bq(agent, "500", cause="deces")
        self.ouvrir()
        self.regler(agent)
        self.soumettre()
        _, _, rangs = self.releve()
        self.assertEqual(rangs[0][3:], ["Décès", "500.00", "0.00"])

    def test_b7_the_files_give_the_figures(self):
        agent = self.agent_paye()
        self.preter_bq(agent)
        self.ouvrir()
        self.clore()
        etat, _, rangs = self.releve()
        feuille = load_workbook(io.BytesIO(etats_fichiers.excel(etat))).worksheets[0]
        valeurs = [r for r in feuille.iter_rows(values_only=True) if r and r[0] == agent.matricule]
        self.assertEqual(valeurs[0][4:6], (100.0, 1100.0))
        self.assertFalse(any(str(c.value).startswith("=") for row in feuille.iter_rows()
                             for c in row))  # fmt: skip
        texte = "\n".join(pages(etats_fichiers.pdf(etat)))
        self.assertIn("Retenues pour prêts bancaires — décembre 2026", texte)
        self.assertIn("B2 — Banque B2", texte)
        self.assertIn("100,00", texte)

    def test_s1_the_api_and_who_reads(self):
        agent = self.agent_paye()
        self.preter_bq(agent)
        self.preter_bq(agent, "600", 6, banque=self.b3)
        self.ouvrir()
        self.clore()
        client = self.api(self.agent_rem)
        liste = client.get("/api/paie/etats/").json()["etats"]
        self.assertEqual(liste[-1], {"code": "banques", "libelle": "Retenues pour prêts bancaires",
                                     "declaration": False, "par_banque": True})  # fmt: skip
        url = "/api/paie/etats/banques/?mois=2026-12"
        corps = client.get(url).json()
        self.assertEqual([b["libelle"] for b in corps["banques"]],
                         ["B2 — Banque B2", "B3 — Banque B3"])  # fmt: skip
        self.assertEqual(corps["tableaux"][0]["titre"], "B2 — Banque B2, en USD")
        corps = client.get(f"{url}&banque={self.b3.pk}").json()
        self.assertEqual(corps["tableaux"][0]["rangs"][0]["valeurs"][4], "100.00")
        reponse = client.get(f"/api/paie/etats/banques/excel/?mois=2026-12&banque={self.b3.pk}")
        self.assertIn("retenues-prets-bancaires-b3-2026-12.xlsx", reponse["Content-Disposition"])
        for parametre in (self.b1.pk, "x"):
            reponse = client.get(f"{url}&banque={parametre}")
            self.assertEqual((reponse.status_code, list(reponse.json())), (400, ["banque"]))
        lisent = {"Rémunération", "Chef de service — Rémunération", "Direction RH"}
        for groupe in GROUPS:
            with self.subTest(groupe):
                statut = self.api(self.compte(groupe)).get(url).status_code
                self.assertEqual(statut, 200 if groupe in lisent else 403)

    def test_b10_a_fixed_number_of_queries(self):
        agents, nombres = [self.agent_paye() for _ in range(12)], []
        for preteurs, mois in ((agents[:2], DEC), (agents[2:], JAN)):
            for i, agent in enumerate(preteurs):
                banque = Banque.objects.create(
                    code=f"X{mois.month}{i}", nom="Prêteuse", date_ouverture=D2015
                )
                self.preter_bq(agent, banque=banque, mois=mois)
            self.ouvrir(mois)
            self.clore()
            with CaptureQueriesContext(connection) as requetes:
                self.releve(mois=mois)
            nombres.append(len(requetes))
        self.assertEqual(*nombres)
