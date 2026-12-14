# ruff: noqa: E501 -- long French content strings
"""Builds the HR test guide for Milestones 3, 4 and 5, docs/test-guide/syrh-guide-rh-jalons-3-4-5.pdf.

Written for the Direction des Ressources Humaines, like docs/build_guide_rh.py (Milestones 1 and 2),
but organised by process: the rule SyRH applies, who enters and who validates, a worked example to
follow, then the points the DRH is asked to confirm. A sign-off table closes the guide.

Like the other test guides, it prints the demo password read from the local demo-users.md, which
git ignores: the PDF lands in the ignored docs/test-guide/.

    uv run --no-project --python 3.12 --with reportlab --with pillow python docs/build_guide_rh_3_5.py
"""

import sys
from datetime import date
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_guide_rh import boxed, etapes, jour_fr, mono  # noqa: E402 -- the Milestone 1-2 builder
from build_test_guide import (  # noqa: E402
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

OUT = ROOT / "docs" / "test-guide" / "syrh-guide-rh-jalons-3-4-5.pdf"
CASE = "<font name='ArialUni'>☐</font>"
VALIDATIONS = []  # (number, process) of each processus(), for the sign-off table

COMPTES = [
    ("demo.carriere", "Gestion de carrière", "Kanku Benjamin, attaché de bureau",
     "Enregistre promotions, mutations, intérims, suspensions, sorties, sanctions ; modifie les référentiels."),
    ("demo.chef-bureau-carriere", "Gestion de carrière", "Kalala Henriette, cheffe de bureau", "Valide les saisies de demo.carriere."),
    ("demo.chef-carriere", "Chef de service — Gestion de carrière", "Nsimba Christine, cheffe de service", "Valide les saisies de la cheffe de bureau, ou à sa place en cas d'absence de longue durée."),
    ("demo.personnel", "Administration du personnel", "Tshibangu Didier, assistant",
     "Enregistre absences, congés, heures supplémentaires, stagiaires et journaliers ; soumet les relevés."),
    ("demo.chef-personnel", "Chef de service — Administration du personnel", "Mwamba Agnès, cheffe de service", "Valide les saisies de demo.personnel."),
    ("demo.direction", "Direction RH", "Mukendi Patrick, directeur", "Approuve promotions, sorties, sanctions et dépassements ; suit les alertes."),
    ("demo.remuneration", "Rémunération", "—", "Lit les relevés transmis à la paie, les primes de stage et les montants des journaliers."),
    ("demo.social", "Social", "—", "Lit les absences et les certificats médicaux ; ne voit pas les sanctions."),
    ("demo.formation", "Formation", "—", "Lit les dossiers, sans les pièces confidentielles ni les sanctions."),
    ("demo.auditeur", "Auditeur", "—", "Lit les sanctions, les présences, les retraites et le journal d'audit."),
]  # fmt: skip

PAS_ENCORE = [
    "<b>Montants de la paie</b> (retenues, majorations, rappels, décompte final) : jalon 6. Ici, SyRH prépare les jours et les heures.",
    "<b>Allocations, soins médicaux, formation</b> : jalons 7 et 8.",
    "<b>Avenants et renouvellements de contrat</b> : saisis pour l'instant par l'administrateur.",
    "<b>Courriels</b> : le serveur de test n'envoie pas encore de vrais messages ; les alertes se lisent dans SyRH.",
    "<b>Remplacement d'un valideur absent quelques jours</b> : il passe par un intérim enregistré.",
    "<b>Absences saisies par mois</b> : elles se valident une par une.",
    "<b>Modèles de documents modifiables</b> (attestation de stage…) : jalon 9.",
    "<b>Chiffres du tableau de bord</b> : exemples, sauf la carte <b>Mes alertes</b>.",
]  # fmt: skip


def processus(numero, titre, regle, circuit, comment, constater, confirmer, illustration=None):
    """One process: its rule and circuit, a worked example, what the DRH confirms."""
    VALIDATIONS.append((numero, titre))
    parts = [p(f"{numero} {titre}", "h2"),
             boxed([["La règle", regle], ["Le circuit", circuit]], 22 * mm), Spacer(1, 2 * mm),
             p("<b>Comment faire</b>"), *etapes(comment), Spacer(1, 1 * mm),
             p("<b>Ce que vous devez constater</b>"), *bullets(constater)]  # fmt: skip
    if illustration:
        name, caption = illustration
        image = shot(name, width=WIDTH * 0.62, crop_height=1290, caption=caption)
        # A KeepTogether inside another has no known height and always breaks the page: unpack it.
        parts += image._content if isinstance(image, KeepTogether) else [image]
    questions = "<br/>".join(f"• {q}" for q in confirmer)
    t = Table([[p("À confirmer par la DRH", "cellb"), p(questions, "cell"),
                p(f"{CASE} Conforme<br/>{CASE} À adapter", "cell")]],
              colWidths=[30 * mm, WIDTH - 56 * mm, 26 * mm])  # fmt: skip
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIME_SOFT), ("BOX", (0, 0), (-1, -1), 0.8, LIME),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]))  # fmt: skip
    return [KeepTogether([*parts, Spacer(1, 2 * mm), t])]


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Arial", 7.5)
    canvas.setFillColor(GREY)
    canvas.drawString(18 * mm, 10 * mm, "SyRH — Guide de test RH · Jalons 3, 4 et 5 · Données de démonstration")
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
    canvas.setStrokeColor(LIME)
    canvas.setLineWidth(2)
    canvas.line(18 * mm, A4[1] - 12 * mm, A4[0] - 18 * mm, A4[1] - 12 * mm)
    canvas.restoreState()


