"""The mail settings of SyRH (payslips by email D1 to D5, D14; validation K1 to K3, K10, K11,
A1 to A4)."""

from cryptography.fernet import Fernet
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core import mail
from django.core.mail import EmailMessage, mailers
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.audit.models import EntreeAudit
from apps.audit.values import MASK

from . import messagerie
from .models import ParametresMessagerie
from .smtp_essai import ServeurEssai

LOCMEM = {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}
SYRH = {"default": {"BACKEND": "apps.core.messagerie.Backend", "OPTIONS": {"repli": LOCMEM}}}
CONSOLE = {"default": {"BACKEND": "apps.core.messagerie.Backend"}}
ENVIRONNEMENT = {
    "default": {
        "BACKEND": "apps.core.messagerie.Backend",
        "OPTIONS": {"repli": {"BACKEND": messagerie.SMTP, "OPTIONS": {"host": "smtp.example"}}},
    }
}
SECRET = "S3cr3t-mot-de-passe"
URL = "/api/messagerie/"


def client_de(*groupes):
    user = get_user_model().objects.create_user(
        f"u{get_user_model().objects.count()}", email="admin@arptc.example"
    )
    user.groups.set(Group.objects.filter(name__in=groupes))
    client = APIClient()
    client.force_authenticate(user)
    return client


def valeurs(serveur=None, **autres):
    return {
        "hote": "127.0.0.1",
        "port": serveur.port if serveur else 2525,
        "securite": "aucune",
        "utilisateur": "syrh@arptc.example",
        "mot_de_passe": SECRET,
        "expediteur_adresse": "syrh@arptc.example",
        "expediteur_nom": "SyRH ARPTC",
        **autres,
    }


