"""The parallel run and the official figures (parallel run D1 to D9; validation K4, A1 to A6)."""

from decimal import Decimal
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from openpyxl import Workbook, load_workbook

from apps.agents.models import Coordonnees
from apps.audit.models import EntreeAudit

from . import documents, double_bascule, double_fichier, double_paie, envois, impression, virements
from .double_exemple import exemple
from .models import DoublePaie, ExplicationDouble, PaieOfficielle, PeriodePaie
from .test_bulletins import BulletinsBase
from .test_periodes import DEC, NOV, message
from .testing import pages

URL = "/api/paie/double/"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class DoubleBase(BulletinsBase):
    """The run starts in November; SyRH pays A and B, 1 021.80 each, and the fixture's staff."""

    DEBUT = NOV

    def setUp(self):
        super().setUp()
        self.a, self.b = self.engager(), self.engager()
        if self.DEBUT:
            self.double = double_paie.demarrer(self.DEBUT, self.agent_rem)

    def lire(self, mois=NOV) -> PeriodePaie:
        return PeriodePaie.objects.get(mois=mois)

    def importer(self, changements=None, mois=NOV, **options) -> PaieOfficielle:
        periode = self.lire(mois)
        return double_paie.importer(
            periode, exemple(periode, changements, **options), self.agent_rem
        )

    def poster(self, contenu, user=None, mois="2026-11"):
        fichier = SimpleUploadedFile("officiel.xlsx", contenu, content_type=XLSX)
        return self.api(user or self.agent_rem).post(f"{URL}{mois}/import/", {"fichier": fichier})

    def ouvrir(self, contenu) -> Workbook:
        return load_workbook(BytesIO(contenu))


def octets(wb) -> bytes:
    sortie = BytesIO()
    wb.save(sortie)
    return sortie.getvalue()


class DebutTests(DoubleBase):
    DEBUT = None

    def test_a2_un_mois_non_cloture_une_seule_fois(self):
        api = self.api(self.agent_rem)
        self.assertEqual(api.get(URL).json(), {"double": None, "mois_possibles": ["2026-11"]})
        self.assertIn("Ouvrez d'abord", message(lambda: double_paie.demarrer(DEC, self.agent_rem)))
        cloture = self.soumettre()
        self.assertIn("en cours de validation", self.refus_debut())
        self.approuver(cloture)
        self.assertIn("est clôturée", self.refus_debut())
        self.demarrer(DEC)
        reponse = api.post(URL, {"mois": "2026-12"})
        self.assertEqual(reponse.status_code, 201, reponse.content)
        corps = reponse.json()
        self.assertEqual(corps["double"]["premier_mois"], "2026-12")
        self.assertTrue(corps["double"]["annulable"])
        self.assertEqual([m["mois"] for m in corps["mois"]], ["2026-12"])
        self.assertEqual(api.post(URL, {"mois": "2026-12"}).status_code, 400)
        self.assertEqual(DoublePaie.objects.count(), 1)

    def refus_debut(self) -> str:
        return message(lambda: double_paie.demarrer(NOV, self.agent_rem))

    def test_a1_sans_double_paie(self):
        self.approuver(self.soumettre())
        periode = self.lire()
        self.assertEqual(double_paie.refus_de_payer(NOV), "")
        self.assertEqual(virements.empechement(periode), "")
        fichier = impression.imprimer(periode, self.a.pk)
        self.assertNotIn("double", fichier.nom)
        self.assertNotIn("DOUBLE PAIE", pages(fichier.contenu)[0])
        self.assertNotIn(double_paie.AVIS_DECLARATIONS, documents.dresser("livre", periode)[0].avis)


