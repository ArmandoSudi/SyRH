"""The payslip and its header (payslip, specs/2026-12-16-payslip-pdf). The expected figures of
FichesTests are the hand-worked ones of validation.md, written as they are there and never computed
here; they are read back from the text of the PDF."""

import io
import re
from datetime import date
from decimal import Decimal
from importlib import import_module

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import SimpleTestCase
from django.test.utils import CaptureQueriesContext
from PIL import Image
from pypdf import PdfReader

from apps.audit.models import EntreeAudit
from apps.referentiels.models import JourFerie, MajorationHeures

from . import bulletin_pdf as pdf
from . import en_tetes, impression, saisies
from .models import CloturePaie, EnTeteBulletin, RubriquePaie
from .test_bulletins import BulletinsBase
from .test_periodes import message
from .test_prestation import D2015, DEC, NOV
from .testing import pages, rangees

OCT = date(2026, 10, 1)
EXEMPLE = "1, avenue de l'Exemple\nKinshasa"


def image(genre="PNG", taille=(60, 30), mode="RGB") -> bytes:
    sortie = io.BytesIO()
    Image.new(mode, taille, "red").save(sortie, genre)
    return sortie.getvalue()


def fichier(contenu: bytes, nom="logo.png") -> SimpleUploadedFile:
    return SimpleUploadedFile(nom, contenu)


class ImpressionBase(BulletinsBase):
    def imprimer(self, agent=None, periode=None) -> bytes:
        return impression.imprimer(periode or self.periode, agent and agent.pk).contenu

    def en_tete(self, jour=D2015, adresse=EXEMPLE, version=None, **extra) -> EnTeteBulletin:
        data = {"date_effet": jour, "adresse": adresse, **extra}
        return en_tetes.enregistrer(data, self.agent_rem, version)


