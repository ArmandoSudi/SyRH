"""The voucher on paper: its code, its page, its prints and the check. The criteria A are those of
specs/2026-12-27-voucher-printing/validation.md."""

import io
import json
import re
from datetime import date
from threading import Barrier, Thread
from unittest.mock import patch

import pypdfium2
import zxingcpp
from django.db import IntegrityError, connection, transaction
from django.test import SimpleTestCase, TransactionTestCase
from pypdf import PdfReader

from apps.agents.models import Agent
from apps.audit.models import EntreeAudit
from apps.referentiels.models import Cle, Parametre, Site
from apps.referentiels.test_access import member
from apps.validations import services

from . import bon_pdf, bons
from .models import CODE_BON, BonDeSoins, ImpressionBon, TypeSoin
from .test_bons import D2015, JOUR, URL, Donnees, au, brut
from .test_bons_urgence import MOTIF, REJET, Base

VERIFIER = f"{URL}verifier/"


def texte(contenu: bytes) -> str:
    """The words of the only page."""
    pages = PdfReader(io.BytesIO(contenu)).pages
    assert len(pages) == 1, f"{len(pages)} pages"
    return " ".join(pages[0].extract_text().split())


def lire_qr(contenu: bytes) -> list[str]:
    """What a scanner reads on the drawn page."""
    image = pypdfium2.PdfDocument(contenu)[0].render(scale=3).to_pil()
    return [code.text for code in zxingcpp.read_barcodes(image)]


class CodeTests(Base):
    def test_every_voucher_has_its_own(self):  # A1
        emis = [self.emettre(self.engager()), self.emettre(self.engager()), self.urgence()]
        codes = {b.code for b in emis}
        self.assertEqual(len(codes), 3)
        for code in codes:
            self.assertRegex(code, CODE_BON)

    def test_the_database_refuses(self):  # A1
        bon = self.emettre(self.engager())
        for contrainte, code in (("code", bon.code), ("bon_code_valide", "K7QF2M9O")):
            copie = BonDeSoins.objects.get(pk=bon.pk)
            copie.pk, copie.rang, copie.numero, copie.code = None, 9, "BS/26/00009", code
            with (
                self.subTest(contrainte),
                self.assertRaisesMessage(IntegrityError, contrainte),
                transaction.atomic(),
            ):
                brut(copie)

    def test_drawn_again_when_taken(self):  # A2
        pris = self.emettre(self.engager()).code
        with patch("apps.social.bons.tirer_code", side_effect=[pris, "K7QF2M9X"]) as tirage:
            champ = BonDeSoins._meta.get_field("code")
            with patch.object(champ, "_get_default", lambda: pris):
                self.assertEqual(self.emettre(self.engager()).code, "K7QF2M9X")
        self.assertEqual(tirage.call_count, 2)

    def test_kept_when_corrected(self):  # A3
        bon = self.urgence()
        services.rejeter(bon.operation, self.chef_bureau, REJET)
        self.assertEqual(self.corriger(bon).code, bon.code)

    def test_never_shown(self):  # A4
        bon, urgence = self.emettre(self.engager()), self.urgence()
        api, drh = self.api(self.social), self.api(member("drh", "Direction RH"))
        api.post(f"{URL}{bon.pk}/imprimer/")
        lus = [
            api.get(u).content.decode()
            for u in (URL, f"{URL}{bon.pk}/", f"/api/validations/{urgence.operation_id}/")
        ]
        lus.append(api.post(VERIFIER, {"code": bon.code}, format="json").content.decode())
        lus.append(drh.get("/api/audit/entrees/").content.decode())
        lus.append(
            json.dumps(
                list(EntreeAudit.objects.values("objet_libelle", "changements")), default=str
            )
        )
        for lu in lus:
            self.assertIn("BS/26", lu)
            for code in (bon.code, urgence.code):
                self.assertNotIn(code, lu)
                self.assertNotIn(bon_pdf.en_groupes(code), lu)