class AnnulationTests(DoubleBase):
    def test_a2_avant_la_premiere_cloture(self):
        self.importer()
        ExplicationDouble.objects.create(
            periode=self.lire(), agent=self.a, poste="CNSS", cause="arrondi",
            motif="Arrondi du mois", syrh="39.00", officiel="39.01",
        )  # fmt: skip
        reponse = self.api(self.agent_rem).delete(URL)
        self.assertEqual(reponse.status_code, 200, reponse.content)
        self.assertIsNone(reponse.json()["double"])
        for modele in (DoublePaie, PaieOfficielle, ExplicationDouble):
            self.assertFalse(modele.objects.exists())
        double_paie.demarrer(NOV, self.agent_rem)  # it can start again

    def test_a2_plus_apres(self):
        self.approuver(self.soumettre())
        self.assertIn(
            "ne peut plus être annulée", message(lambda: double_paie.annuler(self.agent_rem))
        )
        self.assertFalse(self.api(self.agent_rem).get(URL).json()["double"]["annulable"])

    def test_a13_le_journal(self):
        """A13: the start, an import without its figures, the cancellation."""
        self.importer()
        double_paie.annuler(self.agent_rem)
        entrees = (
            EntreeAudit.objects.filter(table__model__in=("doublepaie", "paieofficielle"))
            .select_related("table")
            .order_by("pk")
        )
        self.assertEqual(
            [(e.table.model, e.action) for e in entrees],
            [("doublepaie", "creation"), ("paieofficielle", "creation"),
             ("paieofficielle", "suppression"), ("doublepaie", "suppression")],
        )  # fmt: skip
        self.assertNotIn("donnees", str([e.__dict__ for e in entrees]))


class PasPayeParSyrhTests(DoubleBase):
    def setUp(self):
        super().setUp()
        self.approuver(self.soumettre())

    def test_a3_ni_virement_ni_courriel(self):
        periode = self.lire()
        self.assertIn("c'est la paie officielle qui paie", virements.empechement(periode))
        Coordonnees.objects.create(
            agent=self.a, adresse="Av. 1", ville="Kinshasa", telephone="0810000000",
            courriel="a@arptc.example",
        )  # fmt: skip
        self.assertIn(
            "c'est la paie officielle qui paie",
            message(lambda: envois.lancer(periode, self.agent_rem)),
        )

    def test_a4_la_mention_et_l_avis(self):
        periode = self.lire()
        fichier = impression.imprimer(periode, self.a.pk)
        self.assertIn("NE PAS REMETTRE", " ".join(pages(fichier.contenu)[0].split()))
        self.assertTrue(fichier.nom.endswith("-double-paie.pdf"), fichier.nom)
        for code in ("livre", "cnss"):
            etat, _ = documents.dresser(code, periode)
            self.assertEqual(etat.avis[0], double_paie.AVIS_DECLARATIONS)

    def test_le_mois_le_dit(self):
        corps = self.api(self.agent_rem).get("/api/paie/periodes/").json()
        lignes = corps["results"] if isinstance(corps, dict) else corps
        self.assertEqual([p["en_double"] for p in lignes], [True])


class ModeleTests(DoubleBase):
    def test_a5_agents_et_rubriques_sans_montant(self):
        reponse = self.api(self.agent_rem).get(f"{URL}2026-11/modele/")
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("paie-officielle-2026-11.xlsx", reponse["Content-Disposition"])
        ws = self.ouvrir(reponse.content).worksheets[0]
        self.assertEqual(ws.title, "Paie 2026-11")
        entetes = [c.value for c in ws[1]]
        self.assertEqual(entetes[:2], ["Matricule", "Agent"])
        self.assertEqual(entetes[-3:], ["Autres gains", "Autres retenues", "Net à payer"])
        codes = {e.split("[")[-1].rstrip("]") for e in entetes[2:-3]}
        self.assertLessEqual({"SAL-BASE", "CNSS", "IPR", "SYN", "LOG", "TRA"}, codes)
        self.assertNotIn("CNSS-P", codes)
        matricules = [ligne[0] for ligne in ws.iter_rows(min_row=2, values_only=True)]
        self.assertIn(self.a.matricule, matricules)
        for ligne in ws.iter_rows(min_row=2, min_col=3, values_only=True):
            self.assertFalse(any(v is not None for v in ligne))

    def test_un_mois_hors_de_la_double_paie(self):
        double_paie.annuler(self.agent_rem)
        self.assertEqual(self.api(self.agent_rem).get(f"{URL}2026-11/modele/").status_code, 400)
        self.assertEqual(self.api(self.agent_rem).get(f"{URL}2027-01/modele/").status_code, 404)