def introduction():
    pw = Table([[p("Mot de passe de tous les comptes", "cellb"),
                 Paragraph(f"<font name='Courier-Bold' size='13'>{PASSWORD}</font>", S["cell"])]],
               colWidths=[56 * mm, WIDTH - 56 * mm])  # fmt: skip
    pw.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIME_SOFT), ("BOX", (0, 0), (-1, -1), 1, LIME),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7), ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]))  # fmt: skip
    rows = [["Identifiant", "Mot de passe", "Profil", "Agent lié et poste", "Rôle dans ce test"]]
    for user, profil, agent, role in COMPTES:
        rows.append([mono(user, 6.6, bold=True), mono(PASSWORD, 6.6), profil, agent, role])
    return [
        Spacer(1, 6 * mm),
        p("SyRH", "title"),
        p("Guide de test pour la Direction des Ressources Humaines", "subtitle"),
        p(f"Jalon 3 — la carrière · Jalon 4 — les alertes · Jalon 5 — l'administration du personnel · {jour_fr(date.today())}", "smallgrey"),
        Spacer(1, 8 * mm),
        p("Ce guide montre comment SyRH conduit vos processus, pour que vous puissiez les valider : la vie de l'agent "
          "après son engagement, les échéances à ne pas manquer, les absences et les congés, les heures supplémentaires, "
          "les stagiaires et les journaliers. Pour chaque processus : la règle appliquée, qui saisit et qui valide, un "
          "exemple à dérouler, puis les points à confirmer. Cochez <b>Conforme</b> si SyRH travaille comme vous, "
          "<b>À adapter</b> sinon, et notez ce qui doit changer à la dernière section."),
        Spacer(1, 3 * mm),
        boxed([
            ["Adresse", f"<b>{URL}</b>"],
            ["Réseau", "Réseau local de l'ARPTC uniquement (bureau ou VPN)"],
            ["Navigateur", "Chrome, Edge, Firefox ou Safari récent ; un petit fichier PDF quelconque pour tenir lieu de pièce"],
            ["Données", "Agents fictifs, chargés par l'équipe du projet juste avant le test. Rien n'atteint de vrais dossiers."],
            ["Durée", "Environ trois heures ; une heure et quart pour la carrière, une demi-heure pour les alertes, le reste pour le personnel."],
        ]),  # fmt: skip
        Spacer(1, 4 * mm),
        KeepTogether([p("Quelles sections pour quel service", "h2"), table([
            ["Service", "Sections à parcourir"],
            ["Gestion de carrière", "2, 3, 4"],
            ["Administration du personnel", "2, 4, 5, 6, 7"],
            ["Direction RH", "Toutes ; à remplir : section 9"],
            ["Rémunération", "2, 6 (lecture), 7 (primes et montants)"],
            ["Social, Formation, Audit interne", "2, 3.8 et 5.1 (confidentialité), 6.3 (audit)"],
        ], [80 * mm, WIDTH - 80 * mm])]),
        Spacer(1, 4 * mm),
        shot("66-fiche-carriere", width=WIDTH * 0.6, crop_height=1290, caption="La carte Carrière de la fiche d'un agent."),
        PageBreak(),
        p("1. Comptes de test", "h1"),
        p("Connectez-vous avec le compte du profil que vous voulez essayer. Le plus simple est de vous répartir les "
          "rôles : une personne saisit, son supérieur valide, la Direction RH approuve."),
        pw,
        Spacer(1, 4 * mm),
        table(rows, [42 * mm, 29 * mm, 28 * mm, 33 * mm, WIDTH - 132 * mm]),
        Spacer(1, 2 * mm),
        p("Ces comptes sont partagés entre les testeurs : merci de ne pas changer leur mot de passe.", "small"),
        PageBreak(),
        p("2. Le parcours d'une saisie", "h1"),
        p("Tous les processus de ce guide suivent le même chemin, déjà vu au jalon 2. Une saisie n'a d'effet que "
          "lorsqu'elle est <b>Validée</b>."),
        *etapes([
            "<b>Saisir</b> : l'agent du service enregistre l'événement ; il est en <b>Brouillon</b> et peut être corrigé.",
            "<b>Joindre la pièce</b> : bouton <b>Pièces</b> de la fiche, <b>Ajouter une pièce</b>, puis <b>Joindre</b> en face de l'événement. Pour une absence, des heures ou un stage, le fichier se choisit dans le formulaire.",
            "<b>Soumettre</b> : dans la Chronologie de la fiche. Sans la pièce obligatoire, SyRH refuse et la nomme.",
            "<b>Valider ou rejeter</b> : le supérieur de celui qui a saisi ouvre <b>Validations</b>. Un rejet demande un motif et renvoie la saisie à son auteur.",
            "<b>Approuver</b> : la Direction RH intervient en plus dans les cas du tableau.",
        ]),
        Spacer(1, 2 * mm),
        table([
            ["Processus", "Pièce", "Supérieur", "Direction RH"],
            ["Promotion (changement de grade)", "Décision", "Valide", "<b>Approuve</b>"],
            ["Avancement d'échelon", "Aucune", "Valide", "—"],
            ["Mutation, changement de fonction, intérim", "Décision", "Valide", "—"],
            ["Disponibilité, détachement, reprise de service", "Décision", "Valide", "—"],
            ["Sortie", "Selon le motif", "Valide", "<b>Approuve</b>"],
            ["Sanction", "Décision", "Valide", "<b>Approuve</b>"],
            ["Distinction", "Décision", "Valide", "—"],
            ["Absence, congé", "Selon le type", "Valide", "Au-delà du solde de congé ou de six mois de maladie"],
            ["Heures supplémentaires", "Autorisation signée", "Valide", "Au-delà du plafond mensuel"],
            ["Relevés mensuels, stages, journaliers", "Aucune pièce imposée", "Valide", "—"],
        ], [66 * mm, 34 * mm, 24 * mm, WIDTH - 124 * mm]),
        Spacer(1, 2 * mm),
        p("Ces réglages se changent sans développement dans <b>Référentiels → Circuits de validation</b> et "
          "<b>Pièces justificatives</b>. Vos remarques sur ce tableau sont donc particulièrement utiles."),
        shot("45-validations-a-valider", width=WIDTH * 0.7, crop_height=1290, caption="Validations : ce qui attend votre décision."),
    ]  # fmt: skip


