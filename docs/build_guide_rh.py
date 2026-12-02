# ruff: noqa: E501 -- long French content strings
"""Builds the HR test guide for Milestones 1 and 2, docs/test-guide/syrh-guide-rh-jalons-1-2.pdf.

Written for the Direction des Ressources Humaines, who test SyRH as users, not developers: the
demo accounts with their password and role first, then each feature they use, what it is for and
how to use it, step by step, with screenshots. Technical screens (Système, the administration
site, Design) are left out. In French, like every document sent to the ARPTC.

Like the other test guides, it prints the demo password read from the local demo-users.md, which
git ignores: the PDF lands in the ignored docs/test-guide/.

    uv run --no-project --with reportlab --with pillow python docs/build_guide_rh.py
"""

import sys
from datetime import date
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import (
    CondPageBreak,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_test_guide import (  # noqa: E402 -- the Milestone 1 builder, beside this file
    GREY,
    LIME,
    LIME_SOFT,
    PASSWORD,
    ROOT,
    URL,
    WIDTH,
    S,
    bullets,
    p,
    shot,
    table,
)

OUT = ROOT / "docs" / "test-guide" / "syrh-guide-rh-jalons-1-2.pdf"
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
        "octobre", "novembre", "décembre"]  # fmt: skip


def jour_fr(d: date) -> str:
    return f"{d.day} {MOIS[d.month - 1]} {d.year}"


def mono(text, size=7.5, bold=False):
    font = "Courier-Bold" if bold else "Courier"
    return Paragraph(f"<font name='{font}' size='{size}'>{text}</font>", S["cell"])


def boxed(rows, label_width=30 * mm):
    t = table(rows, [label_width, WIDTH - label_width], header=False, zebra=False)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, -1), LIME_SOFT),
                           ("FONTNAME", (0, 0), (0, -1), "Arial-Bold")]))  # fmt: skip
    return t


def etapes(items):
    """Numbered steps."""
    return [Paragraph(item, S["bullet"], bulletText=f"{i}.") for i, item in enumerate(items, 1)]


def fonction(titre, qui, intro, comment, verifier, illustration=None):
    """One feature: who uses it, what it is for, how to use it, what to check."""
    parts = [CondPageBreak(55 * mm), p(titre, "h2"),
             boxed([["Qui", qui]], 20 * mm), Spacer(1, 2 * mm), p(intro)]  # fmt: skip
    if comment:
        parts += [p("<b>Comment faire</b>"), *etapes(comment)]
    if verifier:
        parts += [Spacer(1, 1 * mm), p("<b>Ce que vous devez constater</b>"), *bullets(verifier)]
    if illustration:
        name, caption = illustration
        parts.append(shot(name, width=WIDTH * 0.74, crop_height=1290, caption=caption))
    return parts


# --- Comptes de test -----------------------------------------------------------------------------
# (identifiant, profil, agent et poste liés, ce que le compte fait dans ces deux jalons)

COMPTES = [
    ("demo.carriere", "Gestion de carrière", "Kanku Benjamin (ARPTC/0014/2021), attaché de bureau",
     "Engage les agents, dépose et joint les pièces, soumet les saisies. Modifie les référentiels (sauf les banques)."),
    ("demo.chef-bureau-carriere", "Gestion de carrière", "Kalala Henriette (ARPTC/0013/2019), cheffe de bureau",
     "Valide les saisies de demo.carriere."),
    ("demo.chef-carriere", "Chef de service — Gestion de carrière", "Nsimba Christine (ARPTC/0002/2008), cheffe de service",
     "Valide les saisies de la cheffe de bureau ; engage aussi."),
    ("demo.personnel", "Administration du personnel", "Tshibangu Didier (ARPTC/0007/2015), assistant",
     "Enregistre épouses, enfants et fins de qualité de dépendant ; joint leurs pièces ; soumet."),
    ("demo.chef-personnel", "Chef de service — Administration du personnel", "Mwamba Agnès (ARPTC/0015/2017), cheffe de service",
     "Valide les saisies de demo.personnel."),
    ("demo.direction", "Direction RH", "Mukendi Patrick (ARPTC/0001/2008), directeur",
     "Approuve engagements et promotions, suit toutes les saisies, règle les circuits, lit les coordonnées, importe les dossiers."),
    ("demo.remuneration", "Rémunération", "—", "Lit le dossier et le compte bancaire ; modifie les banques."),
    ("demo.chef-remuneration", "Chef de service — Rémunération", "—", "Comme demo.remuneration."),
    ("demo.social", "Social", "—", "Lit le dossier et les dépendants ; voit les pièces médicales."),
    ("demo.chef-social", "Chef de service — Social", "—", "Comme demo.social."),
    ("demo.formation", "Formation", "—", "Lit le dossier ; ne voit pas les pièces confidentielles."),
    ("demo.chef-formation", "Chef de service — Formation", "—", "Comme demo.formation."),
    ("demo.auditeur", "Auditeur", "—", "Lit tout, ne modifie rien ; consulte le journal d'audit."),
]  # fmt: skip