class LectureTests(DoubleBase):
    def remplir(self, *cellules, **options) -> bytes:
        """The right file, with cells written over: (matricule, title or code, value)."""
        wb = self.ouvrir(exemple(self.lire(), **options))
        ws = wb.worksheets[0]
        for matricule, colonne, valeur in cellules:
            c = next(
                c.column for c in ws[1] if c.value == colonne or c.value.endswith(f"[{colonne}]")
            )
            li = next(c.row for c in ws["A"] if c.value == matricule)
            ws.cell(row=li, column=c).value = valeur
        return octets(wb)

    def erreurs(self, contenu) -> list[tuple]:
        reponse = self.poster(contenu)
        self.assertEqual(reponse.status_code, 400, reponse.content)
        corps = reponse.json()
        self.assertEqual(corps["nombre"], len(corps["erreurs"]))
        self.assertFalse(PaieOfficielle.objects.exists())
        return [(e["ligne"], e["colonne"], e["message"]) for e in corps["erreurs"]]

    def refus(self, contenu) -> str:
        reponse = self.poster(contenu)
        self.assertEqual(reponse.status_code, 400, reponse.content)
        return " ".join(reponse.json()["fichier"])

    def test_le_bon_fichier(self):
        reponse = self.poster(self.remplir())
        self.assertEqual(reponse.status_code, 200, reponse.content)
        officielle = PaieOfficielle.objects.get()
        self.assertEqual(officielle.modifie_par, self.agent_rem)
        lue = officielle.donnees["agents"][str(self.a.pk)]
        self.assertEqual(lue["net"], "1021.80")
        self.assertEqual(
            sorted(Decimal(m) for m in lue["postes"].values()),
            sorted(map(Decimal, ("780", "39", "93.6", "15.6", "260", "130"))),
        )

    def test_k4_le_net_ne_suit_pas(self):
        ((_, colonne, texte),) = self.erreurs(
            self.remplir((self.a.matricule, "Net à payer", 1031.80))
        )
        self.assertEqual(colonne, "Net à payer")
        self.assertIn("1 021,80", texte.replace("\xa0", " ").replace("\u202f", " "))

    def test_a6_toutes_les_erreurs_et_rien_d_enregistre(self):
        contenu = self.remplir(
            (self.a.matricule, "CNSS", "trente"),
            (self.b.matricule, "Net à payer", None),
            ajouts={"INCONNU-9": {"SAL-BASE": "10"}},
        )
        wb = self.ouvrir(contenu)
        ws = wb.worksheets[0]
        ws.append([self.a.matricule, "", *[None] * (ws.max_column - 3), 0])
        erreurs = self.erreurs(octets(wb))
        self.assertEqual(
            {(c, m[:22]) for _, c, m in erreurs},
            {(next(c.value for c in ws[1] if c.value.endswith("[CNSS]")), "Montant illisible : éc"),
             ("Net à payer", "Net à payer obligatoir"),
             ("Matricule", "Aucun agent n'a ce mat"),
             ("Matricule", "Ce matricule est déjà ")},
        )  # fmt: skip

    def test_les_ecritures_des_montants(self):
        self.poster(self.remplir((self.a.matricule, "Net à payer", "1 021,80")))
        self.assertTrue(PaieOfficielle.objects.exists())
        for valeur, attendu in (
            (None, "0.00"), ("1 210,50", "1210.50"), ("1\u202f210,5", "1210.50"), ("-3", "-3.00"),
            (1021.8000000000001, "1021.80"), ("−4,2", "-4.20"),
        ):  # fmt: skip
            self.assertEqual(f"{double_fichier._montant(valeur):.2f}", attendu)
        for valeur in ("abc", "1,2,3", True, "NaN", "Infinity", "1e12"):
            with self.assertRaises(ValueError):
                double_fichier._montant(valeur)

    def test_un_net_negatif_et_un_agent_que_syrh_ne_paie_pas(self):
        parti = self.agent("Ancien")
        self.importer(ajouts={parti.matricule: {"Autres retenues": "12.50"}})
        lue = PaieOfficielle.objects.get().donnees["agents"][str(parti.pk)]
        self.assertEqual((lue["net"], lue["autres_retenues"]), ("-12.50", "12.50"))

    def test_les_fichiers_refuses_d_un_bloc(self):
        self.assertIn("classeur Excel", self.refus(b"pas un classeur"))
        bon = self.remplir()

        def change(action) -> bytes:
            wb = self.ouvrir(bon)
            action(wb.worksheets[0])
            return octets(wb)

        self.assertIn(
            "décembre 2026", self.refus(change(lambda w: setattr(w, "title", "Paie 2026-12")))
        )
        self.assertIn("manque", self.refus(change(lambda w: setattr(w, "title", "Feuil1"))))
        self.assertIn("manque", self.refus(change(lambda w: w.delete_cols(3))))
        self.assertIn(
            "n'est pas une rubrique",
            self.refus(change(lambda w: w.cell(row=1, column=w.max_column + 1, value="Prime X"))),
        )
        self.assertIn(
            "deux fois",
            self.refus(change(lambda w: w.cell(row=1, column=w.max_column + 1, value="Matricule"))),
        )
        self.assertIn("aucun agent", self.refus(change(lambda w: w.delete_rows(2, 500))))
        self.assertEqual(self.api(self.agent_rem).post(f"{URL}2026-11/import/").status_code, 400)
        self.assertFalse(PaieOfficielle.objects.exists())

    def test_un_nouvel_import_remplace(self):
        """D9."""
        premiere = self.importer()
        seconde = self.importer(sans=(self.b.matricule,))
        self.assertEqual(premiere.pk, seconde.pk)
        self.assertEqual(seconde.agents, premiere.agents - 1)
        self.assertNotIn(str(self.b.pk), PaieOfficielle.objects.get().donnees["agents"])