def carriere():
    story = [PageBreak(), p("3. La carrière de l'agent (jalon 3)", "h1"),
             p("Tout se fait depuis la fiche de l'agent, carte <b>Carrière</b>. Saisissez en <b>demo.carriere</b>, validez en "
               "<b>demo.chef-bureau-carriere</b>, approuvez en <b>demo.direction</b>.")]  # fmt: skip
    story += processus(
        "3.1", "Promotion et avancement d'échelon",
        "Une promotion change le grade et exige une décision. Un avancement change l'échelon dans le même grade, sans décision. On ne peut que monter.",
        "Gestion de carrière saisit ; la cheffe de bureau valide ; la Direction RH approuve les promotions seulement.",
        ["Ouvrez AR/0105/21 (Mavinga Ruth) et cliquez sur <b>Nouveau classement</b>.",
         "Effet au 01/11/2026, grade AT1, échelon 1, référence et date de la décision ; <b>Enregistrer</b>. Joignez la Décision et soumettez.",
         "Validez, puis approuvez.",
         "Enregistrez ensuite un avancement à l'échelon 2 au 01/12/2026, et validez-le."],
        ["Seuls les classements supérieurs à l'actuel sont proposés.",
         "L'agent garde son ancien grade jusqu'à l'approbation ; un seul changement à la fois peut être en cours.",
         "L'avancement entre en vigueur dès la validation de la cheffe de bureau ; l'historique garde chaque étape."],
        ["La Direction RH approuve les promotions, pas les avancements d'échelon.", "Aucune décision n'est exigée pour un avancement.", "La rétrogradation n'est pas prévue."],
        ("67-classement-ajouter", "Nouveau classement : le nouveau grade et sa décision."),
    )  # fmt: skip
    story += processus(
        "3.2", "Mutation et changement de fonction",
        "L'unité, la fonction ou les deux changent à une date, par décision. Un poste de responsabilité n'a qu'un titulaire.",
        "Gestion de carrière saisit ; la cheffe de bureau valide.",
        ["Sur AR/0105/21, cliquez sur <b>Nouvelle affectation</b>, avec effet hier.",
         "Essayez d'abord le bureau DRH-CAR-GES avec la fonction <b>Chef de bureau</b>.",
         "Choisissez ensuite DAF-LOG et <b>Secrétaire de direction</b> ; enregistrez, joignez la Décision, soumettez, validez."],
        ["Le premier essai est refusé : le poste est occupé par Kalala Henriette, dont il faut d'abord enregistrer la mutation.",
         "Après validation, le poste actuel change ; l'ancien reste dans l'historique.",
         "Dans la liste des agents, <b>Situation au</b> une date passée montre l'ancien poste."],
        ["Une mutation s'arrête au supérieur, sans approbation de la Direction RH.", "Un seul titulaire par poste de directeur, chef de service ou chef de bureau."],
    )  # fmt: skip
    story += processus(
        "3.3", "Intérim",
        "Un agent tient un poste de responsabilité pendant une période, en gardant le sien. Pendant l'intérim, il valide à la place du titulaire.",
        "Gestion de carrière saisit, avec une décision ; la cheffe de bureau valide.",
        ["Ouvrez ARPTC/0004/2011 (Mbuyi Esther), puis ARPTC/0003/2010 (Ilunga Jean-Pierre).",
         "Sur AR/0103/18 (Lukusa Rebecca), <b>Nouvel intérim</b> : DRH-SOC, Chef de service, d'aujourd'hui à dans 20 jours. Joignez, soumettez, validez."],
        ["Mbuyi assure l'intérim de la Direction technique ; la fiche d'Ilunga indique qu'il est remplacé.",
         "Le formulaire nomme le titulaire remplacé, ou indique que le poste est vacant. Deux intérims du même poste ne se chevauchent pas.",
         "L'intérim s'arrête de lui-même à son dernier jour ; une alerte le rappelle avant."],
        ["L'intérimaire reçoit les validations du titulaire, qui ne les a plus pendant ce temps.", "Seuls les postes de responsabilité ont un intérim."],
    )  # fmt: skip
    story += processus(
        "3.4", "Mise en disponibilité, détachement et reprise de service",
        "Valeurs de démonstration : une disponibilité dure 24 mois au plus et se renouvelle une fois. L'agent reste suspendu jusqu'à l'enregistrement de sa reprise, même si la date prévue est passée.",
        "Gestion de carrière saisit, avec une décision ; la cheffe de bureau valide.",
        ["Sur AR/0101/16 (Kasongo Patience), <b>Nouvelle suspension</b> : Mise en disponibilité, d'aujourd'hui à dans un an. Joignez, soumettez, validez.",
         "Sur ARPTC/0010/2020 (Ngalula), cliquez sur <b>Renouveler</b> et essayez d'enregistrer.",
         "Sur ARPTC/0008/2016 (Kahindo), enregistrez la <b>Reprise de service</b> à la date du jour ; joignez, soumettez, validez."],
        ["Kasongo passe <b>En disponibilité</b> ; le filtre <b>Statut</b> de la liste la retrouve.",
         "Le second renouvellement de Ngalula est refusé : la limite est atteinte.",
         "Kahindo portait <b>Reprise attendue</b> ; après validation, elle est <b>En activité</b>."],
        ["Les durées maximales et le nombre de renouvellements de chaque position.", "La reprise s'enregistre toujours, elle n'est jamais automatique."],
        ("75-fiche-positions", "Les positions de l'agent : périodes, renouvellement et reprise."),
    )  # fmt: skip
    story += processus(
        "3.5", "Ancienneté",
        "L'ancienneté est calculée, jamais saisie. La disponibilité en est retirée ; le détachement compte. L'annuité tombe à la date anniversaire.",
        "Aucune saisie : le calcul suit les contrats et les suspensions validés.",
        ["Comparez ARPTC/0013/2019 (Kalala), ARPTC/0010/2020 (Ngalula) et ARPTC/0008/2016 (Kahindo)."],
        ["Kalala : ancienneté complète et <b>Prochaine annuité le</b> 1<super>er</super> mars.",
         "Ngalula : <b>dont … jours non comptés</b> et <b>Annuité suspendue</b>.",
         "Kahindo : rien n'est retiré pour son détachement."],
        ["Disponibilité non comptée, détachement compté."],
    )  # fmt: skip
    story += processus(
        "3.6", "Sortie de l'agent",
        "Chaque motif (retraite, démission, décès, licenciement…) a sa pièce. La sortie ferme le dossier à partir du dernier jour de service.",
        "Gestion de carrière saisit ; la cheffe de bureau valide ; la Direction RH approuve.",
        ["Sur AR/0104/19 (Ngoy Samuel), <b>Enregistrer la sortie</b> : motif <b>Décès</b>, dernier jour hier, avec une décision.",
         "Lisez le bloc <b>Sortie</b>, puis <b>Corriger</b> le motif en <b>Démission</b>.",
         "Joignez la Lettre de démission, soumettez, validez, approuvez.",
         "Dans <b>Agents</b>, cherchez-le, puis choisissez le statut <b>Sorti</b>."],
        ["Pour un décès, SyRH liste les ayants droit : l'épouse et l'enfant à charge.",
         "L'agent reste en activité jusqu'à l'approbation, puis devient <b>Sorti</b> et quitte la liste par défaut.",
         "Son ancienneté s'arrête, plus rien ne se saisit après son départ et son compte SyRH, s'il en a un, est bloqué."],
        ["La liste des motifs et la pièce exigée pour chacun, en particulier la démission.", "La Direction RH approuve chaque sortie."],
        ("79-fiche-sortie", "Un agent sorti : statut, date et bloc Sortie."),
    )  # fmt: skip
    story += processus(
        "3.7", "Prévision des départs à la retraite",
        "Départ à 65 ans ou après 30 ans de carrière, à la première des deux dates. SyRH retient la veille de l'anniversaire.",
        "Consultation : tous les profils qui ouvrent Agents.",
        ["En <b>demo.direction</b>, ouvrez <b>Retraites</b>.",
         "Changez l'<b>Horizon</b> (1 à 15 ans), le <b>Service</b> et le <b>Motif</b>, puis <b>Exporter (Excel)</b>."],
        ["Les départs <b>En retard</b> d'abord, puis année par année, avec leur nombre.",
         "Ilunga part dans environ trois mois, Lokwa dans environ un an.",
         "<b>Données incomplètes</b> signale un dossier sans contrat."],
        ["65 ans ou 30 ans de carrière, à la première des deux dates.", "La date retenue est la veille de l'anniversaire."],
        ("81-retraites", "Les départs prévus, année par année."),
    )  # fmt: skip
    story += processus(
        "3.8", "Sanctions et distinctions",
        "Une sanction se prend par décision. Selon le type, elle porte une retenue (taux et nombre de mois) et une période. Elle ne change pas le statut de l'agent.",
        "Gestion de carrière saisit ; la cheffe de bureau valide ; la Direction RH approuve les sanctions, pas les distinctions.",
        ["Ouvrez ARPTC/0005/2012 (Bahati), <b>Sanctions et distinctions</b>.",
         "Sur AR/0103/18, <b>Nouvelle sanction</b> : Mise à pied, effet il y a trois jours, dernier jour dans deux jours, 50 % pendant un mois, décision datée d'avant l'effet. Joignez, soumettez, validez, approuvez.",
         "Ajoutez une <b>Nouvelle distinction</b> : Prime exceptionnelle de 250 000 FC. Joignez, soumettez, validez.",
         "Ouvrez la même fiche en <b>demo.social</b>, puis en <b>demo.auditeur</b>."],
        ["Le formulaire ne demande que ce que le type exige.",
         "Social voit la distinction, pas la sanction. L'auditeur voit les deux."],
        ["La liste des sanctions et distinctions, et leurs règles.", "Qui lit les sanctions : Gestion de carrière, Direction RH, Audit.", "Faut-il classer la décision de sanction parmi les pièces confidentielles ? Aujourd'hui, elle reste visible dans les Pièces de l'agent.", "Une prime exceptionnelle s'arrête au supérieur."],
        ("83-fiche-sanctions", "Les sanctions et distinctions d'un agent."),
    )  # fmt: skip
    return story