class FichesTests(ImpressionBase):
    """B1: E1 to E8."""

    def verifier(self, agent, lignes, totaux, *autres) -> str:
        """The lines in this order, whether or not a description takes two rows."""
        self.soumettre()
        texte = " ".join(rangees(self.imprimer(agent)))
        position = 0
        for attendue in lignes:
            position = texte.find(attendue, position)
            self.assertGreater(position, 0, attendue)
        brut, avantages, retenues, net = totaux
        for attendue in (
            f"Total brut / Gross total {brut}",
            f"Total des avantages / Total benefits {avantages}",
            f"Total des retenues / Total deductions {retenues}",
            f"Net à payer / Net pay {net} USD",
            *autres,
        ):
            self.assertIn(attendue, texte)
        return texte

    def test_e1_a_full_month(self):
        texte = self.verifier(
            self.engager(),
            [
                "Gains / Earnings",
                "Salaire de base / Basic salary 26 j / d 30,0000 780,00",
                "Retenues / Deductions",
                "Cotisation CNSS / Social security (CNSS) 780,00 × 5 % 39,00",
                "Base imposable / Taxable base 780,00",
                "Impôt professionnel sur les rémunérations / Income tax (IPR) 780,00 × 12 % 93,60",
                "Cotisation syndicale / Union dues 780,00 × 2 % 15,60",
                "Avantages légaux / Legal benefits",
                "Logement / Housing 26 j / d 10,0000 260,00",
                "Transport / Transport 26 j / d 5,0000 130,00",
            ],
            ("780,00", "390,00", "148,20", "1 021,80"),
        )
        # B7: no employer share. B8: no civil status without a counted wife.
        self.assertNotIn("patronale", texte)
        self.assertNotIn("101,40", texte)
        self.assertNotIn("État civil", texte)

    def test_e2_promoted_in_the_month(self):
        agent = self.engager()
        self.classer(agent, self.eb, self.N16)
        self.verifier(
            agent,
            [
                "Salaire de base / Basic salary 12 j / d 30,0000 360,00",
                "Salaire de base / Basic salary 14 j / d 38,4615 538,46",
                "Logement / Housing 12 j / d 10,0000 120,00",
                "Logement / Housing 14 j / d 11,5385 161,54",
                "Transport / Transport 12 j / d 5,0000 60,00",
                "Transport / Transport 14 j / d 3,8462 53,85",
            ],
            ("898,46", "395,39", "197,66", "1 096,19"),
            f"Classification / Grade GB — {self.b.nom}, échelon 1",
        )

    def test_e3_three_unjustified_days(self):
        agent = self.engager()
        self.trois_jours(agent)
        self.verifier(
            agent,
            [
                "Retenue pour absence / Absence deduction 3 j / d 35,0000 105,00",
                "Cotisation CNSS / Social security (CNSS) 690,00 × 5 % 34,50",
                "Base imposable / Taxable base 690,00",
            ],
            ("780,00", "390,00", "236,10", "933,90"),
        )

    def test_e4_the_affiliation_pending(self):
        self.verifier(
            self.engager(affilie=False),
            [
                "N° CNSS / CNSS number en cours / pending",
                "Cotisation CNSS (en cours) / Social security (CNSS) (pending) 780,00 × 5 % 0,00",
                "Base imposable / Taxable base 780,00",
            ],
            ("780,00", "390,00", "109,20", "1 060,80"),
        )

    def test_e6_overtime(self):
        for tranche, taux in (("jour", 30), ("nuit", 60), ("repos", 100), ("ferie", 100)):
            MajorationHeures.objects.create(tranche=tranche, taux=taux, date_ouverture=D2015)
        JourFerie.objects.create(nom="Fête", jour=8, mois=11, date_ouverture=D2015)  # a Sunday
        agent = self.engager()
        self.heures(agent, date(2026, 11, 3), 14, 18)
        self.heures(agent, date(2026, 11, 4), 20, (22, 30))
        self.heures(agent, date(2026, 11, 15), 9, 12)
        self.heures(agent, date(2026, 11, 8), 9, (10, 15))
        texte = self.verifier(agent, [], ("846,38", "390,00", "148,20", "1 088,18"))
        for bande, en, suite in (
            ("jour ouvrable", "working day", "4,00 h + 30 % 19,50"),
            ("nuit", "night", "2,50 h + 60 % 15,00"),
            ("repos hebdomadaire", "weekly rest day", "3,00 h + 100 % 22,50"),
            ("jour férié", "public holiday", "1,25 h + 100 % 9,38"),
        ):
            self.assertIn(f"Heures supplémentaires, {bande} / Overtime, {en} {suite}", texte)

    def test_e7_a_wife_and_two_children(self):
        self.verifier(
            self.famille(self.engager()),
            ["Allocations familiales / Family allowances 26 j / d 2,6923 70,00"],
            ("850,00", "390,00", "148,20", "1 091,80"),
            "État civil / Marital status Marié / Married",
            "Enfants à charge / Dependent children 2",
        )

    def test_e8_a_typed_quantity(self):
        agent = self.engager()
        prime = self.item("PRX", "quantite_taux")
        saisies.enregistrer(
            self.periode, prime, [agent],
            {"quantite": "3", "taux_unitaire": "12.50", "motif": "Décision"}, self.agent_rem,
        )  # fmt: skip
        self.verifier(
            agent,
            ["Rubrique PRX / PRX 3 12,50 37,50"],
            ("817,50", "390,00", "148,20", "1 059,30"),
        )


class RattrapageTests(ImpressionBase):
    EN_COURS = None

    def test_e5_two_months_caught_up(self):
        agent = self.en_attente()
        self.fermer(self.SEP, self.OCT)
        self.periode = self.demarrer(NOV)
        self.soumettre()
        texte = " ".join(rangees(self.imprimer(agent)))
        position = 0
        for attendue in (
            "Cotisation CNSS / Social security (CNSS) 780,00 × 5 % 39,00",
            "Cotisation CNSS, septembre 2026 / Social security (CNSS), September 2026 "
            "780,00 × 5 % 39,00",
            "Cotisation CNSS, octobre 2026 / Social security (CNSS), October 2026 "
            "780,00 × 5 % 39,00",
            "Base imposable / Taxable base 780,00",
            "Total des retenues / Total deductions 226,20",
            "Net à payer / Net pay 943,80 USD",
        ):
            position = texte.find(attendue, position)
            self.assertGreater(position, 0, attendue)