class AccesTests(DoubleBase):
    LECTEURS = ("Rémunération", "Chef de service — Rémunération", "Direction RH")
    AUTRES = ("Administrateur système", "Auditeur", "Administration du personnel")

    def test_qui_lit_et_qui_ecrit(self):
        """D22."""
        contenu = exemple(self.lire())
        for groupe in self.LECTEURS + self.AUTRES:
            api = self.api(self.compte(groupe))
            lit = 200 if groupe in self.LECTEURS else 403
            for chemin in ("", "2026-11/", "2026-11/modele/"):
                self.assertEqual(api.get(URL + chemin).status_code, lit, (groupe, chemin))
            ecrit = groupe in self.LECTEURS[:2]
            self.assertEqual(
                self.poster(contenu, self.compte_de(api)).status_code, 200 if ecrit else 403, groupe
            )
            if not ecrit:
                self.assertEqual(api.post(URL, {"mois": "2026-11"}).status_code, 403)
                self.assertEqual(api.delete(URL).status_code, 403)
        self.assertIn(self.api().get(URL).status_code, (401, 403))

    @staticmethod
    def compte_de(api):
        return api.handler._force_user


@override_settings(DEBUG=True)
class DemoTests(TestCase):
    """Plan 4.1."""

    def lancer(self, commande="create_demo_double", *args, **options) -> str:
        out = StringIO()
        call_command(commande, *args, stdout=out, **options)
        return out.getvalue()

    def test_loaded_once(self):
        with override_settings(DEBUG=False):
            for args in (("create_demo_double",), ("ecrire_paie_officielle_demo", "2026-11", "x")):
                with self.assertRaises(CommandError):
                    self.lancer(*args)
        with self.assertRaisesMessage(CommandError, "Lancez d'abord"):
            self.lancer()
        self.lancer("create_demo_users", password="demo-test")
        self.lancer("create_demo_agents")
        self.assertIn("2 paies officielles", self.lancer())
        etats = double_bascule.comparer_clos(double_bascule.mois_de_la_double())
        self.assertEqual([e["a_expliquer"] for e in etats.values()], [0, 1])
        self.assertTrue(all(len(e["causes"]) == 2 for e in etats.values()))
        traces = EntreeAudit.objects.count()
        self.assertIn("déjà chargée", self.lancer())
        self.assertIn("0 créés", self.lancer("create_demo_periodes"))
        self.assertEqual(DoublePaie.objects.count(), 1)
        self.assertGreaterEqual(EntreeAudit.objects.count(), traces)

        periode = PeriodePaie.objects.order_by("mois").last()
        with TemporaryDirectory() as dossier:
            for options in ({}, {"erreurs": True}):
                chemin = Path(dossier) / "officiel.xlsx"
                self.lancer(
                    "ecrire_paie_officielle_demo", f"{periode.mois:%Y-%m}", str(chemin), **options
                )
                if options:
                    with self.assertRaises(double_fichier.FichierErrone) as refus:
                        double_fichier.lire(chemin.read_bytes(), periode.mois)
                    self.assertEqual(len(refus.exception.erreurs), 2)
                else:
                    double_fichier.lire(chemin.read_bytes(), periode.mois)