def alertes():
    story = [PageBreak(), p("4. Les alertes (jalon 4)", "h1"),
             p("Chaque matin à 6 h, SyRH cherche les échéances qui approchent et prévient les services concernés. "
               "Une alerte se ferme d'elle-même quand la situation est réglée et validée.")]  # fmt: skip
    story += [
        KeepTogether([table([
            ["Échéance", "Délais (jours avant)", "Destinataires, avec leurs chefs de service"],
            ["Fin de période d'essai", "30, 15", "Gestion de carrière, Direction RH"],
            ["Fin de contrat", "90, 30", "Gestion de carrière, Direction RH"],
            ["Départ à la retraite", "365, 180, 90", "Gestion de carrière, Direction RH"],
            ["Fin de suspension", "30, 15", "Gestion de carrière, Direction RH"],
            ["Fin d'intérim", "30, 7", "Gestion de carrière, Direction RH"],
            ["Enfant atteignant la limite d'âge", "90, 30", "Administration du personnel, Direction RH"],
            ["Limite de congé de maladie (six mois)", "30", "Administration du personnel, Direction RH"],
            ["Fin de stage", "30, 7", "Administration du personnel, Direction RH"],
            ["Retour de congé de maternité", "15", "Administration du personnel"],
            ["Congés de maladie répétés (3 en 12 mois)", "Dès le constat", "Direction RH"],
        ], [68 * mm, 38 * mm, WIDTH - 106 * mm])]),
        Spacer(1, 3 * mm),
    ]  # fmt: skip
    story += processus(
        "4.1", "Les échéances suivies et leurs destinataires",
        "Une alerte s'ouvre à chaque délai du tableau ci-dessus. La même échéance peut donc apparaître plusieurs fois.",
        "Aucune saisie ni validation : chaque profil lit les alertes de son domaine.",
        ["Ouvrez <b>Alertes</b> en demo.carriere, puis en demo.personnel, puis en demo.direction.",
         "Comparez avec le tableau ; cliquez sur le nom d'une personne pour ouvrir son dossier."],
        ["Chaque ligne donne l'échéance, les jours restants, la personne, l'objet et le délai atteint.",
         "La Direction RH suit tout, sauf le retour de maternité ; elle seule voit les congés de maladie répétés.",
         "Rémunération et Social ne reçoivent pas d'alerte et n'ont pas ce menu."],
        ["Les délais et les destinataires du tableau.", "Faut-il suivre d'autres échéances ?"],
    )  # fmt: skip
    story += processus(
        "4.2", "Être prévenu et suivre ses alertes",
        "Une alerte est <b>Nouvelle</b> jusqu'à ce que vous la marquiez comme vue. Ce suivi est personnel : il ne change rien pour vos collègues.",
        "Chaque destinataire ; le résumé quotidien par courriel se désactive dans <b>Mes préférences</b>.",
        ["En demo.direction, regardez la cloche en haut de l'écran, ouvrez-la et cliquez sur une alerte.",
         "Dans <b>Alertes</b>, utilisez <b>Marquer comme vue</b>, puis <b>Tout marquer comme vu</b>.",
         "Regardez la carte <b>Mes alertes</b> du tableau de bord, puis <b>Mes préférences</b> sous votre nom."],
        ["Le nombre de la cloche diminue ; les alertes vues restent dans la liste tant que la situation n'est pas réglée.",
         "Le tableau de bord montre les cinq échéances les plus proches."],
        ["Un courriel par jour au plus, seulement s'il y a de nouvelles alertes."],
        ("94-cloche", "La cloche : les nouvelles alertes d'abord."),
    )  # fmt: skip
    story += processus(
        "4.3", "Régler une échéance et changer les délais",
        "L'alerte se ferme au calcul suivant, quand la saisie qui règle la situation est validée. Une saisie en attente ne suffit pas.",
        "Administration du personnel ou Gestion de carrière saisit ; le supérieur valide. Les délais se règlent dans <b>Référentiels → Alertes</b> (Gestion de carrière).",
        ["En demo.personnel, sur ARPTC/0003/2010 (Ilunga), <b>Fin de qualité</b> pour sa fille Esther : Mariage de l'enfant, il y a deux jours. Joignez l'Acte de mariage, soumettez ; validez en demo.chef-personnel.",
         "Le lendemain (ou après un calcul lancé par l'équipe du projet), choisissez <b>Résolues</b> dans <b>Alertes</b>.",
         "En demo.carriere, ouvrez <b>Référentiels → Alertes</b> et regardez les délais et profils d'un type, sans enregistrer."],
        ["Les alertes d'Esther sont résolues ; celle de son frère David reste ouverte.",
         "Les délais, les destinataires et l'activation de chaque alerte se changent sans développement."],
        ["La Gestion de carrière règle les délais de toutes les alertes."],
    )  # fmt: skip
    return story