class DocumentTests(ImpressionBase):
    def test_printed_again_after_everything_changed(self):
        """B3."""
        agent = self.famille(self.engager())
        self.approuver(self.soumettre())
        avant = pages(self.imprimer(agent))
        self.bareme("SAL-BASE", self.N16, a="999", b="1111")
        for item in RubriquePaie.objects.filter(code__in=["SAL-BASE", "CNSS", "LOG"]):
            item.libelle, item.ordre = f"Nouveau {item.code}", 99 - item.ordre
            item.save()
        agent.nom = "Autre"
        agent.save()
        self.classer(agent, self.eb, DEC)
        self.enfant(agent)
        self.assertEqual(pages(self.imprimer(agent)), avant)

    def test_provisional_then_official(self):
        """B4, D23."""
        agent = self.engager()
        self.assertEqual(message(lambda: self.imprimer(agent)), impression.PAS_ENCORE)
        rejetee = self.soumettre()
        fiche = impression.imprimer(self.periode, agent.pk)
        self.assertIn(pdf.PROVISOIRE, pages(fiche.contenu)[0])
        self.assertIn(pdf.PROVISOIRE, PdfReader(io.BytesIO(fiche.contenu)).metadata.title)
        self.assertRegex(fiche.nom, r"^bulletin-2026-11-[A-Za-z0-9-]+-provisoire\.pdf$")
        self.assertNotIn("Paye", fiche.nom)
        self.rejeter(rejetee)
        self.periode = self.lire(self.periode)
        self.assertEqual(message(lambda: self.imprimer(agent)), impression.REJETEE)
        self.approuver(self.soumettre())
        self.periode = self.lire(self.periode)
        fiche = impression.imprimer(self.periode, agent.pk)
        self.assertNotIn(pdf.PROVISOIRE, pages(fiche.contenu)[0])
        self.assertNotIn("provisoire", fiche.nom)
        self.assertEqual(impression.imprimer(self.periode).nom, "bulletins-2026-11.pdf")

    def test_a_month_without_figures(self):
        self.approuver(self.soumettre())
        with connection.cursor() as cursor:
            cursor.execute("UPDATE paie_cloturepaie SET calcul = NULL")
        self.assertEqual(
            message(lambda: self.imprimer(periode=self.lire(self.periode))),
            impression.SANS_CHIFFRES,
        )

    def test_the_whole_staff(self):
        """B6, B15."""
        for _ in range(3):
            self.engager()
        cloture = self.soumettre()
        contenu = self.imprimer()
        lecteur = PdfReader(io.BytesIO(contenu))
        attendus = list(
            cloture.bulletins.order_by("unite_nom", "nom", "matricule").values_list(
                "nom", "matricule"
            )
        )
        self.assertEqual(
            [s.title for s in lecteur.outline], [f"{nom} ({mat})" for nom, mat in attendus]
        )
        textes = pages(contenu)
        self.assertEqual(len(textes), cloture.nombre_agents)
        for texte, (_, matricule) in zip(textes, attendus, strict=True):
            self.assertIn(matricule, texte)
        self.assertEqual(contenu.count(b"/Subtype /Image"), 1)

    def test_nothing_of_a_sanction(self):
        """B7, with the mix of test_bulletins.MelangeTests for the lines."""
        from .test_prestation import CarriereTests, TypeSanction

        agent = self.famille(self.engager())
        self.type_sanction = TypeSanction.objects.create(
            code="TRET", nom="Retenue sur traitement", type_document=self.dec, retenue=True,
            date_ouverture=D2015,
        )  # fmt: skip
        CarriereTests.sanction(self, agent, 10)
        self.soumettre()
        texte = "\n".join(pages(self.imprimer(agent)))
        self.assertIn("Deduction by decision", texte)
        for secret in ("Retenue sur traitement", "anction", "Epouse", "Enfant N"):
            self.assertNotIn(secret, texte)

    def test_the_same_number_of_queries(self):
        """B17."""
        self.en_tete()

        def mesurer():
            cloture = self.soumettre()
            with CaptureQueriesContext(connection) as requetes:
                self.imprimer(periode=self.lire(self.periode))
            self.assertFalse([q for q in requetes if not q["sql"].startswith("SELECT")])  # P5
            self.rejeter(cloture)
            return len(requetes)

        self.engager()
        peu = mesurer()
        for _ in range(18):
            self.engager()
        self.assertEqual(mesurer(), peu)

    def test_the_days_of_the_month_are_saved(self):
        """D7, and the migration that fills them for the closings before this phase."""
        cloture = self.soumettre()
        self.assertEqual(cloture.jours_mois, 26)
        with connection.cursor() as cursor:
            cursor.execute("UPDATE paie_cloturepaie SET jours_mois = NULL")
        migration = import_module("apps.paie.migrations.0016_en_tete_bulletin")
        # The models of a migration have none of the guards of the real ones.
        from django.db.migrations.loader import MigrationLoader

        anciens = MigrationLoader(connection).project_state(("paie", "0016_en_tete_bulletin")).apps
        migration.remplir_jours(anciens, None)
        self.assertEqual(CloturePaie.objects.get(pk=cloture.pk).jours_mois, 26)
        with connection.cursor() as cursor:
            cursor.execute("UPDATE paie_cloturepaie SET jours_mois = NULL, calcul = NULL")
        migration.remplir_jours(anciens, None)
        self.assertIsNone(CloturePaie.objects.get(pk=cloture.pk).jours_mois)

    def lire(self, periode):
        return type(periode).objects.get(pk=periode.pk)