class PageTests(SimpleTestCase):
    def bon(self, **autres) -> bon_pdf.Bon:
        return bon_pdf.Bon(**{
            "numero": "BS/26/00001", "code": "K7QF2M9X", "beneficiaire": "Mbuyi Anne",
            "lien": "Épouse", "naissance": date(1985, 2, 2), "agent": "Kabongo Jean",
            "matricule": "AR/0001/20", "prestataire": "Hôpital du Fleuve",
            "type_soin": "Consultation", "date_emission": JOUR, "date_fin": date(2026, 4, 8),
            "emetteur": "Mpiana Serge", "imprime_le": JOUR, **autres,
        })  # fmt: skip

    def test_all_it_carries(self):  # A5
        contenu = bon_pdf.produire(self.bon())
        lu = texte(contenu)
        for mot in ("Bon de soins", "BS/26/00001", "Mbuyi Anne", "Épouse", "02/02/1985",
                    "Kabongo Jean", "AR/0001/20", "Hôpital du Fleuve", "Consultation",
                    "10/03/2026", "Valable jusqu'au", "08/04/2026", "Mpiana Serge", "K7QF-2M9X",
                    "Autorité de Régulation", "Pour le Service Social",
                    "Pour le prestataire"):  # fmt: skip
            with self.subTest(mot):
                self.assertIn(mot, lu)
        self.assertNotIn("DUPLICATA", lu)
        boite = PdfReader(io.BytesIO(contenu)).pages[0].mediabox
        self.assertEqual((round(boite.width), round(boite.height)), (595, 842))

    def test_the_qr_code_holds_the_code_only(self):  # A6
        for code in ("K7QF2M9X", "22222222", "ZZZZZZZZ"):
            contenu = bon_pdf.produire(self.bon(code=code))
            self.assertEqual(lire_qr(contenu), [code])
            self.assertIn(bon_pdf.en_groupes(code), texte(contenu))

    def test_the_longest_names_hold(self):  # A7
        for nom in ("W" * 310, ("Mbuyi " * 60)[:310].strip()):
            bon = self.bon(beneficiaire=nom, agent=nom, prestataire=nom[:150], type_soin=nom[:100],
                           emetteur=nom[:310], duplicata=2)  # fmt: skip
            contenu = bon_pdf.produire(bon)
            texte(contenu)
            self.assertEqual(lire_qr(contenu), [bon.code])
            bas = []

            def visiter(mot, cm, tm, police, taille, bas=bas):
                if "Émis par" in mot or mot.strip()[:5] in ("WWWWW", "Mbuyi"):
                    bas.append(tm[5] * cm[3] + cm[5])

            PdfReader(io.BytesIO(contenu)).pages[0].extract_text(visitor_text=visiter)
            haut_du_qr = bon_pdf.MARGE + bon_pdf.SIGNATURES + bon_pdf.COTE_QR
            self.assertTrue(bas)
            self.assertGreater(min(bas), haut_du_qr)

    def test_names_are_not_markup(self):
        self.assertIn("A <b>& Fils", texte(bon_pdf.produire(self.bon(prestataire="A <b>& Fils"))))


class ImpressionTests(Base):
    def test_the_names_of_the_issue(self):  # A8
        agent = self.engager()
        bon = self.emettre(agent, auteur=self.social)
        Agent._base_manager.filter(pk=agent.pk).update(nom="Autre")
        self.hdf.nom = "Hôpital Neuf"
        self.hdf.save()
        lu = texte(bons.imprimer(bon, self.social)[1])
        self.assertIn("Kabongo Jean", lu)
        self.assertIn("Hôpital du Fleuve", lu)
        self.assertNotIn("Autre", lu)

    def test_an_emergency(self):  # A9, A10
        bon = self.urgence()
        attendu = {"": [bons.EN_ATTENTE]}
        self.assertEqual(self.erreurs(bons.imprimer, bon, self.social), attendu)
        services.rejeter(bon.operation, self.chef_bureau, REJET)
        attendu = {"": [bons.REJETE]}
        self.assertEqual(self.erreurs(bons.imprimer, bon, self.social), attendu)
        self.assertFalse(ImpressionBon.objects.exists())
        bon = self.corriger(bon, motif=MOTIF)
        services.valider(bon.operation, self.chef_bureau)
        lu = texte(bons.imprimer(bon, self.social)[1])
        self.assertIn("Bon d'urgence", lu)
        self.assertIn("05/03/2026", lu)
        self.assertNotIn("Valable", lu)
        self.assertNotIn(MOTIF, lu)

    def test_duplicates(self):  # A11
        bon = self.emettre(self.engager())
        lus = [texte(bons.imprimer(bon, self.social)[1]) for _ in range(3)]
        marques = [re.findall(r"DUPLICATA N° (\d+)", lu) for lu in lus]
        self.assertEqual(marques, [[], ["1"], ["2"]])
        self.assertEqual(len({lire_qr(bons.imprimer(bon, None)[1])[0], bon.code}), 1)

    def test_a_print_never_changes(self):  # A13
        impression, _ = bons.imprimer(self.emettre(self.engager()), self.social)
        for faire in (impression.save, impression.delete):
            with self.assertRaises(PermissionError):
                faire()
        for contrainte, rang in (("impression_rang_unique", 1), ("rang_positif", 0)):
            with self.assertRaisesMessage(IntegrityError, contrainte), transaction.atomic():
                brut(ImpressionBon(bon=impression.bon, rang=rang))

    def test_a_past_voucher_still_prints(self):  # D10
        bon = self.emettre(self.engager(), jour=date(2026, 1, 5))
        self.assertIn("03/02/2026", texte(bons.imprimer(bon, self.social)[1]))