def personnel():
    story = [PageBreak(), p("5. Absences et congés (jalon 5)", "h1"),
             p("Saisissez en <b>demo.personnel</b>, validez en <b>demo.chef-personnel</b>. Un agent est présent sauf si "
               "une absence est enregistrée : SyRH n'a pas de pointage.")]  # fmt: skip
    story += processus(
        "5.1", "Enregistrer une absence",
        "Sept types : congé annuel, congé de circonstance, maladie, maternité, mission, absence autorisée, absence injustifiée. Chaque type fixe sa pièce et son effet sur la paie.",
        "Administration du personnel saisit ; la cheffe de service valide.",
        ["Sur AR/0103/18 (Lukusa Rebecca), <b>Ajouter une absence</b> : Maladie, d'il y a six jours à il y a deux jours, sans certificat. Essayez de soumettre.",
         "<b>Corriger</b> : choisissez le certificat (un PDF quelconque) ; soumettez ; validez.",
         "En demo.personnel, <b>Retour anticipé</b> : dernier jour d'absence il y a quatre jours.",
         "Ouvrez la même fiche en demo.social, puis en demo.formation."],
        ["Sans certificat, la soumission est refusée. Deux absences ne se chevauchent pas.",
         "Après le retour anticipé, la durée passe de 5 à 3 jours ; la date prévue reste lisible. <b>Annuler l'absence</b> demande un motif et garde la trace.",
         "Social ouvre le certificat ; Formation lit <b>Pièce confidentielle</b>."],
        ["Les types d'absence, leur pièce et leur effet sur la paie.", "Qui lit les certificats médicaux.", "Le champ Motif est lu par tous les profils qui ouvrent le dossier : n'y écrivez jamais de diagnostic."],
    )  # fmt: skip
    story += processus(
        "5.2", "Congé annuel",
        "Un jour acquis par mois de service, plus un jour par tranche de cinq ans d'ancienneté. On compte du lundi au vendredi, sans les jours fériés. Les jours reportés non pris sont perdus au 31 décembre.",
        "La cheffe de service valide ; au-delà du solde, la Direction RH approuve.",
        ["Sur AR/0102/17 (Mutombo Gédéon), lisez la carte <b>Congé annuel</b>.",
         "<b>Solde initial</b> : 4,5 jours pour cette année, avec un motif ; soumettez, validez. C'est la reprise des soldes de vos fichiers actuels.",
         "Ajoutez un congé annuel d'une semaine, du lundi au dimanche ; soumettez, validez.",
         "Ajoutez un congé de deux mois à la suite ; soumettez, validez, puis rejetez-le en demo.direction.",
         "Ouvrez <b>Planning des congés</b>."],
        ["Solde = report + acquis − pris − en attente. Le formulaire annonce les jours ouvrés (5, moins les jours fériés) et le solde après le congé.",
         "Le second congé affiche un avertissement et arrive chez la Direction RH avec le nombre de jours <b>au-delà du solde</b>.",
         "Le planning montre les congés validés en plein, les congés en attente hachurés."],
        ["Un jour par mois et un jour par cinq ans d'ancienneté.", "Perte des jours reportés non pris au 31 décembre.", "Possibilité d'un congé au-delà du solde, avec l'accord de la Direction RH.", "La liste des jours fériés (Référentiels → Jours fériés), dont le 6 avril et le 2 août depuis 2023."],
        ("104-planning-conges", "Le planning des congés par service."),
    )  # fmt: skip
    story += processus(
        "5.3", "Maladie et maternité",
        "Un congé de maladie dure six mois au plus ; SyRH suit aussi le cumul sur douze mois. La maternité dure trois mois, calculés par SyRH.",
        "La cheffe de service valide ; au-delà de six mois de maladie cumulés, la Direction RH approuve.",
        ["Sur ARPTC/0005/2012 (Bahati), ajoutez une Maladie de 30 jours à la suite de son congé ; lisez le formulaire, puis fermez-le.",
         "En demo.direction, ouvrez dans <b>Validations</b> le congé de maladie de ARPTC/0007/2015 (Tshibangu).",
         "Sur AR/0105/21, ajoutez une Maternité à partir de la semaine prochaine ; lisez les dates, puis fermez le formulaire."],
        ["Le cumul s'affiche et un avertissement signale le dépassement de six mois.",
         "La Direction RH voit le nombre de jours et décide.",
         "Le dernier jour de la maternité est fixé trois mois plus tard, moins un jour ; ce type n'est pas proposé pour un homme."],
        ["Le cumul de maladie se compte en jours calendaires sur douze mois.", "La suite donnée après six mois de maladie.", "Les dates de naissance, lues seulement par les profils autorisés."],
        ("105-absence-maladie", "Le cumul de maladie, signalé pendant la saisie."),
    )  # fmt: skip

    story += [PageBreak(), p("6. Heures supplémentaires, relevé pour la paie et présences (jalon 5)", "h1")]
    story += processus(
        "6.1", "Heures supplémentaires",
        "L'autorisation signée précède le travail. SyRH répartit les heures : jour ouvrable, nuit (19 h à 5 h), repos hebdomadaire, jour férié. Démonstration : majorations de 30, 60, 100 et 100 %, plafond de 10 h par mois, <b>chiffres inventés</b>.",
        "Administration du personnel saisit ; la cheffe de service valide ; au-delà du plafond, la Direction RH approuve.",
        ["<b>Heures supplémentaires → Ajouter des heures</b> : AR/0102/17, un samedi passé, de 18:00 à 02:00, avec l'autorisation. <b>Enregistrer et soumettre</b>.",
         "Ajoutez 3 heures un jour ouvrable du même mois (hors congé) ; soumettez.",
         "Validez les deux en demo.chef-personnel, puis approuvez la seconde en demo.direction."],
        ["Le samedi soir donne 1 h de jour, 5 h de nuit et 2 h de repos hebdomadaire (après minuit, c'est dimanche).",
         "La seconde saisie annonce 11 h pour un plafond de 10 h et passe par la Direction RH.",
         "12 heures au plus par saisie ; rien ne s'enregistre pendant une absence ni avant que le travail soit fait."],
        ["<b>Les vrais taux de majoration, les heures de nuit et le plafond mensuel.</b>", "Le samedi compte comme un jour ouvrable.", "Les agents ou fonctions qui n'y ont pas droit, s'il y en a."],
        ("112-heures-dialog", "Les heures réparties par tranche, et le plafond."),
    )  # fmt: skip
    story += processus(
        "6.2", "Relevé mensuel pour la paie",
        "Un mois complet vaut 26 jours, du lundi au samedi sans les jours fériés. Le relevé ne prend que les absences validées qui changent la paie, et les heures supplémentaires. Une fois soumis, il est figé.",
        "Administration du personnel soumet le mois ; la cheffe de service valide ; Rémunération le lit.",
        ["<b>Relevé pour la paie → Saisie du mois</b> : service DRH-CAR, type Absence injustifiée ; cliquez un vendredi, un samedi et le lundi suivant pour Lukusa Rebecca ; <b>Enregistrer et soumettre</b>. Validez.",
         "Ouvrez le relevé du mois et sa partie <b>Corrections des mois précédents</b>.",
         "<b>Soumettre le relevé</b> ; lisez ce qui n'est pas encore validé ; confirmez ; validez en demo.chef-personnel.",
         "Ouvrez la page en demo.remuneration."],
        ["Les trois jours forment une seule absence et comptent 3 jours non rémunérés.",
         "Trois effets : non rémunérée, retenue sur salaire (maladie), transport non versé (maternité).",
         "Une absence ajoutée ou annulée après l'envoi ne modifie pas le mois : elle passe en correction le mois suivant (Kabeya et Kanku en sont des exemples).",
         "Le relevé part même si des saisies sont encore en attente ; elles suivront en correction."],
        ["La base de 26 jours, samedi compris.", "Les effets : retenue pour maladie, transport non versé en maternité.", "Les corrections reportées au mois suivant.", "La date à laquelle la paie doit recevoir le relevé."],
        ("108-releve-soumettre", "Soumettre le relevé : ce qui n'est pas encore validé."),
    )  # fmt: skip
    story += processus(
        "6.3", "État mensuel des présences",
        "On compte du lundi au vendredi, sans les jours fériés. Le taux d'absentéisme ne prend que les types marqués d'un astérisque.",
        "Consultation : Administration du personnel, Direction RH, Audit.",
        ["Ouvrez <b>Présences</b> en demo.direction, au mois passé ; passez de <b>Par agent</b> à <b>Par service</b>.",
         "<b>Exporter (Excel)</b>, puis <b>Imprimer</b>."],
        ["Jours attendus = présents + absents, par type d'absence.", "Le mois en cours s'arrête à aujourd'hui."],
        ["Les types d'absence comptés dans l'absentéisme (modifiables dans Référentiels → Absences).", "La présentation de l'état imprimé."],
        ("115-presences-services", "Les présences par service."),
    )  # fmt: skip

    story += [PageBreak(), p("7. Stagiaires et journaliers (jalon 5)", "h1"),
              p("Deux registres à part : ces personnes n'ont pas de matricule et ne comptent pas dans les effectifs. "
                "Mettez vos initiales dans les noms.")]  # fmt: skip
    story += processus(
        "7.1", "Stagiaires, primes et attestation",
        "Un stage a un type, un service, un encadreur, des dates et une prime facultative. Un mois incomplet est payé au prorata des jours calendaires. L'attestation s'établit à partir du dernier jour.",
        "Administration du personnel saisit ; la cheffe de service valide ; Rémunération lit les primes.",
        ["<b>Stagiaires → Ajouter un stagiaire</b> : une personne fictive, stage d'il y a 20 jours à <b>aujourd'hui</b>, prime de 100 USD ; <b>Enregistrer et soumettre</b> ; validez.",
         "Sur sa page, <b>Établir l'attestation</b>, puis imprimez.",
         "Ouvrez <b>Primes du mois</b> en demo.remuneration.",
         "En demo.carriere, cliquez sur <b>Engager</b> depuis sa page, sans aller au bout."],
        ["Une personne déjà connue est signalée avant l'enregistrement.",
         "L'attestation reçoit un numéro définitif (ATS/année/numéro) ; ensuite, le stage ne change plus.",
         "Le formulaire d'engagement reprend l'identité ; le contrat commence après le dernier jour de stage."],
        ["Le texte, le signataire et la numérotation de l'attestation.", "Le calcul de la prime d'un mois incomplet."],
        ("120-attestation", "L'attestation de stage."),
    )  # fmt: skip
    story += processus(
        "7.2", "Journaliers et jours prestés",
        "Un engagement a une tâche, un service, une période et un taux par jour. Seuls les jours cochés sont payés : jours × taux. Le dimanche et les jours fériés sont payés au taux normal.",
        "Administration du personnel saisit l'engagement et les jours ; la cheffe de service valide l'engagement, puis le relevé du mois.",
        ["<b>Journaliers → Ajouter un journalier</b> : une personne fictive, tâche Manutention, ce mois-ci en entier, 12 USD par jour ; soumettez ; validez.",
         "<b>Jours prestés</b> : cochez trois jours passés ; <b>Enregistrer</b>. Lisez le relevé sous la grille.",
         "<b>Soumettre le relevé</b>, puis validez-le. Ouvrez la page en demo.remuneration, puis le registre en demo.social."],
        ["Aucun jour ne se coche avant la validation de l'engagement, ni dans le futur.",
         "3 jours × 12 = 36 USD. Un jour ajouté après l'envoi passe en correction le mois suivant.",
         "Rémunération lit les montants ; Social voit le registre sans aucun montant."],
        ["Le taux normal pour les dimanches et jours fériés.", "Un relevé par mois (et non par semaine ou quinzaine).", "La liste des tâches et des taux."],
        ("125-jours-prestes", "Les jours prestés et le relevé du mois."),
    )  # fmt: skip
    return story