@override_settings(MAILERS=SYRH, DEFAULT_FROM_EMAIL="SyRH <syrh@localhost>")
class MessagerieTests(TestCase):
    def setUp(self):
        self.admin = client_de("Administrateur système")

    def enregistrer(self, **autres):
        reponse = self.admin.put(URL, valeurs(**autres), format="json")
        self.assertEqual(reponse.status_code, 200, reponse.content)
        return reponse

    def test_k1_le_mot_de_passe_ne_revient_jamais(self):
        reponse = self.enregistrer()
        self.assertNotIn(SECRET, reponse.content.decode())
        self.assertTrue(reponse.json()["parametres"]["mot_de_passe_defini"])
        self.assertEqual(reponse.json()["source"], "syrh")
        lu = self.admin.get(URL)
        self.assertNotIn(SECRET, lu.content.decode())
        self.assertNotIn("mot_de_passe_chiffre", lu.content.decode())

    def test_a1_chiffre_et_dechiffre_par_une_ancienne_cle(self):
        ancienne = Fernet.generate_key().decode()
        with self.settings(SYRH_DOCUMENT_KEYS=[ancienne]):
            self.enregistrer()
        p = ParametresMessagerie.objects.get()
        self.assertNotIn(SECRET, p.mot_de_passe_chiffre)
        with self.settings(SYRH_DOCUMENT_KEYS=[Fernet.generate_key().decode(), ancienne]):
            self.assertEqual(messagerie.dechiffrer(p.mot_de_passe_chiffre), SECRET)
        with self.settings(SYRH_DOCUMENT_KEYS=[Fernet.generate_key().decode()]):
            with self.assertRaises(messagerie.MotDePasseIndechiffrable):
                messagerie.dechiffrer(p.mot_de_passe_chiffre)

    def test_a2_le_journal_d_audit_masque_le_mot_de_passe(self):
        self.enregistrer()
        self.enregistrer(mot_de_passe="autre-secret", hote="smtp.arptc.example")
        entrees = EntreeAudit.objects.filter(module="systeme")
        self.assertEqual(entrees.count(), 2)
        for entree in entrees:
            texte = str(entree.changements)
            self.assertNotIn(SECRET, texte)
            self.assertNotIn("autre-secret", texte)
        champs = {c["champ"]: c for c in entrees.order_by("pk").last().changements}
        self.assertEqual(champs["mot_de_passe_chiffre"]["apres"], MASK)
        self.assertEqual(champs["hote"]["apres"], "smtp.arptc.example")

    def test_a3_vide_garde_effacer_retire(self):
        self.enregistrer()
        chiffre = ParametresMessagerie.objects.get().mot_de_passe_chiffre
        self.enregistrer(mot_de_passe="")
        self.assertEqual(ParametresMessagerie.objects.get().mot_de_passe_chiffre, chiffre)
        reponse = self.enregistrer(mot_de_passe="", effacer_mot_de_passe=True)
        self.assertFalse(reponse.json()["parametres"]["mot_de_passe_defini"])

    def test_revenir_a_l_environnement(self):
        self.enregistrer()
        with self.settings(MAILERS=ENVIRONNEMENT):
            reponse = self.admin.delete(URL)
        self.assertIsNone(reponse.json()["parametres"])
        self.assertEqual(reponse.json()["source"], "environnement")
        self.assertFalse(ParametresMessagerie.objects.exists())

    def test_valeurs_refusees(self):
        reponse = self.admin.put(URL, valeurs(hote="", port=70000), format="json")
        self.assertEqual(reponse.status_code, 400)
        self.assertEqual(set(reponse.json()), {"hote", "port"})

    def test_k2_essai_accepte(self):
        with ServeurEssai("syrh@arptc.example", SECRET) as serveur:
            reponse = self.admin.post(
                URL + "essai/", valeurs(serveur, adresse="moi@arptc.example"), format="json"
            )
        self.assertEqual(reponse.json(), {"envoye": True, "message": "Envoyé à moi@arptc.example."})
        self.assertEqual(len(serveur.recus), 1)
        recu = serveur.recus[0].message
        self.assertEqual(recu["To"], "moi@arptc.example")
        self.assertEqual(recu["From"], "SyRH ARPTC <syrh@arptc.example>")
        self.assertFalse(ParametresMessagerie.objects.exists())

    def test_k2_essai_avec_le_mot_de_passe_enregistre(self):
        with ServeurEssai("syrh@arptc.example", SECRET) as serveur:
            self.enregistrer(serveur=serveur)
            reponse = self.admin.post(
                URL + "essai/",
                valeurs(serveur, mot_de_passe="", adresse="moi@arptc.example"),
                format="json",
            )
        self.assertTrue(reponse.json()["envoye"], reponse.json())

    def test_k3_mauvais_mot_de_passe(self):
        with ServeurEssai("syrh@arptc.example", "le-bon") as serveur:
            reponse = self.admin.post(
                URL + "essai/", valeurs(serveur, adresse="moi@arptc.example"), format="json"
            )
        corps = reponse.json()
        self.assertFalse(corps["envoye"])
        self.assertIn("refuse le compte ou le mot de passe", corps["message"])
        self.assertNotIn(SECRET, corps["message"])
        self.assertEqual(serveur.recus, [])

    def test_serveur_injoignable(self):
        with ServeurEssai() as serveur:
            port = serveur.port
        reponse = self.admin.post(
            URL + "essai/", valeurs(port=port, adresse="moi@arptc.example"), format="json"
        )
        self.assertFalse(reponse.json()["envoye"])
        self.assertIn("injoignable", reponse.json()["message"])

    def test_le_mot_de_passe_n_est_jamais_dans_un_message_d_erreur(self):
        reglages = messagerie.Reglages("h", 1, "aucune", "u", SECRET, "a@b.example", "")
        self.assertEqual(reglages.masquer(f"refus de u:{SECRET}@h"), f"refus de u:{MASK}@h")

    def test_k10_sans_parametres_l_environnement(self):
        EmailMessage("Sujet", "Texte", to=["a@arptc.example"]).send()
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].from_email, "SyRH <syrh@localhost>")

    def test_k11_a4_les_parametres_comptent_au_message_suivant(self):
        with ServeurEssai("syrh@arptc.example", SECRET) as serveur:
            EmailMessage("Avant", "Texte", to=["a@arptc.example"]).send()
            self.enregistrer(serveur=serveur)
            # The same process, without restarting: the next connection reads them (D5).
            with mailers.default as mailer:
                mailer.send_messages([EmailMessage("Après", "Texte", to=["a@arptc.example"])])
        self.assertEqual([m.subject for m in mail.outbox], ["Avant"])
        self.assertEqual(len(serveur.recus), 1)
        recu = serveur.recus[0].message
        self.assertEqual(recu["Subject"], "Après")
        self.assertEqual(recu["From"], "SyRH ARPTC <syrh@arptc.example>")

    def test_un_expediteur_choisi_est_garde(self):
        with ServeurEssai("syrh@arptc.example", SECRET) as serveur:
            self.enregistrer(serveur=serveur)
            EmailMessage("S", "T", "autre@arptc.example", ["a@arptc.example"]).send()
        self.assertEqual(serveur.recus[0].message["From"], "autre@arptc.example")

    @override_settings(MAILERS=CONSOLE)
    def test_d14_console(self):
        self.assertEqual(self.admin.get(URL).json()["source"], "console")


class AccesTests(TestCase):
    def test_seul_l_administrateur_systeme(self):
        for groupe in (
            "Rémunération",
            "Chef de service — Rémunération",
            "Direction RH",
            "Auditeur",
        ):
            client = client_de(groupe)
            with self.subTest(groupe):
                self.assertEqual(client.get(URL).status_code, 403)
                self.assertEqual(client.put(URL, valeurs(), format="json").status_code, 403)
                self.assertEqual(client.post(URL + "essai/", {}, format="json").status_code, 403)
        self.assertIn(APIClient().get(URL).status_code, (401, 403))
        self.assertEqual(client_de("Administrateur système").get(URL).status_code, 200)