class EnTeteTests(ImpressionBase):
    EN_COURS = None

    def verifier_adresse(self, periode, adresse):
        texte = pages(self.imprimer(periode=periode))[0]
        self.assertEqual("Kinshasa" in texte, bool(adresse))
        if adresse:
            self.assertIn(adresse, texte)

    def test_the_version_of_the_month(self):
        """B11, B12."""
        self.fermer(OCT)
        octobre = self.lire_mois(OCT)
        self.verifier_adresse(octobre, None)
        # The first one, dated later, heads October too, and is then locked.
        premiere = self.en_tete(self.N16, "Ancienne adresse\nKinshasa")
        self.verifier_adresse(octobre, "Ancienne adresse")
        refus = message(lambda: self.en_tete(self.N16, version=premiere))
        self.assertIn("La paie d'octobre 2026 est clôturée : cet en-tête ne se corrige plus", refus)
        for jour in (OCT, date(2026, 10, 31), NOV, self.N16):
            self.assertIn("après le 16/11/2026", message(lambda jour=jour: self.en_tete(jour)))
        suivante = self.en_tete(date(2026, 11, 20), "Nouvelle adresse\nKinshasa")
        self.en_tete(date(2026, 11, 30), "Nouvelle adresse\nKinshasa", suivante)
        # Submitted, November locks nothing; closed, it does.
        novembre = self.demarrer(NOV)
        cloture = self.soumettre(novembre)
        self.en_tete(date(2026, 11, 30), "Adresse corrigée\nKinshasa", suivante)
        self.verifier_adresse(self.lire_mois(NOV), "Adresse corrigée")
        self.approuver(cloture)
        self.assertIn("novembre", message(lambda: self.en_tete(DEC, version=suivante)))
        self.assertIn("30/11/2026", message(lambda: self.en_tete(date(2026, 11, 30))))
        self.en_tete(DEC, "Décembre\nKinshasa")
        self.verifier_adresse(octobre, "Ancienne adresse")
        self.verifier_adresse(self.lire_mois(NOV), "Adresse corrigée")

    def lire_mois(self, mois):
        from .models import PeriodePaie

        return PeriodePaie.objects.get(mois=mois)

    def test_the_address(self):
        version = self.en_tete(adresse="  1,  rue A \n\n Gombe\nKinshasa ")
        self.assertEqual(version.adresse, "1, rue A\nGombe\nKinshasa")
        for adresse, refus in (
            ("", en_tetes.ADRESSE_REQUISE),
            (" \n ", en_tetes.ADRESSE_REQUISE),
            ("a\nb\nc\nd\ne", en_tetes.ADRESSE_LIGNES),
            ("a" * 81, en_tetes.ADRESSE_LONGUE),
        ):
            self.assertEqual(message(lambda a=adresse: self.en_tete(DEC, a)), refus)
        self.assertEqual(message(lambda: self.en_tete(None)), en_tetes.DATE_REQUISE)
        self.assertEqual(message(self.en_tete), en_tetes.EN_TETE_EXISTE)

    def test_the_logo(self):
        """B13, P6, and the audit entry of P5."""
        for genre in ("PNG", "JPEG"):
            contenu = image(genre)
            version = self.en_tete(date(2027, 1, len(genre)), logo=fichier(contenu))
            self.assertEqual(impression.lire_logo(version), contenu)
            stocke = (settings.SYRH_DOCUMENT_ROOT / version.logo.name).read_bytes()
            self.assertNotIn(contenu[:8], stocke)
            with self.assertRaises(NotImplementedError):
                _ = version.logo.url
        entree = EntreeAudit.objects.latest("pk")
        self.assertEqual((entree.module, entree.auteur), ("paie", self.agent_rem))
        nombre = len(list((settings.SYRH_DOCUMENT_ROOT / "paie/logos").iterdir()))
        for contenu, refus in (
            (b"%PDF-1.4 ...", en_tetes.LOGO_FORMAT),
            (image("GIF", mode="P"), en_tetes.LOGO_FORMAT),
            (image()[:60], en_tetes.LOGO_ABIME),
            (b"\x89PNG\r\n\x1a\n" + b"0" * en_tetes.LOGO_MAX, en_tetes.LOGO_GROS),
            (image(taille=(4001, 2)), en_tetes.LOGO_GRAND),
        ):
            data = {"logo": fichier(contenu)}
            self.assertEqual(message(lambda d=data: self.en_tete(DEC, **d)), refus)
        # A refused date keeps no file.
        message(lambda: self.en_tete(date(2027, 1, 3), logo=fichier(image())))
        self.assertEqual(len(list((settings.SYRH_DOCUMENT_ROOT / "paie/logos").iterdir())), nombre)
        # A correction keeps the logo, and can go back to the ARPTC's.
        version = self.en_tete(date(2027, 2, 1), version=version)
        self.assertTrue(version.logo)
        version = self.en_tete(date(2027, 2, 1), version=version, logo_arptc=True)
        self.assertIsNone(impression.lire_logo(version))

    def test_never_deleted(self):
        self.assertNotIn("delete", EnTeteBulletin._meta.default_permissions)