PAS_ENCORE = [
    "<b>Carrière, Présences, Paie, Social, Formation</b> dans le menu : ces modules arrivent aux jalons suivants ; ils ouvrent une page « pas encore développé ».",
    "<b>Mutations, promotions, intérims, suspensions et sorties</b> : jalon 3 (Gestion de carrière). Ils ne font pas partie de ce test.",
    "<b>Allocations familiales, prime de scolarité, bons de soins</b> : les jalons Paie et Social liront les dépendants enregistrés ici.",
    "<b>Notifications</b> dans l'application et par courriel : un jalon ultérieur. La carte « Enfants atteignant 25 ans » du tableau de bord en tient lieu.",
    "<b>Chiffres du tableau de bord</b> (effectifs, masse salariale…) : exemples, marqués <i>Données de démonstration</i>.",
    "<b>Mot de passe oublié</b> : pas de lien de réinitialisation ; l'administrateur fixe un nouveau mot de passe.",
]  # fmt: skip


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Arial", 7.5)
    canvas.setFillColor(GREY)
    canvas.drawString(18 * mm, 10 * mm, "SyRH — Guide de test RH · Jalons 1 et 2 · Données de démonstration")
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
    canvas.setStrokeColor(LIME)
    canvas.setLineWidth(2)
    canvas.line(18 * mm, A4[1] - 12 * mm, A4[0] - 18 * mm, A4[1] - 12 * mm)
    canvas.restoreState()