def conclusion():
    bilan = [["Processus", "Conforme", "À adapter", "Ce qui doit changer"]]
    for numero, titre in VALIDATIONS:
        bilan.append([f"<b>{numero}</b> {titre}", p(CASE, "cell"), p(CASE, "cell"), ""])
    t_bilan = table(bilan, [72 * mm, 18 * mm, 19 * mm, WIDTH - 109 * mm])
    t_bilan.setStyle(TableStyle([("TOPPADDING", (0, 1), (-1, -1), 6), ("BOTTOMPADDING", (0, 1), (-1, -1), 6)]))
    notes = [["Section", "Compte", "Ce que vous avez constaté, et ce que vous attendiez"]] + [["", "", ""] for _ in range(14)]
    t_notes = table(notes, [18 * mm, 36 * mm, WIDTH - 54 * mm], zebra=False)
    t_notes.setStyle(TableStyle([("TOPPADDING", (0, 1), (-1, -1), 11), ("BOTTOMPADDING", (0, 1), (-1, -1), 11)]))
    return [
        PageBreak(),
        p("8. Ce qui n'est pas dans ces jalons", "h1"),
        p("Ces éléments sont prévus plus tard ou déjà connus ; merci de ne pas les signaler comme des anomalies."),
        *bullets(PAS_ENCORE),
        PageBreak(),
        p("9. Validation des processus", "h1"),
        p("À remplir par la Direction des Ressources Humaines à la fin du test."),
        t_bilan,
        Spacer(1, 4 * mm),
        KeepTogether([boxed([["Nom et fonction", ""], ["Date", ""], ["Signature", "<br/><br/>"]], 34 * mm)]),
        PageBreak(),
        p("10. Vos remarques", "h1"),
        p("Pour chaque anomalie, ou tout ce qui vous paraît faux, peu clair ou manquant : la section, le compte utilisé, "
          "ce que vous avez constaté et ce que vous attendiez. Une capture d'écran aide beaucoup."),
        t_notes,
        Spacer(1, 4 * mm),
        KeepTogether([boxed([["Testeur", ""], ["Service", ""], ["Date", ""]], 24 * mm)]),
    ]  # fmt: skip


def build():
    story = [*introduction(), *carriere(), *alertes(), *personnel(), *conclusion()]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=18 * mm, bottomMargin=18 * mm,
                            title="SyRH — Guide de test RH, jalons 3, 4 et 5", author="SyRH")  # fmt: skip
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    build()