def ligne(numero=1, **champs) -> pdf.Ligne:
    valeurs = {
        "libelle": f"Prime {numero:02}", "libelle_en": f"Bonus {numero:02}", "quantite": "",
        "taux": "", "montant": Decimal("10.00"), **champs,
    }  # fmt: skip
    return pdf.Ligne(**valeurs)


def bulletin(gains, **champs) -> pdf.Bulletin:
    valeurs = {
        "nom": "Exemple", "matricule": "AR/0000/00", "numero_cnss": "1",
        "classification": "G — Grade, échelon 1", "fonction": "Fonction",
        "date_engagement": D2015, "annees": 1, "marie": False, "enfants": 0, "gains": gains,
        "retenues": [], "avantages": [], "base_imposable": Decimal(0), "base_apres": 0,
        "total_brut": Decimal(1), "total_retenues": Decimal(0), "total_avantages": Decimal(0),
        "net": Decimal(1), **champs,
    }  # fmt: skip
    return pdf.Bulletin(**valeurs)


class PageTests(SimpleTestCase):
    """The page alone, without a database."""

    def produire(self, *bulletins, en_tete=None, marque="") -> bytes:
        return pdf.produire(
            bulletins, NOV, en_tete or pdf.EnTete(EXEMPLE), date(2026, 12, 16), marque
        )

    def fragments(self, contenu) -> list[tuple[str, float, float, float]]:
        """Every text drawn on the first page, its place and its size."""
        lus = []

        def visiter(texte, cm, tm, police, taille):
            if texte.strip():
                lus.append((texte, tm[4] + cm[4], tm[5] + cm[5], taille))

        PdfReader(io.BytesIO(contenu)).pages[0].extract_text(visitor_text=visiter)
        return lus

    def test_every_zone_in_both_languages(self):
        """B5."""
        texte = " ".join(rangees(self.produire(bulletin([ligne()], marie=True))))
        for mot in (
            "Bulletin de paie / Pay slip", "Novembre 2026 / November 2026",
            "Imprimé le / Printed on 16/12/2026",
            "Direction des Ressources humaines / Human Resources Department",
            "1, avenue de l'Exemple", "Nom / Name Exemple", "Matricule / Staff number AR/0000/00",
            "N° CNSS / CNSS number 1", "Classification / Grade G — Grade, échelon 1",
            "Fonction / Position Fonction", "Date d'engagement / Hiring date 01/01/2015",
            "Ancienneté / Seniority 1 an / 1 year", "État civil / Marital status Marié / Married",
            "Enfants à charge / Dependent children 0", "Gains / Earnings",
            "Total brut / Gross total", "Retenues / Deductions", "Base imposable / Taxable base",
            "Total des retenues / Total deductions", "Avantages légaux / Legal benefits",
            "Total des avantages / Total benefits", "Net à payer / Net pay",
            "Signature de l'agent, pour acquit", "Received by (signature)", "Date",
            "Cachet de l'employeur", "Employer's stamp",
        ):  # fmt: skip
            self.assertIn(mot, texte)

    def test_thirty_lines_on_a_page(self):
        """B9."""
        contenu = self.produire(bulletin([ligne(n) for n in range(30)]))
        self.assertEqual(len(pages(contenu)), 1)
        self.assertGreaterEqual(min(f[3] for f in self.fragments(contenu)), 7)
        textes = pages(self.produire(bulletin([ligne(n) for n in range(80)])))
        self.assertEqual(len(textes), 2)
        self.assertEqual(
            re.findall(r"Prime (\d\d)", "".join(textes)), [f"{n:02}" for n in range(80)]
        )
        for numero, texte in enumerate(textes, 1):
            self.assertIn("Bulletin de paie / Pay slip", texte)
            self.assertIn("AR/0000/00", texte)
            self.assertIn(f"Page {numero}", texte)
        self.assertIn("Cachet", textes[1])
        self.assertNotIn("Cachet", textes[0])

    def test_the_longest_texts_stay_in_their_column(self):
        """B10."""
        contenu = self.produire(
            bulletin(
                [ligne(libelle="W" * 150, libelle_en="M" * 150, quantite="26 j / d",
                       taux="99 999,0000", montant=Decimal("99999999.99"))],
                nom="N" * 310, fonction="F" * 150, classification="C" * 180,
            )
        )  # fmt: skip
        droite = 0
        for texte, x, _, taille in self.fragments(contenu):
            mot = texte.strip()
            if set(mot) <= set("WM/ "):
                police = pdf.TEXTE
                droite = max(droite, x + pdf.pdfmetrics.stringWidth(mot, police, taille))
        self.assertGreater(droite, 0)
        self.assertLess(droite, pdf.FIN_QUANTITE - 20)
        texte = "".join(pages(contenu)).replace("\n", "")
        self.assertIn("N" * 310, texte)
        self.assertIn("99 999 999,99", texte)

    def test_the_characters_and_the_fonts(self):
        """B10."""
        nom = "Éœuf Çà’ê «\xa0Ï\xa0» <b> & Co"
        contenu = self.produire(bulletin([ligne()], nom=nom))
        self.assertIn(nom.replace("\xa0", " "), pages(contenu)[0])
        polices = PdfReader(io.BytesIO(contenu)).pages[0]["/Resources"]["/Font"]
        employees = [p.get_object() for p in polices.values()]
        jakarta = [p for p in employees if "PlusJakartaSans" in p["/BaseFont"]]
        self.assertGreaterEqual(len(jakarta), 2)
        for police in jakarta:
            self.assertIn("/FontFile2", police["/FontDescriptor"])

    def test_another_logo(self):
        for mode, taille in (("RGB", (400, 20)), ("RGBA", (20, 400))):
            logo = image(mode=mode, taille=taille)
            contenu = self.produire(bulletin([ligne()]), en_tete=pdf.EnTete("A", logo))
            self.assertEqual(len(pages(contenu)), 1)

    def test_figures(self):
        self.assertEqual(pdf.nombre(Decimal("1021.8")), "1\xa0021,80")
        self.assertEqual(pdf.nombre(Decimal("1234567.5"), 4), "1\xa0234\xa0567,5000")
        self.assertEqual([impression._court(Decimal(t)) for t in ("5.00", "2.50", "100")],
                         ["5", "2,5", "100"])  # fmt: skip