class VerificationTests(Base):
    def test_however_it_is_typed(self):  # A14
        bon = self.emettre(self.engager())
        groupes = bon_pdf.en_groupes(bon.code)
        for saisie in (bon.code, groupes, groupes.lower(), f" {bon.code[:3]} {bon.code[3:]}\n"):
            with self.subTest(saisie):
                self.assertEqual(bons.verifier_code(saisie), bon)

    def test_the_other_answers(self):  # A15
        urgence = self.urgence()
        inconnu = "22222222" if urgence.code != "22222222" else "33333333"
        cas = {inconnu: bons.CODE_INCONNU, "K7QF": bons.CODE_FORME, "K7QF-2M9O": bons.CODE_FORME,
               "": bons.CODE_FORME, "BS/26/00001": bons.CODE_FORME, "é" * 60: bons.CODE_FORME,
               urgence.code: bons.CODE_SANS_VALEUR}  # fmt: skip
        api = self.api(self.social)
        for saisie, attendu in cas.items():
            with self.subTest(saisie):
                reponse = api.post(VERIFIER, {"code": saisie}, format="json")
                self.assertEqual((reponse.status_code, reponse.json()), (400, {"code": [attendu]}))

    def test_the_genuine_voucher(self):  # A16, A17
        bon = self.emettre(self.engager(), auteur=self.social)
        bons.imprimer(bon, self.social)
        bons.imprimer(bon, self.social)
        api = self.api(self.social)
        traces = EntreeAudit.objects.count()
        lu = api.post(VERIFIER, {"code": bon.code}, format="json").json()
        self.assertEqual((lu["numero"], lu["beneficiaire_nom"]), (bon.numero, "Kabongo Jean"))
        self.assertEqual([i["rang"] for i in lu["impressions"]], [1, 2])
        self.assertTrue(lu["impressions"][0]["par"])
        self.assertFalse(lu["expire"])
        with au(date(2026, 4, 9)):
            self.assertTrue(api.post(VERIFIER, {"code": bon.code}, format="json").json()["expire"])
        self.assertEqual((EntreeAudit.objects.count(), ImpressionBon.objects.count()), (traces, 2))


class DroitsTests(Base):
    def test_who_prints_and_checks(self):  # section 3
        bon = self.emettre(self.engager())
        cas = [(None, 401, 401)]
        groupes = {"Social": (200, 200), "Chef de service — Social": (200, 200),
                   "Direction RH": (403, 200), **dict.fromkeys(
                       ("Auditeur", "Administrateur système", "Rémunération",
                        "Gestion de carrière", "Administration du personnel", "Formation"),
                       (403, 403))}  # fmt: skip
        cas += [(member(f"u{i}", g), *attendu) for i, (g, attendu) in enumerate(groupes.items())]
        cas.append((member("personne"), 403, 403))
        for user, imprime, verifie in cas:
            with self.subTest(user=user):
                api = self.api(user)
                self.assertEqual(api.post(f"{URL}{bon.pk}/imprimer/").status_code, imprime)
                reponse = api.post(VERIFIER, {"code": bon.code}, format="json")
                self.assertEqual(reponse.status_code, verifie)
        self.assertEqual(ImpressionBon.objects.count(), 2)

    def test_the_file(self):
        bon = self.emettre(self.engager())
        api = self.api(self.social)
        for nom in ("bon-BS-26-00001.pdf", "bon-BS-26-00001-duplicata-1.pdf"):
            reponse = api.post(f"{URL}{bon.pk}/imprimer/")
            self.assertEqual(reponse["Content-Type"], "application/pdf")
            self.assertIn(nom, reponse["Content-Disposition"])
            self.assertIn("no-store", reponse["Cache-Control"])
        self.assertEqual(api.get(f"{URL}{bon.pk}/imprimer/").status_code, 405)
        urgence = self.urgence()
        reponse = api.post(f"{URL}{urgence.pk}/imprimer/")
        self.assertEqual(reponse.json(), {"non_field_errors": [bons.EN_ATTENTE]})

    def test_audit(self):  # A18
        bons.imprimer(self.emettre(self.engager()), self.social)
        entree = EntreeAudit.objects.get(table__model="impressionbon")
        self.assertEqual((entree.module, entree.auteur), ("social", self.social))
        lire = lambda g: self.api(member(g, g)).get("/api/audit/entrees/").content.decode()  # noqa: E731
        self.assertIn("impression n° 1", lire("Direction RH"))
        self.assertNotIn("impression n° 1", lire("Auditeur"))


class ImpressionsSimultaneesTests(Donnees, TransactionTestCase):
    """A12, in real transactions."""

    def test_two_ranks(self):
        Site.objects.get_or_create(code="KIN", defaults={"nom": "Kinshasa", "ville": "Kinshasa"})
        TypeSoin.objects.get_or_create(nom="Consultation")
        Parametre.objects.get_or_create(
            cle=Cle.VALIDITE_BON, defaults={"valeur": 30, "date_ouverture": D2015}
        )
        self.donnees()
        bon = self.emettre(self.engager())
        depart, rangs = Barrier(4, timeout=10), []

        def imprimer():
            try:
                depart.wait()
                rangs.append(bons.imprimer(bon, None)[0].rang)
            except Exception as error:  # noqa: BLE001 - reported by the assertion
                rangs.append(repr(error))
            finally:
                connection.close()

        fils = [Thread(target=imprimer) for _ in range(4)]
        for fil in fils:
            fil.start()
        for fil in fils:
            fil.join(timeout=20)
        self.assertCountEqual(rangs, [1, 2, 3, 4])
