# ruff: noqa: E501 -- long French and English content strings
"""Builds the Milestone 2 stakeholder test guide, docs/test-guide/syrh-test-guide-milestone-2.pdf.

Milestone 2 is the agent record (roadmap 2.1 to 2.15): the agent list and summary, hiring,
documents and their events, the validation workflow, the wife, the children, the end of a
dependant's status and the data import. The guide is organised by stakeholder, each with the
steps to try and what they should see, on the test server with the demo data.

It reuses the styles of docs/build_test_guide.py (Milestone 1) and, like it, prints the demo
password read from the local demo-users.md, which git ignores: the PDF lands in the ignored
docs/test-guide/.

    uv run --no-project --with reportlab --with pillow python docs/build_test_guide_m2.py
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

OUT = ROOT / "docs" / "test-guide" / "syrh-test-guide-milestone-2.pdf"
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
        "octobre", "novembre", "décembre"]  # fmt: skip


def jour_fr(d: date) -> str:
    return f"{d.day} {MOIS[d.month - 1]} {d.year}"


def mono(text, size=7.5, bold=False):
    font = "Courier-Bold" if bold else "Courier"
    return Paragraph(f"<font name='{font}' size='{size}'>{text}</font>", S["cell"])


# --- Who tests what ----------------------------------------------------------------------------
# (account, profile, agent it is linked to, role in this milestone)

ACCOUNTS = [
    ("demo.carriere", "Gestion de carrière", "ARPTC/0014/2021, Kanku Benjamin, attaché de bureau",
     "Hires agents; attaches the pieces; submits. Validated by the chef de bureau."),
    ("demo.chef-bureau-carriere", "Gestion de carrière", "ARPTC/0013/2019, Kalala Henriette, chef de bureau",
     "Validates the entries of demo.carriere."),
    ("demo.chef-carriere", "Chef de service — Gestion de carrière", "ARPTC/0002/2008, Nsimba Christine, chef de service",
     "Validates the entries of the chef de bureau; hires too."),
    ("demo.personnel", "Administration du personnel", "ARPTC/0007/2015, Tshibangu Didier, assistant",
     "Records wives, children and ends of dependant status; attaches their pieces; submits."),
    ("demo.chef-personnel", "Chef de service — Administration du personnel", "ARPTC/0015/2017, Mwamba Agnès, chef de service",
     "Validates the entries of demo.personnel."),
    ("demo.direction", "Direction RH", "ARPTC/0001/2008, Mukendi Patrick, directeur",
     "Approves hirings and promotions; follows every entry; sets the approval rules; reads contact details; imports existing files."),
    ("demo.remuneration", "Rémunération", "—", "Reads the agent record and the bank account."),
    ("demo.social", "Social", "—", "Reads the record and the dependants; sees the medical certificate."),
    ("demo.formation", "Formation", "—", "Reads the record; does not see confidential pieces."),
    ("demo.auditeur", "Auditeur", "—", "Reads the audit log of every change of this milestone."),
    ("demo.admin", "Administrateur système", "—", "Links user accounts to their agent; sets the hierarchical level of functions."),
]  # fmt: skip

# --- Test checklist ------------------------------------------------------------------------------
# (title, who and why, [(id, account, what to do, what you should see)])

SECTIONS = [
    (
        "A. Finding an agent (all profiles)",
        "Roadmap 2.8. Any account that opens Agents; demo.formation is used here.",
        [
            ("A1", "demo.formation", "Open <b>Agents</b>.",
             "The list opens filtered on <b>En activité</b>: matricule, name, service, function, grade and échelon, status. 25 rows a page."),
            ("A2", "demo.formation", "In <b>Matricule ou nom</b>, type <b>kalonji patrick</b>, then <b>0005</b>.",
             "First Mukendi Kalonji Patrick, then Bahati Mugisha Josué (ARPTC/0005/2012). Case and accents do not matter."),
            ("A3", "demo.formation", "Clear the search. In <b>Service</b>, choose the Direction technique (DT).",
             "Everyone in DT and in its départements and services is listed; the count above the table changes."),
            ("A4", "demo.formation", "Remove <b>En activité</b> from <b>Statut</b>, then set <b>Situation au</b> to 01/01/2018.",
             "Every agent shows with their status on that day: <b>À venir</b> for those hired later, <b>Sans contrat en cours</b>, <b>En activité</b>."),
            ("A5", "demo.formation", "Copy the page address, open it in a new tab. Then click <b>Effacer les filtres</b>.",
             "The new tab shows the same filtered list. <b>Effacer les filtres</b> returns to En activité, today."),
            ("A6", "demo.formation", "In the top bar, type <b>Nsimba</b> in <b>Rechercher un agent…</b> and press Entrée.",
             "The agent list opens with that search."),
        ],
    ),
    (
        "B. The agent's summary (all profiles)",
        "Roadmap 2.2, 2.5, 2.10. Open ARPTC/0001/2008 (Mukendi Kalonji Patrick) with each account named.",
        [
            ("B1", "demo.formation", "Open the agent from the list.",
             "Header: name, matricule, <b>En activité</b>, age, seniority (years and months), hiring date. Cards <b>Poste actuel</b> (service path, function, grade and échelon, contract), <b>Identité</b>, <b>Dépendants</b>, <b>Chronologie</b>."),
            ("B2", "demo.formation", "Look for the <b>Coordonnées</b> and <b>Compte bancaire</b> cards.",
             "Neither shows for Formation."),
            ("B3", "demo.direction", "Open the same agent.",
             "<b>Coordonnées</b> shows the address, phones, email and emergency contact. <b>Compte bancaire</b> shows BCF 05100 0001001."),
            ("B4", "demo.remuneration", "Open the same agent.",
             "<b>Compte bancaire</b> shows; <b>Coordonnées</b> does not."),
            ("B5", "demo.formation", "Scroll to <b>Chronologie</b>.",
             "Events newest first, each with what changed and <b>Complet</b> or the number of missing pieces; the hiring rows sit under <b>Engagement</b>. Mariage and Naissance events show for the wife and the children."),
            ("B6", "demo.formation", "Click <b>Imprimer</b>.",
             "The browser's print window shows the cards on A4, light theme, with the date and your name at the bottom."),
            ("B7", "demo.formation", "Click <b>Pièces</b>, then <b>Fiche de l'agent</b>.",
             "The agent's documents page opens; the link brings you back to the summary."),
        ],
    ),
    (
        "C. Hiring an agent (Gestion de carrière)",
        "Roadmap 2.1, 2.3, 2.4, 2.9. Use your own initials in the names so testers don't collide.",
        [
            ("C1", "demo.formation", "Open <b>Agents</b>.", "No <b>Nouvel agent</b> button."),
            ("C2", "demo.carriere", "<b>Agents → Nouvel agent</b>. Fill step 1 <b>Identité</b> with a fictional person; skip step 2.",
             "<b>Suivant</b> moves on once the required fields are filled; <b>Précédent</b> keeps what was typed."),
            ("C3", "demo.carriere", "Step 3 <b>Contrat</b>: today's date, type CDD.",
             "A fixed-term type asks for its last day. Back on step 1, a matricule <b>AR/00nn/26</b> is proposed; it can be changed."),
            ("C4", "demo.carriere", "Step 4 <b>Poste</b>: service, function, grade, échelon.",
             "Only what is open on the contract's first day is offered."),
            ("C5", "demo.carriere", "Go back to step 1 and type the matricule <b>ARPTC/0001/2008</b>; finish and click <b>Engager l'agent</b>.",
             "Refused: the form returns to step 1 with <b>Ce matricule est déjà attribué à un autre agent.</b> Nothing is saved."),
            ("C6", "demo.carriere", "Restore the proposed matricule. Try identity <b>Mukendi Patrick</b>, born 18/04/1972.",
             "The <b>Récapitulatif</b> shows the possible duplicate with a link; <b>Il s'agit bien d'un autre agent</b> must be ticked to go on."),
            ("C7", "demo.carriere", "Use your own fictional identity again and click <b>Engager l'agent</b>.",
             "The agent's documents page opens with the <b>Engagement</b> card listing the hiring pieces still missing."),
            ("C8", "demo.carriere", "Open the new agent's summary, then the agent list.",
             "A banner says the hiring is not validated; the status is <b>Engagement à valider</b>; no service, grade or seniority yet."),
        ],
    ),
    (
        "D. Supporting documents and events (Gestion de carrière, Administration du personnel)",
        "Roadmap 2.6, 2.7. Continue with the agent hired in C, then the demo agents named.",
        [
            ("D1", "demo.carriere", "On the new agent's documents page, <b>Ajouter une pièce</b>: type <b>Contrat signé</b>, a PDF file, <b>Déposer</b>.",
             "A progress bar, then <b>Pièce déposée</b>. The document shows with its type, size, date and author."),
            ("D2", "demo.carriere", "Add a Word or text file renamed <b>.pdf</b>; then the same PDF again with the same type.",
             "Both refused with the reason under the field: SyRH reads the content, and the same file is already on file."),
            ("D3", "demo.carriere", "In <b>Événements et pièces exigées</b>, click <b>Joindre</b> next to <b>Contrat signé</b> and pick the document.",
             "A tick appears; the tag counts one missing piece fewer. Missing pieces can also be added with <b>Déposer une nouvelle pièce</b>."),
            ("D4", "demo.carriere", "Retire a document: red eye icon, a reason of 10 characters or more, <b>Retirer</b>. Then switch on <b>Afficher les pièces retirées</b>.",
             "It leaves the list and its event becomes incomplete again; shown greyed with the reason, who and when. It still opens."),
            ("D5", "demo.social", "Open the documents of ARPTC/0002/2008 (Nsimba Christine).",
             "The <b>Certificat médical</b> is listed, with a lock."),
            ("D6", "demo.formation", "Open the same page.",
             "The medical certificate is not listed. On the Engagement event, the identity document shows as <b>Pièce confidentielle fournie</b>, without the file."),
            ("D7", "demo.formation", "Open the documents of ARPTC/0005/2012 (Bahati).",
             "One decision justifies both the 2019 <b>Mutation</b> and the <b>Promotion</b>."),
            ("D8", "demo.formation", "Look for <b>Ajouter une pièce</b> and <b>Joindre</b>.",
             "Neither shows: Formation reads only."),
        ],
    ),
    (
        "E. The validation workflow (Gestion de carrière, Direction RH)",
        "Roadmap 2.11. Continue with the agent hired in C. A hiring needs the Direction RH's approval at first.",
        [
            ("E1", "demo.carriere", "On the new agent's summary, click <b>Soumettre</b> on the Engagement while a mandatory piece is missing.",
             "Refused, naming the missing pieces."),
            ("E2", "demo.carriere", "Attach every mandatory piece (D1, D3), then <b>Soumettre</b>.",
             "The Engagement shows <b>Soumise</b>; its pieces are frozen: <b>Joindre</b> and removal disappear, the card says why."),
            ("E3", "demo.carriere", "Open <b>Validations → Mes saisies</b>.",
             "The hiring is listed as <b>Soumise</b>. demo.carriere cannot validate it."),
            ("E4", "demo.chef-carriere", "Open <b>Validations → À valider</b>.",
             "The hiring is not there: it waits for the chef de bureau, the author's direct superior."),
            ("E5", "demo.chef-bureau-carriere", "Open <b>Validations</b>.",
             "The menu badge counts it. <b>À valider</b> shows the type, agent, author and unit, waiting time, pieces complete."),
            ("E6", "demo.chef-bureau-carriere", "Click <b>Rejeter</b>, type a reason shorter than 10 characters, then a real one.",
             "The short reason is refused; the real one rejects the entry."),
            ("E7", "demo.carriere", "Open <b>Mes saisies</b>, then the summary.",
             "<b>Rejetée</b> with the reason; the pieces can be changed again. Click <b>Soumettre</b> again."),
            ("E8", "demo.chef-bureau-carriere", "<b>Valider</b>, confirm.",
             "The entry leaves the list: it goes to <b>À approuver</b> for the Direction RH."),
            ("E9", "demo.direction", "Open <b>Validations → Suivi</b>, then <b>À valider</b>.",
             "<b>Suivi</b> lists every entry waiting, where (Validation or Approbation Direction RH), the unit and how long. <b>À valider</b> offers <b>Approuver</b>."),
            ("E10", "demo.direction", "<b>Approuver</b> the hiring.",
             "The agent becomes <b>En activité</b> with service, grade and seniority; the timeline shows no status tag on the Engagement."),
            ("E11", "demo.direction", "<b>Référentiels → Circuits de validation</b>: switch the approval off for one type, then back on.",
             "Saved at once; applies to entries submitted afterwards. Other profiles can read this tab but not change it."),
            ("E12", "demo.social", "Open <b>Validations</b>.",
             "<b>À valider</b> is empty; <b>Suivi</b> does not show (Direction RH only)."),
        ],
    ),
    (
        "F. The wife (Administration du personnel)",
        "Roadmap 2.12. Use ARPTC/0003/2010 (Ilunga Kasongo Jean-Pierre), who has no wife in the demo.",
        [
            ("F1", "demo.personnel", "Open ARPTC/0004/2011 (Mbuyi Esther, a woman).",
             "The <b>Dépendants</b> card offers <b>Ajouter un enfant</b> but never <b>Ajouter l'épouse</b>: a female agent's husband is not a dependant."),
            ("F2", "demo.personnel", "Open ARPTC/0001/2008 (Mukendi).", "His wife is shown; no <b>Ajouter l'épouse</b>: one wife at a time."),
            ("F3", "demo.personnel", "Open ARPTC/0003/2010, <b>Ajouter l'épouse</b>: a marriage date in the future.",
             "Refused under the field. Then a marriage before the wife's birth: refused too."),
            ("F4", "demo.personnel", "Enter her correctly and <b>Enregistrer</b>.",
             "She shows as <b>Brouillon</b>; the timeline shows <b>Mariage</b>."),
            ("F5", "demo.personnel", "<b>Soumettre</b> on Mariage.",
             "Refused: the <b>Acte de mariage</b> is missing. Add one on the <b>Pièces</b> page and attach it to the Mariage event; submit again: <b>Soumise</b>."),
            ("F6", "demo.chef-personnel", "<b>Validations</b>: reject with a reason.", "The badge counted it; it goes back to demo.personnel."),
            ("F7", "demo.personnel", "<b>Corriger</b> the wife (her place of birth), <b>Soumettre</b> again.", "<b>Corriger</b> only shows on a draft or rejected wife."),
            ("F8", "demo.chef-personnel", "<b>Valider</b>.", "No approval step: she is in force at once and shows without a status tag."),
            ("F9", "demo.carriere", "Open the same agent.", "The wife is visible; no <b>Ajouter</b> or <b>Corriger</b>."),
        ],
    ),
    (
        "G. Children (Administration du personnel)",
        "Roadmap 2.13. Use ARPTC/0004/2011 (Mbuyi Esther): a female agent's children count.",
        [
            ("G1", "demo.personnel", "<b>Ajouter un enfant</b>: name, Fille or Fils, date and place of birth; <b>Enregistrer</b>.",
             "Shown as <b>Brouillon</b> with the age; the timeline shows <b>Naissance</b>."),
            ("G2", "demo.personnel", "Add a child born more than 25 years ago.", "Refused: « Un enfant de 25 ans révolus n'est plus à charge. »"),
            ("G3", "demo.personnel", "Open ARPTC/0006/2014 and add the very same child (same names and birth date).",
             "Refused, naming the agent who already has the child: a child of two agents is recorded once."),
            ("G4", "demo.personnel", "Back on Mbuyi Esther, submit the Naissance without the <b>Acte de naissance</b>, then with it.",
             "Refused first, naming the piece; then <b>Soumise</b>."),
            ("G5", "demo.chef-personnel", "<b>Valider</b>.", "The child is shown without a status tag, oldest children first."),
            ("G6", "demo.social", "Open ARPTC/0001/2008.", "Wife and children are readable; no buttons."),
        ],
    ),
    (
        "H. End of a dependant's status (Administration du personnel, all readers)",
        "Roadmap 2.14. A death, a divorce or a child's marriage is recorded with its piece; 25 years needs no entry.",
        [
            ("H1", "demo.personnel", "Open the <b>Tableau de bord</b>.",
             "<b>Enfants atteignant 25 ans</b> lists the children reaching 25 within 90 days, soonest first, with their parent (a link) and the day. The demo has Ilunga Kasongo David."),
            ("H2", "demo.personnel", "Open ARPTC/0001/2008, <b>Fin de qualité</b> next to a child.",
             "The dialog offers <b>Décès</b> or <b>Mariage de l'enfant</b> (no divorce for a child) and names the piece to attach."),
            ("H3", "demo.personnel", "Choose <b>Mariage de l'enfant</b>, a date before the birth, then a future date.", "Both refused under the date."),
            ("H4", "demo.personnel", "Enter a correct date, <b>Enregistrer</b>.",
             "The child shows « Fin : mariage de l'enfant le … » with <b>Brouillon</b>; the child still counts until the end is validated."),
            ("H5", "demo.personnel", "Submit without, then with, the <b>Acte de mariage</b> attached to the Fin de qualité event.", "Refused first; then <b>Soumise</b>."),
            ("H6", "demo.chef-personnel", "<b>Valider</b>.", "The child is shown in grey with the end and its date."),
            ("H7", "demo.personnel", "Open ARPTC/0005/2012 (Bahati).",
             "His wife, divorced in 2021, is in grey with « Fin : divorce le 12/03/2021 ». <b>Ajouter l'épouse</b> is offered again."),
            ("H8", "demo.personnel", "Add a new wife married in 2019, then in 2023.",
             "2019 is refused: before the end of the previous union. 2023 is accepted, as a draft."),
            ("H9", "demo.carriere", "Open the same agents.", "The ends are visible; no <b>Fin de qualité</b>."),
        ],
    ),
    (
        "I. Importing existing files (Direction RH)",
        "Roadmap 2.15. Make your own small file: matricules starting with AR/9 and your initials in the names, so that testers do not collide. A file can be imported only once.",
        [
            ("I1", "demo.carriere", f"Open <b>Agents</b>, then <b>{URL}/agents/import</b>.",
             "No <b>Importer des dossiers</b> button; the page shows <b>Accès refusé</b>."),
            ("I2", "demo.direction", "<b>Agents → Importer des dossiers</b>, <b>Télécharger le modèle</b>; open it in Excel.",
             "Six sheets (Agents, Contrats, Affectations, Classements, Épouses, Enfants), a grey example row, and a <b>Codes</b> sheet with the codes to use."),
            ("I3", "demo.direction", "Fill two agents with a contract, an assignment and a classification each, a wife and a child. Make three mistakes: a sex <b>X</b>, an unknown unit code, a wife for a female agent. <b>Choisir le fichier</b>, <b>Vérifier</b>.",
             "A table lists each error with its sheet, row number (as in Excel) and column; nothing is saved; <b>Importer</b> stays unavailable."),
            ("I4", "demo.direction", "Fix the file, choose it again, <b>Vérifier</b>.", "« Aucune erreur » and the number of rows of each kind; <b>Importer</b> becomes available."),
            ("I5", "demo.direction", "<b>Importer</b>.", "« Import enregistré »; <b>Imports effectués</b> lists the file, date, your name and the counts."),
            ("I6", "demo.direction", "Open one imported agent.", "<b>En activité</b> with seniority, the history in the timeline and the dependants, without any status to validate."),
            ("I7", "demo.direction", "Choose the same file again, <b>Vérifier</b>.", "Refused: « Ce fichier a déjà été importé le … par … »."),
        ],
    ),
    (
        "J. Trace and administration (Auditeur, Administrateur système)",
        "Every change of this milestone is in the audit log; the circuit relies on two settings of the administrator.",
        [
            ("J1", "demo.auditeur", "<b>Journal d'audit</b>, filter on the author <b>demo.carriere</b>.",
             "The hiring of C: agent, contract, assignment, classification, documents and links, each with before and after."),
            ("J2", "demo.auditeur", "Filter on <b>demo.direction</b>.", "The approval of E10 and the rows of the import of I5, with the importing user as author."),
            ("J3", "demo.admin", f"<b>{URL}/admin/</b>, a user (for example demo.carriere), section <b>Circuit de validation</b>.",
             "The user is linked to their agent; one agent cannot be linked to two users."),
            ("J4", "demo.admin", "<b>Référentiels → Fonctions</b>.", "Each function shows its hierarchical level (directeur, chef de service, chef de bureau, attaché de bureau)."),
        ],
    ),
]  # fmt: skip

NOT_YET = [
    "<b>Corrections and later career events</b> (a correction of identity, a renewal, a mutation, a promotion after the hiring): entered in the administration site (<b>/admin/</b>) for now; they go through the same validation.",
    "<b>Exits, suspensions, sanctions</b>: Milestone 3 (Gestion de carrière).",
    "<b>Family allowances, school bonus, care vouchers</b>: the pay and Social milestones read the dependants in force.",
    "<b>Notifications</b> (in the application and by email), including the warning before 25 years: phase 4.4. The dashboard card stands in for now.",
    "<b>The rest of the dashboard</b>: example figures, marked <i>Données de démonstration</i>.",
    "<b>Updating agents from a file</b>: the import only adds agents.",
]


def checklist(rows):
    """The Milestone 1 checklist, with an account column wide enough for the longest name."""
    data = [["#", "Account", "What to do", "What you should see", "OK?"]]
    for tid, account, todo, expected in rows:
        data.append([p(tid, "cellb"), mono(account, 7), p(todo, "cell"), p(expected, "cell"),
                     p("☐ OK<br/>☐ Issue", "box")])  # fmt: skip
    return table(data, [9 * mm, 41 * mm, 53 * mm, 54 * mm, 17 * mm])


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Arial", 7.5)
    canvas.setFillColor(GREY)
    canvas.drawString(18 * mm, 10 * mm, "SyRH — Milestone 2 test guide · Test data only")
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
    canvas.setStrokeColor(LIME)
    canvas.setLineWidth(2)
    canvas.line(18 * mm, A4[1] - 12 * mm, A4[0] - 18 * mm, A4[1] - 12 * mm)
    canvas.restoreState()


def boxed(rows, label_width=30 * mm):
    t = table(rows, [label_width, WIDTH - label_width], header=False, zebra=False)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, -1), LIME_SOFT),
                           ("FONTNAME", (0, 0), (0, -1), "Arial-Bold")]))  # fmt: skip
    return t


def build():
    story = [
        Spacer(1, 6 * mm),
        p("SyRH", "title"),
        p("Test guide · Milestone 2 — the agent record", "subtitle"),
        p(f"Système de gestion des ressources humaines de l'ARPTC · {jour_fr(date.today())}", "smallgrey"),
        Spacer(1, 8 * mm),
        p(
            "Milestone 2 gives every agent one reliable, historised record: the agent list and summary, "
            "hiring, the scanned supporting documents and the events they justify, the validation of every "
            "entry by the author's superior, the wife and children, the end of a dependant's status, and the "
            "import of the existing files. This guide lets each stakeholder try what concerns them, step by "
            "step, with what they should see, and note what works and what does not."
        ),
        Spacer(1, 3 * mm),
        boxed([
            ["Address", f"<b>{URL}</b>"],
            ["Network", "ARPTC local network only (office network or VPN)"],
            ["Browser", "A recent Chrome, Edge, Firefox or Safari; Excel for section I"],
            ["Accounts", "Demo accounts, one per profile, all with the password of section 1"],
            ["Data", "Fictional demonstration agents. Add and change freely: the data may be reset at any time, and nothing here reaches real records."],
            ["Time", "About 2 hours for the whole guide; each section stands alone (15 to 20 minutes)."],
        ]),  # fmt: skip
        Spacer(1, 4 * mm),
        shot("40-fiche", width=WIDTH * 0.8, crop_height=1290,
             caption="The agent's summary: identity, current post, age, seniority, dependants and timeline."),
    ]

    # 1. Accounts and roles
    story += [
        PageBreak(),
        p("1. Who tests what", "h1"),
        p("Every account uses the same password. The menu, what you may change and what waits for you in "
          "<b>Validations</b> follow the account's profile and the post of the agent it is linked to."),
    ]
    pw = Table([[p("Password for all accounts", "cellb"),
                 Paragraph(f"<font name='Courier-Bold' size='13'>{PASSWORD}</font>", S["cell"])]],
               colWidths=[50 * mm, WIDTH - 50 * mm])  # fmt: skip
    pw.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIME_SOFT), ("BOX", (0, 0), (-1, -1), 1, LIME),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7), ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]))  # fmt: skip
    story += [pw, Spacer(1, 4 * mm)]
    rows = [["User name", "Profile", "Linked agent and post", "In this milestone"]]
    for user, profile, agent, role in ACCOUNTS:
        rows.append([mono(user, bold=True), profile, agent, role])
    story.append(table(rows, [38 * mm, 34 * mm, 46 * mm, WIDTH - 118 * mm]))
    story += [
        Spacer(1, 4 * mm),
        p("Sections by stakeholder", "h2"),
        table([
            ["Stakeholder", "Sections"],
            ["Gestion de carrière (attaché, chef de bureau, chef de service)", "A, B, C, D, E"],
            ["Administration du personnel (assistant, chef de service)", "A, B, D, F, G, H"],
            ["Direction RH (directeur)", "A, B, E, I"],
            ["Rémunération, Social, Formation", "A, B, D, G, H (reading only)"],
            ["Auditeur, Administrateur système", "J"],
        ], [100 * mm, WIDTH - 100 * mm]),  # fmt: skip
        Spacer(1, 3 * mm),
        p("Please don't change these accounts' passwords: other testers share them.", "small"),
    ]

    # 2. How the validation works
    story += [
        PageBreak(),
        p("2. How an entry is validated", "h1"),
        p("Who enters does not validate. Every hiring, renewal, mutation, promotion, échelon advancement, "
          "wife, child and end of a dependant's status is an entry that goes through these steps:"),
        table([
            ["Step", "Who", "What it means"],
            ["<b>Brouillon</b>", "The author", "Entered, pieces being attached. Not in force."],
            ["<b>Soumise</b>", "The author submits", "Every mandatory piece is attached; the entry and its pieces are frozen."],
            ["<b>À approuver</b>", "The directeur", "Only for the types that need the Direction RH's approval (at first: hiring and promotion)."],
            ["<b>Validée</b>", "The author's superior, then the directeur if needed", "In force: status, post, grade, seniority, dependants."],
            ["<b>Rejetée</b>", "The superior or the directeur, with a reason", "Back to the author, who corrects and submits again."],
        ], [28 * mm, 52 * mm, WIDTH - 80 * mm]),  # fmt: skip
        Spacer(1, 3 * mm),
        p("<b>Who is the superior.</b> By function: an attaché de bureau's entry goes to the chef de bureau of "
          "their bureau, a chef de bureau's to the chef de service, a chef de service's to the directeur. When a "
          "post is vacant, the entry goes one level up. In the demo, Gestion de carrière has the full chain:"),
        table([
            ["Author", "Validates", "Approves (hiring, promotion)"],
            ["demo.carriere (attaché de bureau)", "demo.chef-bureau-carriere", "demo.direction"],
            ["demo.chef-bureau-carriere (chef de bureau)", "demo.chef-carriere", "demo.direction"],
            ["demo.chef-carriere (chef de service)", "demo.direction", "demo.direction (same click)"],
            ["demo.personnel (assistant, Administration du personnel)", "demo.chef-personnel", "—: dependants need no approval"],
        ], [70 * mm, 50 * mm, WIDTH - 120 * mm]),  # fmt: skip
        shot("45-validations-a-valider", width=WIDTH * 0.8, crop_height=1000,
             caption="Validations → À valider: what waits for a chef de bureau."),
    ]

    # 3. Checklist
    story += [
        PageBreak(),
        p("3. What to test", "h1"),
        p("Each line names the account to sign in with. Tick <b>OK</b> when you see what the last column "
          "describes, <b>Issue</b> otherwise, and write what you saw on the last page. Sections build on "
          "each other only where they say so (C → D → E). Another tester may have gone before you: an "
          "agent may already have the wife or child a step asks you to add; pick another agent then."),
    ]
    illustrations = {
        "E. The validation workflow (Gestion de carrière, Direction RH)": ("47-mes-saisies", "Mes saisies: an entry rejected with its reason, another validated."),
        "F. The wife (Administration du personnel)": ("51-conjoint-ajouter", "Adding the wife."),
        "H. End of a dependant's status (Administration du personnel, all readers)": ("59-fin-qualite-ajouter", "Ending a child's status for her marriage: the dialog names the piece."),
        "I. Importing existing files (Direction RH)": ("63-import-erreurs", "Vérifier: each error with its sheet, row and column."),
    }  # fmt: skip
    for title, intro, rows in SECTIONS:
        story += [CondPageBreak(60 * mm), p(title, "h2"), p(intro, "small"), Spacer(1, 2 * mm), checklist(rows)]
        if title in illustrations:
            name, caption = illustrations[title]
            story.append(shot(name, width=WIDTH * 0.72, crop_height=1290, caption=caption))

    # 4. Not in this milestone, feedback
    story += [
        PageBreak(),
        p("4. Not in this milestone", "h1"),
        p("These are planned for later milestones; please don't report them as issues."),
        *bullets(NOT_YET),
        Spacer(1, 6 * mm),
        p("5. Your notes", "h1"),
        p("For each issue: the test number, the account, what you did and what you saw. A screenshot helps. "
          "Return this guide, or your notes, to the SyRH project team."),
    ]
    notes = [["Test #", "Account", "What you saw"]] + [["", "", ""] for _ in range(14)]
    t = table(notes, [18 * mm, 34 * mm, WIDTH - 52 * mm], zebra=False)
    t.setStyle(TableStyle([("ROWBACKGROUNDS", (0, 1), (-1, -1), [None]),
                           ("TOPPADDING", (0, 1), (-1, -1), 11), ("BOTTOMPADDING", (0, 1), (-1, -1), 11)]))  # fmt: skip
    story += [t, Spacer(1, 4 * mm), KeepTogether([
        boxed([["Tester", ""], ["Profile", ""], ["Date", ""]], 24 * mm)])]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=18 * mm, bottomMargin=18 * mm,
                            title="SyRH — Milestone 2 test guide", author="SyRH")  # fmt: skip
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    build()