def build():
    story = [
        Spacer(1, 6 * mm),
        p("SyRH", "title"),
        p("Guide de test pour la Direction des Ressources Humaines", "subtitle"),
        p(f"Jalon 1 — les référentiels · Jalon 2 — le dossier de l'agent · {jour_fr(date.today())}", "smallgrey"),
        Spacer(1, 8 * mm),
        p("Ce guide vous permet d'essayer SyRH comme vous l'utiliserez : retrouver un agent et lire son dossier, "
          "engager un agent, déposer les pièces justificatives, faire valider chaque saisie par le supérieur, "
          "enregistrer l'épouse et les enfants, importer les dossiers existants, et tenir les listes de référence "
          "(organisation, grades, fonctions, pièces exigées…). Chaque fonctionnalité est décrite avec le profil qui "
          "l'utilise, la marche à suivre et ce que vous devez constater."),
        Spacer(1, 3 * mm),
        boxed([
            ["Adresse", f"<b>{URL}</b>"],
            ["Réseau", "Réseau local de l'ARPTC uniquement (bureau ou VPN)"],
            ["Navigateur", "Chrome, Edge, Firefox ou Safari récent ; Excel pour l'import des dossiers"],
            ["Comptes", "Un compte de démonstration par profil, tous avec le même mot de passe (section 1)"],
            ["Données", "Agents fictifs. Ajoutez et modifiez librement : les données peuvent être réinitialisées à tout moment et rien n'atteint de vrais dossiers."],
            ["Durée", "Environ deux heures pour tout le guide ; chaque section se fait seule."],
        ]),  # fmt: skip
        Spacer(1, 4 * mm),
        shot("01-login", width=WIDTH * 0.62, caption="La page de connexion."),
    ]

    # 1. Comptes
    story += [
        PageBreak(),
        p("1. Comptes de test", "h1"),
        p("Connectez-vous avec le compte du profil que vous voulez essayer. Le menu, ce que vous pouvez modifier et ce "
          "qui vous attend dans <b>Validations</b> dépendent du profil et du poste de l'agent auquel le compte est lié."),
    ]
    pw = Table([[p("Mot de passe de tous les comptes", "cellb"),
                 Paragraph(f"<font name='Courier-Bold' size='13'>{PASSWORD}</font>", S["cell"])]],
               colWidths=[56 * mm, WIDTH - 56 * mm])  # fmt: skip
    pw.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIME_SOFT), ("BOX", (0, 0), (-1, -1), 1, LIME),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7), ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]))  # fmt: skip
    story += [pw, Spacer(1, 4 * mm)]
    rows = [["Identifiant", "Mot de passe", "Profil", "Agent lié et poste", "Rôle dans ce test"]]
    for user, profil, agent, role in COMPTES:
        rows.append([mono(user, 6.6, bold=True), mono(PASSWORD, 6.6), profil, agent, role])
    story.append(table(rows, [42 * mm, 29 * mm, 28 * mm, 33 * mm, WIDTH - 132 * mm]))
    story += [
        Spacer(1, 3 * mm),
        p("Ces comptes sont partagés entre les testeurs : merci de ne pas changer leur mot de passe.", "small"),
        Spacer(1, 4 * mm),
        KeepTogether([p("Quelles sections pour quel service", "h2"),
        table([
            ["Service", "Sections à parcourir"],
            ["Gestion de carrière (attaché, chef de bureau, chef de service)", "2, 3, 4, 5, 6, 7"],
            ["Administration du personnel (assistant, chef de service)", "2, 4, 6, 7, 8"],
            ["Direction RH", "2, 4, 7, 9, 10"],
            ["Rémunération, Social, Formation", "2, 3 (lecture), 4, 6 (lecture), 8 (lecture)"],
            ["Audit interne", "2, 4, 10"],
        ], [105 * mm, WIDTH - 105 * mm])]),  # fmt: skip
    ]

    # 2. Premiers pas
    story += [PageBreak(), p("2. Premiers pas", "h1")]
    story += fonction(
        "2.1 Se connecter et se déconnecter", "Tous les profils",
        "Chaque utilisateur se connecte avec son identifiant et son mot de passe.",
        [f"Ouvrez <b>{URL}</b> ; saisissez l'identifiant et le mot de passe ; cliquez sur <b>Se connecter</b>.",
         "Pour vous déconnecter, cliquez sur votre nom en haut à droite, puis sur <b>Se déconnecter</b>."],
        ["Le <b>Tableau de bord</b> s'ouvre ; votre nom et votre profil apparaissent en haut à droite.",
         "Avec un mauvais mot de passe, un message rouge l'indique et rien ne s'ouvre.",
         "Un lien ouvert avant la connexion (par exemple la fiche d'un agent) s'affiche une fois connecté."],
    )
    story += fonction(
        "2.2 Le menu de votre profil", "Tous les profils",
        "Chaque profil ne voit que ses modules. Un module hors de votre profil reste fermé, même en tapant son adresse.",
        ["Connectez-vous avec deux comptes différents (par exemple demo.carriere puis demo.social) et comparez le menu.",
         f"Connecté en demo.social, tapez <b>{URL}/paie</b> dans la barre d'adresse."],
        ["Le menu suit le profil : Agents et Référentiels pour tous, puis le module du service.",
         "<b>Accès refusé</b> s'affiche pour la page Paie, avec un bouton pour revenir au tableau de bord."],
        ("16-access-denied", "Un module hors du profil : accès refusé."),
    )
    story += fonction(
        "2.3 Thème et petits écrans", "Tous les profils",
        "L'affichage s'adapte à vos préférences et à la taille de l'écran.",
        ["Utilisez les boutons soleil, lune et écran de la barre du haut.",
         "Rétrécissez la fenêtre du navigateur ou ouvrez SyRH sur une tablette."],
        ["Thème clair, sombre ou celui du système ; le choix est mémorisé dans ce navigateur.",
         "Le menu se réduit à des icônes ; le nom du module s'affiche au survol."],
    )

    # 3. Référentiels
    story += [PageBreak(), p("3. Les référentiels", "h1"),
              p("Les listes de référence sur lesquelles reposent les dossiers. Chaque liste garde son historique : "
                "une date permet de la voir telle qu'elle était n'importe quel jour.")]
    story += fonction(
        "3.1 Consulter les listes", "Tous les profils (lecture)",
        "Le module <b>Référentiels</b> présente dix onglets : Organisation, Sites, Classification, Fonctions, Types "
        "de contrat, Pièces justificatives, Sorties et suspensions, Banques, Paramètres et Circuits de validation.",
        ["Ouvrez <b>Référentiels → Organisation</b> ; dépliez les unités avec les flèches ou <b>Tout déplier</b>.",
         "Tapez un mot dans la zone de recherche (par exemple <i>contrôle</i>).",
         "Changez la date en haut de l'onglet (par exemple le 15/06/2024).",
         "Parcourez les autres onglets de la même façon."],
        ["L'arbre des directions, services et bureaux ; la recherche garde les unités trouvées et celles au-dessus.",
         "À une date passée, la liste est celle de ce jour-là (une unité fermée depuis réapparaît).",
         "<b>Classification</b> : catégories, grades et échelons. <b>Fonctions</b> : chaque fonction avec son niveau "
         "(directeur, chef de service, chef de bureau, attaché de bureau). <b>Pièces justificatives</b> : les pièces "
         "exigées pour chaque événement, obligatoires ou facultatives. <b>Paramètres</b> : âge de la retraite, durée "
         "de carrière, âge limite des enfants à charge."],
        ("08-organisation", "Référentiels → Organisation : la date, la recherche et l'arbre."),
    )
    story += fonction(
        "3.2 Modifier une liste", "Gestion de carrière (toutes les listes sauf les banques) ; Rémunération (les banques)",
        "Rien n'est jamais effacé : une ligne se corrige, se remplace à partir d'une date ou se ferme, et l'historique reste lisible.",
        ["Dans <b>Fonctions</b>, cliquez sur <b>Ajouter</b>, remplissez le code, le nom et la nature, puis <b>Enregistrer</b>.",
         "Dans le menu d'une ligne (trois points), choisissez <b>Corriger</b> pour rectifier une erreur de saisie.",
         "Choisissez <b>Remplacer à une date</b> pour un changement réel (un nouveau nom à partir du mois prochain).",
         "Choisissez <b>Fermer</b> pour retirer une ligne à partir d'une date.",
         "Dans <b>Organisation</b>, le <b>+</b> au bout d'une ligne ajoute une unité en dessous."],
        ["Un message confirme l'enregistrement ; une règle non respectée (code déjà utilisé…) est expliquée sous le champ.",
         "Après un remplacement, l'onglet affiche l'ancien nom aujourd'hui et le nouveau à partir de la date choisie.",
         "Remplacer une direction emporte ses services et bureaux : le formulaire annonce combien de lignes suivront.",
         "Fermer une unité qui a encore des unités ouvertes est refusé, en les nommant.",
         "Les profils en lecture seule (Social, Formation…) ne voient ni <b>Ajouter</b> ni le menu des lignes."],
        ("14r-edition-menu", "Le menu d'une ligne : Corriger, Remplacer à une date, Fermer."),
    )

    # 4. Agents
    story += [PageBreak(), p("4. Retrouver un agent et lire son dossier", "h1")]
    story += fonction(
        "4.1 La liste des agents", "Tous les profils qui ouvrent Agents",
        "La liste permet de retrouver un agent par son matricule, son nom, son service, sa fonction, son grade ou son statut, à une date donnée.",
        ["Ouvrez <b>Agents</b>.",
         "Dans <b>Matricule ou nom</b>, tapez <b>kalonji patrick</b>, puis <b>0005</b>.",
         "Choisissez un service dans <b>Service</b> (par exemple la Direction technique).",
         "Retirez <b>En activité</b> du filtre <b>Statut</b> et mettez <b>Situation au</b> au 01/01/2018.",
         "Cliquez sur <b>Effacer les filtres</b>. Essayez aussi la recherche <b>Rechercher un agent…</b> de la barre du haut."],
        ["La liste s'ouvre sur les agents <b>En activité</b> : matricule, nom, service, fonction, grade et échelon, statut.",
         "Majuscules et accents ne comptent pas ; le service inclut ses sous-unités ; le nombre d'agents se met à jour.",
         "À une date passée, chacun a son statut de ce jour-là : <b>À venir</b>, <b>En activité</b>, <b>Sans contrat en cours</b>."],
        ("31-agents", "La liste des agents et ses filtres."),
    )
    story += fonction(
        "4.2 La fiche de l'agent", "Tous les profils qui ouvrent Agents",
        "La fiche rassemble l'identité, le poste actuel, l'âge et l'ancienneté calculés, les dépendants et la chronologie "
        "de tous les événements du dossier. Ce que chacun voit dépend de son profil.",
        ["Ouvrez l'agent ARPTC/0001/2008 (Mukendi Kalonji Patrick) depuis la liste, connecté en demo.formation.",
         "Descendez jusqu'à la <b>Chronologie</b>.",
         "Reconnectez-vous en demo.direction, puis en demo.remuneration, et ouvrez le même agent.",
         "Cliquez sur <b>Imprimer</b>."],
        ["En-tête : nom, matricule, statut, âge, ancienneté, date d'engagement. Cartes <b>Poste actuel</b>, <b>Identité</b>, <b>Dépendants</b>, <b>Chronologie</b>.",
         "La chronologie liste les événements du plus récent au plus ancien, chacun avec <b>Complet</b> ou le nombre de pièces manquantes.",
         "La Direction RH voit en plus les <b>Coordonnées</b> (adresse, téléphones, contact d'urgence) et le <b>Compte bancaire</b> ; Rémunération voit le compte bancaire mais pas les coordonnées ; Formation ne voit ni l'un ni l'autre.",
         "L'impression produit une fiche A4 lisible, en thème clair."],
        ("40-fiche", "La fiche de l'agent."),
    )

    # 5. Engagement
    story += [PageBreak(), p("5. Engager un agent", "h1")]
    story += fonction(
        "5.1 Le formulaire d'engagement", "Gestion de carrière",
        "L'engagement crée en une fois l'identité, les coordonnées, le premier contrat et le premier poste de l'agent. "
        "Utilisez vos initiales dans les noms pour ne pas gêner les autres testeurs.",
        ["<b>Agents → Nouvel agent</b>. Étape 1 <b>Identité</b> : une personne fictive.",
         "Étape 2 <b>Coordonnées</b> (facultative), étape 3 <b>Contrat</b> : date du jour, type CDD.",
         "Étape 4 <b>Poste</b> : service, fonction, grade et échelon.",
         "Contrôlez le <b>Récapitulatif</b> et cliquez sur <b>Engager l'agent</b>."],
        ["Un matricule du type <b>AR/00nn/26</b> est proposé ; il peut être changé. Un matricule déjà attribué est refusé et le formulaire revient à l'étape concernée.",
         "Un type à durée déterminée demande sa date de fin ; seuls les services, fonctions et grades ouverts à la date du contrat sont proposés.",
         "Une identité proche d'un agent existant (même nom et date de naissance) est signalée : il faut confirmer qu'il s'agit bien d'un autre agent.",
         "Après l'enregistrement, la page des pièces de l'agent s'ouvre avec les pièces d'engagement à joindre ; l'agent est <b>Engagement à valider</b> tant que l'engagement n'est pas validé (section 7)."],
        ("37-engager-recap", "Le récapitulatif avant d'engager l'agent."),
    )

    # 6. Pièces
    story += [PageBreak(), p("6. Les pièces justificatives", "h1"),
              p("Aucun événement n'est validé sans sa pièce. Les pièces scannées (PDF, JPEG, PNG) se déposent dans le "
                "dossier de l'agent, puis se joignent aux événements qu'elles justifient.")]
    story += fonction(
        "6.1 Déposer et joindre une pièce", "Gestion de carrière, Administration du personnel",
        "Chaque événement (engagement, mariage, naissance…) exige certaines pièces, listées dans <b>Référentiels → Pièces justificatives</b>.",
        ["Depuis la fiche, cliquez sur <b>Pièces</b>. <b>Ajouter une pièce</b> : le type, un fichier PDF, <b>Déposer</b>.",
         "Dans <b>Événements et pièces exigées</b>, cliquez sur <b>Joindre</b> en face de la pièce demandée et choisissez le document.",
         "Essayez de déposer un fichier texte renommé en .pdf, puis deux fois le même PDF."],
        ["Une barre de progression, puis <b>Pièce déposée</b> ; le document apparaît avec son type, sa taille, sa date et son auteur.",
         "Une coche apparaît ; le nombre de pièces manquantes de l'événement diminue.",
         "SyRH lit le contenu du fichier : un faux PDF et un doublon sont refusés, avec la raison."],
        ("28-evenements-joindre", "Joindre une pièce déposée à l'événement qui l'exige."),
    )
    story += fonction(
        "6.2 Retirer une pièce ; pièces confidentielles", "Gestion de carrière, Administration du personnel ; tous en lecture",
        "Une pièce n'est jamais supprimée : elle se retire avec un motif et reste consultable. Certains types de pièces "
        "(certificat médical, pièce d'identité…) sont confidentiels et ne sont lus que par les profils désignés.",
        ["Retirez une pièce : icône œil rouge, un motif d'au moins 10 caractères, <b>Retirer</b>. Puis activez <b>Afficher les pièces retirées</b>.",
         "Ouvrez les pièces de ARPTC/0002/2008 (Nsimba Christine) en demo.social, puis en demo.formation."],
        ["La pièce retirée quitte la liste et l'événement redevient incomplet ; elle reste visible en grisé avec le motif, l'auteur et la date.",
         "Social voit le <b>Certificat médical</b> (avec un cadenas) ; Formation ne le voit pas, et une pièce confidentielle exigée s'affiche « Pièce confidentielle fournie », sans le fichier.",
         "Les profils en lecture ne voient ni <b>Ajouter une pièce</b> ni <b>Joindre</b>."],
    )

    # 7. Validation
    story += [PageBreak(), p("7. Le circuit de validation", "h1"),
              p("Qui saisit ne valide pas. Chaque engagement, épouse, enfant et fin de qualité de dépendant est une "
                "saisie qui passe par ces étapes :"),
              table([
                  ["Étape", "Qui", "Signification"],
                  ["<b>Brouillon</b>", "L'auteur", "Saisie en cours, pièces en cours de dépôt. Pas encore en vigueur."],
                  ["<b>Soumise</b>", "L'auteur soumet", "Toutes les pièces obligatoires sont jointes ; la saisie et ses pièces sont figées."],
                  ["<b>À approuver</b>", "Le directeur", "Seulement pour les types qui exigent l'approbation de la Direction RH (au départ : engagement et promotion)."],
                  ["<b>Validée</b>", "Le supérieur de l'auteur, puis le directeur si besoin", "En vigueur : statut, poste, grade, ancienneté, dépendants."],
                  ["<b>Rejetée</b>", "Le supérieur ou le directeur, avec un motif", "Retour à l'auteur, qui corrige et soumet de nouveau."],
              ], [28 * mm, 52 * mm, WIDTH - 80 * mm]),  # fmt: skip
              Spacer(1, 3 * mm),
              p("<b>Qui est le supérieur.</b> Selon la fonction : la saisie d'un attaché de bureau va au chef de son "
                "bureau, celle d'un chef de bureau au chef de service, celle d'un chef de service au directeur. Si un "
                "poste est vacant, la saisie monte d'un niveau. Dans les comptes de test :"),
              table([
                  ["Auteur", "Valide", "Approuve (engagement)"],
                  ["demo.carriere (attaché de bureau)", "demo.chef-bureau-carriere", "demo.direction"],
                  ["demo.chef-bureau-carriere (cheffe de bureau)", "demo.chef-carriere", "demo.direction"],
                  ["demo.chef-carriere (cheffe de service)", "demo.direction", "demo.direction (même clic)"],
                  ["demo.personnel (assistant)", "demo.chef-personnel", "— (les dépendants n'en demandent pas)"],
              ], [68 * mm, 52 * mm, WIDTH - 120 * mm])]  # fmt: skip
    story += fonction(
        "7.1 Soumettre une saisie", "L'auteur (Gestion de carrière, Administration du personnel)",
        "Une saisie part chez le supérieur quand l'auteur la soumet, toutes pièces jointes.",
        ["Sur la fiche de l'agent engagé en section 5, cliquez sur <b>Soumettre</b> dans la chronologie alors qu'une pièce obligatoire manque.",
         "Joignez toutes les pièces obligatoires (section 6), puis <b>Soumettre</b>.",
         "Ouvrez <b>Validations → Mes saisies</b>."],
        ["Le premier essai est refusé, en nommant les pièces manquantes.",
         "La saisie passe à <b>Soumise</b> ; ses pièces ne peuvent plus être jointes ni retirées.",
         "<b>Mes saisies</b> liste vos saisies et leur étape ; vous ne pouvez pas valider la vôtre."],
    )
    story += fonction(
        "7.2 Valider ou rejeter", "Le supérieur de l'auteur (chefs de bureau et de service, directeur)",
        "Le supérieur trouve dans <b>Validations → À valider</b> les saisies qui l'attendent ; le menu affiche leur nombre.",
        ["Connectez-vous en demo.chef-bureau-carriere et ouvrez <b>Validations</b>.",
         "Cliquez sur <b>Rejeter</b> et saisissez un motif (au moins 10 caractères).",
         "Reconnectez-vous en demo.carriere : corrigez si besoin et soumettez de nouveau.",
         "Revenez en demo.chef-bureau-carriere : <b>Valider</b>, puis confirmez."],
        ["Chaque ligne indique le type, l'agent, l'auteur et son unité, le temps d'attente et l'état des pièces.",
         "Une saisie rejetée revient chez l'auteur avec le motif, dans <b>Mes saisies</b> et sur la fiche.",
         "Une saisie validée quitte la liste ; un engagement part ensuite chez le directeur pour approbation.",
         "Une saisie qui ne vous concerne pas n'apparaît pas (par exemple chez demo.chef-carriere tant que la cheffe de bureau n'a pas validé)."],
        ("45-validations-a-valider", "Validations → À valider, chez une cheffe de bureau."),
    )
    story += fonction(
        "7.3 Approuver, suivre et régler les circuits", "Direction RH",
        "Le directeur approuve les types qui l'exigent, suit toutes les saisies en attente et décide quels types doivent passer par lui.",
        ["Connectez-vous en demo.direction : <b>Validations → À valider</b>, puis <b>Approuver</b> l'engagement.",
         "Ouvrez <b>Validations → Suivi</b>.",
         "Ouvrez <b>Référentiels → Circuits de validation</b> : désactivez l'approbation pour un type, puis réactivez-la."],
        ["Après approbation, l'agent passe <b>En activité</b> avec son service, son grade et son ancienneté.",
         "<b>Suivi</b> liste toutes les saisies en attente, où elles en sont (validation ou approbation), leur unité et depuis quand.",
         "Le réglage s'applique aux saisies soumises ensuite ; les autres profils peuvent lire cet onglet sans le modifier."],
        ("48-validations-suivi", "Validations → Suivi, à la Direction RH."),
    )

    # 8. Dépendants
    story += [PageBreak(), p("8. Les dépendants : épouse et enfants", "h1"),
              p("Les dépendants s'enregistrent sur pièce d'état civil et passent par la validation (section 7). "
                "Ils serviront plus tard aux allocations familiales et aux bons de soins.")]
    story += fonction(
        "8.1 Enregistrer l'épouse", "Administration du personnel (lecture pour les autres profils)",
        "Une épouse s'enregistre sur acte de mariage. L'époux d'une agente n'est pas pris en compte comme dépendant.",
        ["Connecté en demo.personnel, ouvrez ARPTC/0003/2010 (Ilunga Kasongo Jean-Pierre), carte <b>Dépendants</b> : <b>Ajouter l'épouse</b>.",
         "Essayez une date de mariage dans le futur, puis saisissez-la correctement et <b>Enregistrer</b>.",
         "Joignez l'<b>Acte de mariage</b> à l'événement Mariage (section 6) et <b>Soumettre</b>.",
         "Connecté en demo.chef-personnel, <b>Valider</b>."],
        ["Pour une agente (par exemple ARPTC/0004/2011, Mbuyi Esther), seul <b>Ajouter un enfant</b> est proposé.",
         "Une date impossible est refusée sous le champ ; l'épouse enregistrée apparaît en <b>Brouillon</b>, la chronologie montre <b>Mariage</b>.",
         "Sans l'acte de mariage, la soumission est refusée ; une fois validée, l'épouse apparaît sans étiquette d'état.",
         "Une seule épouse à la fois : <b>Ajouter l'épouse</b> disparaît tant qu'elle est à charge. <b>Corriger</b> n'apparaît que sur une saisie en brouillon ou rejetée."],
        ("51-conjoint-ajouter", "Ajouter l'épouse."),
    )
    story += fonction(
        "8.2 Enregistrer un enfant", "Administration du personnel (lecture pour les autres profils)",
        "Un enfant s'enregistre sur acte de naissance, pour un agent comme pour une agente, sans nombre maximum.",
        ["Connecté en demo.personnel, ouvrez ARPTC/0004/2011 (Mbuyi Esther) : <b>Ajouter un enfant</b> (nom, fille ou fils, date et lieu de naissance).",
         "Essayez un enfant né il y a plus de 25 ans.",
         "Joignez l'<b>Acte de naissance</b> à l'événement Naissance, <b>Soumettre</b> ; validez en demo.chef-personnel."],
        ["L'enfant apparaît en <b>Brouillon</b> avec son âge ; la chronologie montre <b>Naissance</b>.",
         "Un enfant de 25 ans révolus est refusé : il n'est plus à charge.",
         "Le même enfant déjà enregistré pour un autre agent est refusé, en nommant cet agent.",
         "Une fois validé, l'enfant apparaît sans étiquette d'état, les aînés en premier."],
        ("55-enfant-ajouter", "Ajouter un enfant."),
    )
    story += fonction(
        "8.3 Fin de la qualité de dépendant", "Administration du personnel ; Tableau de bord pour tous",
        "Le décès, le divorce ou le mariage d'un enfant mettent fin à la qualité de dépendant, sur pièce. "
        "L'enfant qui atteint 25 ans révolus n'est plus à charge sans aucune saisie.",
        ["Ouvrez le <b>Tableau de bord</b> : carte <b>Enfants atteignant 25 ans</b>.",
         "Ouvrez ARPTC/0001/2008 : <b>Fin de qualité</b> en face d'un enfant ; choisissez <b>Mariage de l'enfant</b> et une date.",
         "Joignez l'<b>Acte de mariage</b> à l'événement, <b>Soumettre</b>, puis validez en demo.chef-personnel.",
         "Ouvrez ARPTC/0005/2012 (Bahati Mugisha Josué)."],
        ["La carte liste les enfants qui atteignent 25 ans dans les 90 jours, avec leur parent et la date.",
         "Le formulaire ne propose que les motifs possibles (pas de divorce pour un enfant) et nomme la pièce à joindre ; une date impossible est refusée.",
         "Une fois la fin validée, l'enfant apparaît en grisé avec le motif et la date ; il compte jusqu'à la validation.",
         "L'épouse divorcée en 2021 apparaît en grisé « Fin : divorce le 12/03/2021 » et <b>Ajouter l'épouse</b> est de nouveau proposé."],
        ("59-fin-qualite-ajouter", "Fin de la qualité de dépendant : le formulaire nomme la pièce exigée."),
    )

    # 9. Import
    story += [PageBreak(), p("9. Importer les dossiers existants", "h1")]
    story += fonction(
        "9.1 Importer depuis un fichier Excel", "Direction RH",
        "Les agents existants, avec leurs contrats, postes, classements, épouses et enfants, se chargent depuis un modèle "
        "Excel téléchargé dans SyRH. Faites votre propre petit fichier : matricules commençant par AR/9 et vos initiales "
        "dans les noms. Un même fichier ne s'importe qu'une fois.",
        ["<b>Agents → Importer des dossiers</b>, <b>Télécharger le modèle</b> ; ouvrez-le dans Excel.",
         "Remplissez deux agents avec un contrat, un poste et un classement chacun, une épouse et un enfant. Glissez trois erreurs : un sexe <b>X</b>, un code d'unité inconnu, une épouse pour une agente.",
         "<b>Choisir le fichier</b>, <b>Vérifier</b>.",
         "Corrigez le fichier, choisissez-le de nouveau, <b>Vérifier</b>, puis <b>Importer</b>.",
         "Ouvrez un agent importé ; puis choisissez le même fichier une seconde fois."],
        ["Le modèle a six feuilles (Agents, Contrats, Affectations, Classements, Épouses, Enfants), une ligne d'exemple grisée et une feuille <b>Codes</b>.",
         "<b>Vérifier</b> liste chaque erreur avec sa feuille, son numéro de ligne (comme dans Excel) et sa colonne ; rien n'est enregistré.",
         "Sans erreur, SyRH annonce le nombre de lignes de chaque sorte ; <b>Importer</b> enregistre tout ou rien et l'import apparaît dans <b>Imports effectués</b>.",
         "L'agent importé est <b>En activité</b>, avec son historique et ses dépendants, sans étape de validation.",
         "Le même fichier est refusé : « Ce fichier a déjà été importé le … par … ». Les autres profils n'ont pas accès à cette page."],
        ("63-import-erreurs", "Vérifier : chaque erreur avec sa feuille, sa ligne et sa colonne."),
    )

    # 10. Audit
    story += fonction(
        "10. Le journal d'audit", "Audit interne, Direction RH",
        "Chaque création, modification, validation et retrait est enregistré avec son auteur, la date et les valeurs avant "
        "et après. Personne ne peut modifier ce journal.",
        ["Connectez-vous en demo.auditeur et ouvrez <b>Journal d'audit</b>.",
         "Filtrez par <b>Module</b>, <b>Auteur</b> (par exemple <i>carri</i>), <b>Action</b> et <b>Période</b> ; puis <b>Effacer les filtres</b>.",
         "Cliquez sur une ligne ; fermez le panneau avec Échap."],
        ["Les modifications faites pendant vos tests, de la plus récente à la plus ancienne, avec leur auteur.",
         "La liste se réduit selon les filtres, avec le nombre de lignes affiché.",
         "<b>Détail de l'entrée</b> montre chaque champ modifié, <b>Avant</b> et <b>Après</b>.",
         "Les profils Gestion de carrière, Administration du personnel et les autres services ne voient pas ce module."],
        ("19-audit-entry", "Le journal d'audit et le détail d'une modification."),
    )

    # 11-12. Pas encore, remarques
    story += [
        PageBreak(),
        p("11. Ce qui n'est pas dans ces deux jalons", "h1"),
        p("Ces éléments sont prévus plus tard ; merci de ne pas les signaler comme des anomalies."),
        *bullets(PAS_ENCORE),
        Spacer(1, 6 * mm),
        p("12. Vos remarques", "h1"),
        p("Pour chaque anomalie, ou tout ce qui vous paraît faux, peu clair ou manquant : la section, le compte "
          "utilisé, ce que vous avez fait, ce que vous avez constaté et ce que vous attendiez. Une capture d'écran "
          "aide beaucoup. Les remarques sur le vocabulaire et les règles de gestion (pièces exigées, âges, circuits) "
          "sont aussi utiles que les anomalies."),
    ]
    notes = [["Section", "Compte", "Ce que vous avez constaté, et ce que vous attendiez"]] + [["", "", ""] for _ in range(12)]
    t = table(notes, [18 * mm, 36 * mm, WIDTH - 54 * mm], zebra=False)
    t.setStyle(TableStyle([("ROWBACKGROUNDS", (0, 1), (-1, -1), [None]),
                           ("TOPPADDING", (0, 1), (-1, -1), 11), ("BOTTOMPADDING", (0, 1), (-1, -1), 11)]))  # fmt: skip
    story += [t, Spacer(1, 4 * mm), KeepTogether([
        boxed([["Testeur", ""], ["Service", ""], ["Date", ""]], 24 * mm)])]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=18 * mm, bottomMargin=18 * mm,
                            title="SyRH — Guide de test RH, jalons 1 et 2", author="SyRH")  # fmt: skip
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    build()
