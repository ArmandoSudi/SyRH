# ruff: noqa: E501 -- long French and English content strings
"""Builds the developers' test guides of Milestones 3, 4 and 5, one PDF each:

    docs/test-guide/syrh-test-guide-milestone-3.pdf   Gestion de carrière (roadmap 3.1 to 3.8)
    docs/test-guide/syrh-test-guide-milestone-4.pdf   Alerts (4.1 to 4.4)
    docs/test-guide/syrh-test-guide-milestone-5.pdf   Administration du personnel (5.1 to 5.9)

Same layout as the Milestone 2 guide (docs/build_test_guide_m2.py), with one section per feature:
what works, what must be refused with its message, and who may not do it. The steps use the demo
data and the five agents of docs/demo/import-dossiers.xlsx.

Like the other guides, they print the demo password read from the local demo-users.md, which git
ignores: the PDFs land in the ignored docs/test-guide/.

    uv run --no-project --python 3.12 --with reportlab --with pillow python docs/build_test_guides_m3_m5.py [3|4|5]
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
from build_test_guide_m2 import boxed, jour_fr, mono  # noqa: E402

CAR, CB, CS = "demo.carriere", "demo.chef-bureau-carriere", "demo.chef-carriere"
PER, CP, DIR = "demo.personnel", "demo.chef-personnel", "demo.direction"
REM, SOC, FOR = "demo.remuneration", "demo.social", "demo.formation"
AUD, ADM = "demo.auditeur", "demo.admin"
SHELL = "terminal"

# Posts of the linked agents, for the « Who tests what » table.
POSTES = {
    CAR: ("Gestion de carrière", "ARPTC/0014/2021, Kanku Benjamin, attaché de bureau"),
    CB: ("Gestion de carrière", "ARPTC/0013/2019, Kalala Henriette, chef de bureau"),
    CS: ("Chef de service — Gestion de carrière", "ARPTC/0002/2008, Nsimba Christine, chef de service"),
    PER: ("Administration du personnel", "ARPTC/0007/2015, Tshibangu Didier, assistant"),
    CP: ("Chef de service — Administration du personnel", "ARPTC/0015/2017, Mwamba Agnès, chef de service"),
    DIR: ("Direction RH", "ARPTC/0001/2008, Mukendi Patrick, directeur"),
    REM: ("Rémunération", "—"),
    SOC: ("Social", "—"),
    FOR: ("Formation", "—"),
    AUD: ("Auditeur", "—"),
    ADM: ("Administrateur système", "—"),
}  # fmt: skip

SUJETS = (
    "Five imported agents serve as test subjects, so the linked demo agents keep their posts: "
    "<b>AR/0101/16</b> Kasongo Patience, <b>AR/0102/17</b> Mutombo Gédéon, <b>AR/0103/18</b> Lukusa "
    "Rebecca, <b>AR/0104/19</b> Ngoy Samuel and <b>AR/0105/21</b> Mavinga Ruth."
)

# --- Milestone 3 ---------------------------------------------------------------------------------

M3 = {
    "n": 3,
    "titre": "Gestion de carrière",
    "intro": "Milestone 3 records everything that happens in a career after the hiring: promotions, transfers, "
    "interims, suspensions and returns, seniority, exits, the retirement forecast, sanctions and distinctions. "
    "Each section tests one feature: the normal path, what SyRH must refuse and with which message, the effect "
    "once validated, and who may not do it.",
    "couverture": ("66-fiche-carriere", "The Carrière card of the agent's summary, where this milestone is entered."),
    "duree": "About 2 h 30 for the whole guide",
    "comptes": [
        (CAR, "Enters every career event, attaches the decision, submits."),
        (CB, "Validates the entries of demo.carriere. Suspended, then replaced, in section I."),
        (CS, "Enters what concerns the chef de bureau; validates in her place."),
        (DIR, "Approves promotions, exits and sanctions; validates the entries of demo.chef-carriere."),
        (PER, "Holds an interim in section I. Must not see the sanctions."),
        (SOC, "Reader: distinctions yes, sanctions no."),
        (FOR, "Reader; its account is linked to an exited agent in F9."),
        (AUD, "Reads the sanctions, the forecast and the audit log."),
        (ADM, "Links and unlinks an account in F9."),
    ],
    "couvre": [
        ("3.1 Promotions and échelon advancements", "CAR-06", "A"),
        ("3.2 Transfers and function changes", "CAR-08", "B"),
        ("3.3 Interims", "CAR-09", "C, I"),
        ("3.4 Suspensions, renewals, return to service", "CAR-08", "D, E, I"),
        ("3.5 Seniority", "SOC-07, CAR-10", "E"),
        ("3.6 Exit", "CAR-16, CAR-19", "F"),
        ("3.7 Retirement forecast", "CAR-14, CAR-15", "G"),
        ("3.8 Sanctions and distinctions", "CAR-11", "H"),
    ],
    "regles": [
        ["Entry", "Needs", "Validated by", "Direction RH approves"],
        ["Promotion (the grade changes)", "Décision", "The author's superior", "<b>Yes</b>"],
        ["Avancement d'échelon", "Nothing (Décision optional)", "The author's superior", "No"],
        ["Mutation ou changement de fonction", "Décision", "The author's superior", "No"],
        ["Intérim", "Décision", "The author's superior", "No"],
        ["Mise en disponibilité, détachement, reprise", "Décision", "The author's superior", "No"],
        ["Sortie", "The piece of its reason", "The author's superior", "<b>Yes</b>"],
        ["Sanction", "Décision", "The author's superior", "<b>Yes</b>"],
        ["Distinction", "Décision", "The author's superior", "No"],
    ],
    "regles_intro": "Every entry starts as <b>Brouillon</b>, is submitted with its piece, then validated. The last "
    "column is the starting setting of Référentiels → Circuits de validation. <b>« Attach and submit »</b> in the "
    "steps means: <b>Pièces</b> on the summary, attach any PDF of the right type to the event, go back to the "
    "summary and click <b>Soumettre</b> in the Chronologie.",
    "sections": [
        ("A. Promotions and échelon advancements", "Roadmap 3.1. Subject: AR/0105/21 (Mavinga Ruth), AT2 échelon 1. Steps A3 to A10 follow each other.", [
            ("A1", CAR, "Open ARPTC/0008/2016 (Kahindo), <b>Carrière</b> card, <b>Classements</b>.",
             "Newest first: <b>Promotion</b> to CDP éch. 1 (01/07/2025, with its decision), <b>Avancement d'échelon</b> to AT2 éch. 2 (01/01/2025), Engagement. Each shows old → new."),
            ("A2", CAR, "Open ARPTC/0011/2022 (Kabeya), whose promotion waits for approval.",
             "The promotion shows <b>À approuver</b>; <b>Nouveau classement</b> is greyed out and says which change to finish first; <b>Poste actuel</b> still shows AGM."),
            ("A3", CAR, "Open AR/0105/21, <b>Nouveau classement</b>, effective 01/11/2026. Open the grade list.",
             "Only classifications above the current one are offered: no AGM, AMP, AGE or AEP."),
            ("A4", CAR, "Choose AT1, échelon 1, leave the decision empty, <b>Enregistrer</b>.",
             "The decision fields are marked <b>(obligatoire)</b>. Refused: « La référence de la décision est obligatoire pour une promotion. »"),
            ("A5", CAR, "Enter a reference and tomorrow as decision date, <b>Enregistrer</b>.",
             "Refused: « La date de décision ne peut pas être dans le futur. »"),
            ("A6", CAR, "Put a past decision date, <b>Enregistrer</b>. Then <b>Soumettre</b> without the piece.",
             "Saved as <b>Brouillon</b>; the current grade does not change. Submission refused: « Promotion : pièces obligatoires manquantes (Décision). »"),
            ("A7", CAR, "Attach the <b>Décision</b> and submit. Look for <b>Corriger</b>.",
             "<b>Soumise</b>; <b>Corriger</b> has gone."),
            ("A8", f"{CB}<br/>{DIR}", "<b>Validations</b>: validate as the chef de bureau, then approve as the directeur.",
             "<b>À approuver</b> after the first step, the grade still AT2. After approval: AT1 échelon 1 in <b>Poste actuel</b>, <b>Promotion</b> in the Chronologie with its decision."),
            ("A9", CAR, "<b>Nouveau classement</b>: AT1 échelon 2, effective 01/12/2026, no decision. Save and submit.",
             "Accepted as <b>Avancement d'échelon</b>, without a decision or a piece."),
            ("A10", CB, "Validate it.", "In force at once: no approval step. Échelon 2 shows in <b>Poste actuel</b>."),
            ("A11", FOR, "Open the same agent.", "The history is readable; no <b>Nouveau classement</b>, no <b>Corriger</b>."),
        ]),
        ("B. Transfers and function changes", "Roadmap 3.2. Subject: AR/0105/21 (Mavinga Ruth), secrétaire at DRH-ADM.", [
            ("B1", CAR, "Open ARPTC/0004/2011 (Mbuyi), <b>Postes</b>.",
             "The 2021 transfer to DAF-FIN-TRE reads <b>Mutation et changement de fonction</b>, with the previous post and the decision."),
            ("B2", CAR, "Open AR/0105/21, <b>Nouvelle affectation</b>, effective yesterday, with a decision. Keep the same unit and function.",
             "Refused: « L'agent est déjà dans cette unité avec cette fonction : changez l'unité, la fonction ou les deux. »"),
            ("B3", CAR, "Choose DRH-CAR-GES and <b>Chef de bureau</b>.",
             "Refused under the function: « Ce poste est déjà occupé par Kalala Mbombo Henriette (ARPTC/0013/2019)… enregistrez d'abord sa mutation. »"),
            ("B4", CAR, "Choose DAF-LOG and <b>Secrétaire de direction</b>, save.",
             "<b>Brouillon</b>, labelled <b>Mutation</b>; the current post is still DRH-ADM; <b>Nouvelle affectation</b> is greyed out."),
            ("B5", f"{CAR}<br/>{CB}", "Attach the Décision and submit; validate as the chef de bureau.",
             "No approval step. <b>Poste actuel</b> shows DAF-LOG; so does the agent list filtered on that service."),
            ("B6", DIR, "Agent list: set <b>Situation au</b> to 01/11/2026 and search Mavinga.",
             "She is at DRH-ADM on that date: the history is kept."),
            ("B7", CB, "Open the waiting transfer of ARPTC/0006/2014 (Lokwa). <b>Reject</b> it with a reason.",
             "It goes back to demo.carriere as <b>Rejetée</b>, with the reason; <b>Corriger</b> and <b>Soumettre</b> are offered again. Lokwa keeps her post."),
            ("B8", CAR, "Click <b>Soumettre</b> on it again.", "<b>Soumise</b>. Leave it waiting: section I uses it."),
        ]),
        ("C. Interims", "Roadmap 3.3. Subject: AR/0103/18 (Lukusa Rebecca). The hand-over of validations is tested in section I.", [
            ("C1", CAR, "Open ARPTC/0004/2011 (Mbuyi), then ARPTC/0003/2010 (Ilunga).",
             "Mbuyi: an interim of the Direction technique tagged <b>En cours</b>, also shown in <b>Poste actuel</b>. Ilunga: <b>Remplacé par</b> Mbuyi Esther."),
            ("C2", CAR, "Open AR/0103/18, <b>Nouvel intérim</b>. Open the function list.",
             "Only posts of responsibility: no attaché de bureau, comptable or chauffeur."),
            ("C3", CAR, "Choose DT and <b>Directeur</b>, from today, for five days.",
             "The form names the holder, Ilunga. Saving is refused: « Ce poste est déjà tenu par intérim par Mbuyi Esther… »"),
            ("C4", CAR, "On ARPTC/0013/2019 (Kalala), try an interim of her own post: DRH-CAR-GES, Chef de bureau.",
             "Refused: « L'agent occupe lui-même ce poste…: il ne peut pas en assurer l'intérim. » Close the form."),
            ("C5", CAR, "Back on AR/0103/18: DRH-SOC, <b>Chef de service</b>, from today for 20 days, with a decision. Save, attach, submit.",
             "The form says the post is vacant; accepted, <b>Soumise</b>."),
            ("C6", CB, "Validate it, then open the agent.",
             "Tagged <b>En cours</b>; <b>Poste actuel</b> keeps her own post and adds the interim; <b>Intérim</b> in the Chronologie."),
        ]),
        ("D. Suspensions, renewals and return to service", "Roadmap 3.4. Subject: AR/0101/16 (Kasongo Patience). The return to service is tested in E6 and E7, once Kahindo's seniority has been read.", [
            ("D1", CAR, "Open ARPTC/0010/2020 (Ngalula), <b>Positions</b>; click <b>Renouveler</b> and save with any dates and decision.",
             "The period and its renewal are grouped, <b>En cours</b>. Refused: « Mise en disponibilité se renouvelle 1 fois au plus : la limite est atteinte. »"),
            ("D2", CAR, "Open AR/0101/16, <b>Nouvelle suspension</b>: Mise en disponibilité from today, for 25 months.",
             "The form recalls the maximum. Refused: « Une période de mise en disponibilité dure au plus 24 mois : dernier jour le … au plus tard. »"),
            ("D3", f"{CAR}<br/>{CB}", "Set one year, save, attach, submit; validate.",
             "No approval step. Status <b>En disponibilité</b> in the header from today."),
            ("D4", DIR, "Agent list, <b>Statut</b>: En disponibilité, then Détaché.",
             "The first finds Kasongo and Ngalula, the second Kahindo. None of them is under <b>En activité</b>."),
            ("D5", PER, "On AR/0101/16, <b>Ajouter une absence</b>: Absence autorisée, tomorrow.",
             "Refused: « L'agent est en disponibilité ou détaché sur une partie de la période. »"),
            ("D6", SOC, "Open the same agents.", "Positions readable; no button."),
        ]),
        ("E. Seniority", "Roadmap 3.5. Computed, never typed. Put the reference data back in E5.", [
            ("E1", CAR, "Open ARPTC/0013/2019 (Kalala), no suspension.",
             "Seniority from 01/03/2019; <b>Prochaine annuité le</b> 01/03 next."),
            ("E2", CAR, "Open ARPTC/0010/2020 (Ngalula), en disponibilité.",
             "Seniority net of the suspension, <b>dont N jours non comptés</b> underneath, <b>Annuité suspendue</b>."),
            ("E3", CAR, "Open ARPTC/0008/2016 (Kahindo), détachée.",
             "Nothing taken out: seniority from 01/02/2016 with a next annuité."),
            ("E4", CAR, "<b>Référentiels → Sorties et suspensions</b>: correct DETA so that it does not count toward seniority. Open Kahindo again.",
             "Days are now taken out and <b>Annuité suspendue</b> shows."),
            ("E5", CAR, "Correct DETA back to <b>Compte dans l'ancienneté</b>.", "Kahindo's seniority is as in E3."),
            ("E6", CAR, "Open ARPTC/0008/2016 (Kahindo): <b>Reprise attendue</b>. Click <b>Reprise de service</b>, today, with a decision. Attach and submit.",
             "The planned end is past but she stays <b>Détaché</b> until the return is validated."),
            ("E7", CB, "Validate the return.", "She is <b>En activité</b>; the reprise shows under her détachement."),
        ]),
        ("F. Exit", "Roadmap 3.6. Subject: AR/0104/19 (Ngoy Samuel), married, one child. Irreversible on this agent.", [
            ("F1", CAR, "Open ARPTC/0009/2018 (Mavungu).",
             "<b>Sorti</b>, <b>Sorti le …</b> in the header, the <b>Sortie</b> block with reason and decision; the seniority has stopped; no new-entry button."),
            ("F2", CAR, "Open ARPTC/0012/2024 (Uwimana, no contract), <b>Enregistrer la sortie</b>, yesterday.",
             "Refused: « L'agent n'est sous aucun contrat à cette date. »"),
            ("F3", CAR, "Open AR/0104/19, <b>Enregistrer la sortie</b>: <b>Décès</b>, last day yesterday, with a decision.",
             "The form names the piece (Acte de décès). Saved as <b>Brouillon</b>; the block lists the <b>ayants droit</b>: his wife and his daughter."),
            ("F4", CAR, "<b>Corriger</b>: reason <b>Démission</b>.", "The ayants droit disappear. An agent has one exit: no second button."),
            ("F5", CAR, "<b>Soumettre</b> without, then with, the <b>Lettre de démission</b>.",
             "First refused: « Sortie : pièces obligatoires manquantes (Lettre de démission). » Then <b>Soumise</b>; he is still En activité."),
            ("F6", f"{CB}<br/>{DIR}", "Validate, then approve.", "<b>À approuver</b>, then <b>Sorti</b>."),
            ("F7", DIR, "Agent list as it opens; then <b>Statut</b>: Sorti.", "He has left the default list; the filter finds him with Mavungu."),
            ("F8", PER, "On AR/0104/19, try to add a child born today.",
             "Refused: « L'agent quitte le service le … (démission) : rien ne peut être saisi après cette date. »"),
            ("F9", ADM, f"<b>{URL}/admin/</b>, user demo.formation, <b>Circuit de validation</b>: link it to Mavungu. Sign in as demo.formation. Then <b>unlink it</b>.",
             "Sign-in refused: « Votre compte n'est plus actif : votre sortie de l'ARPTC est enregistrée… ». Once unlinked, demo.formation signs in again."),
        ]),
        ("G. Retirement forecast", "Roadmap 3.7. The date is the day before the 65th birthday or the 30 years of career, whichever comes first.", [
            ("G1", AUD, "Open <b>Retraites</b>.",
             "<b>En retard</b> first: Uwimana, with <b>Données incomplètes</b>. Then one block per year with its count. Mavungu and Ngoy (exited) are absent."),
            ("G2", AUD, "Find Ilunga and Lokwa.", "Reason <b>Limite d'âge</b>; on freshly loaded data, <b>Dans 3 mois</b> and <b>Dans 12 mois</b>."),
            ("G3", AUD, "Set <b>Horizon</b> to 15, then filter by a <b>Service</b> (DT) and a <b>Motif</b>.",
             "15 years shown; the unit includes its sub-units; the counts follow."),
            ("G4", AUD, "<b>Exporter (Excel)</b> with a filter on.", "The same rows in the same order, with the date and the two parameter values in the header."),
            ("G5", CAR, "Open Ilunga's summary.", "<b>Retraite prévue le</b>, same date and tag as the page."),
            ("G6", ADM, f"Type <b>{URL}/agents/retraites</b>.", "<b>Accès refusé</b>: the administrator does not open Agents."),
        ]),
        ("H. Sanctions and distinctions", "Roadmap 3.8. Subject: AR/0103/18 (Lukusa Rebecca). Sanctions are confidential.", [
            ("H1", CAR, "Open ARPTC/0005/2012 (Bahati), <b>Sanctions et distinctions</b>.",
             "A validated blâme, a félicitation, and a retenue of 20 % for 3 months <b>À approuver</b>."),
            ("H2", CAR, "Open AR/0103/18, <b>Nouvelle sanction</b>: Avertissement, then Mise à pied.",
             "The form follows the type: nothing more for the first; <b>Dernier jour</b>, percentage and months for the second."),
            ("H3", CAR, "Mise à pied, effective three days ago: leave the three fields empty; then 120 %; then a decision dated yesterday.",
             "Refused each time: « Obligatoire pour ce type. »; « Le taux de retenue va de 1 à 100 %. »; « La décision ne peut pas être postérieure à la date d'effet. »"),
            ("H4", CAR, "50 %, 1 month, ending in two days, decision dated four days ago. Save, attach, submit.", "<b>Soumise</b>."),
            ("H5", f"{CB}<br/>{DIR}", "Validate, then approve.", "Validated. The status stays <b>En activité</b>: a mise à pied does not change the position."),
            ("H6", CAR, "<b>Nouvelle distinction</b>: Prime exceptionnelle, 250 000 FC. Save, attach, submit; validate as the chef de bureau.",
             "The amount is required. No approval step."),
            ("H7", SOC, "Open the same agent: card and Chronologie.", "The distinction shows; the sanction appears nowhere. No button."),
            ("H8", AUD, "Open the same agent.", "The sanction is readable."),
            ("H9", CAR, "<b>Référentiels → Sanctions et distinctions</b>: correct Mise à pied and change <b>Avec période</b>.",
             "Refused: « Des sanctions de ce type sont déjà enregistrées : la période ne peut plus changer… »"),
        ]),
        ("I. The circuit follows the career", "The effects of 3.3 and 3.4 on Validations. Needs Lokwa's transfer, still submitted by demo.carriere (B8). Do it last, in order, on one day.", [
            ("I1", f"{CB}<br/>{CS}", "Open <b>Validations</b> with each account.", "Lokwa's transfer waits for the chef de bureau, not for the chef de service."),
            ("I2", CS, "On ARPTC/0013/2019 (Kalala), record a mise en disponibilité from <b>yesterday</b>, for a month. Attach, submit.",
             "It goes to demo.direction, the author's superior."),
            ("I3", DIR, "Validate it. Then open <b>Validations</b> as demo.chef-bureau-carriere and demo.chef-carriere.",
             "The transfer has moved to the chef de service; the chef de bureau's list is empty."),
            ("I4", f"{CS}<br/>{DIR}", "Record her <b>Reprise de service</b>, <b>today</b>. Attach, submit, validate.", "She is En activité; the transfer is back in her list."),
            ("I5", f"{CS}<br/>{DIR}", "On ARPTC/0007/2015 (Tshibangu), record an interim of DRH-CAR-GES, Chef de bureau, from today to <b>today</b>. Attach, submit, validate.",
             "Kalala is shown as the replaced holder."),
            ("I6", f"{PER}<br/>{CB}", "Open <b>Validations</b> with each account.", "demo.personnel, interim chef de bureau, now has the transfer; Kalala no longer does."),
            ("I7", PER, "Validate Lokwa's transfer.", "Validated. Tomorrow the interim is over and Kalala validates again."),
            ("I8", AUD, "<b>Journal d'audit</b>, author <b>demo.carriere</b>, then <b>demo.direction</b>.", "Every entry, correction and decision of this guide, with before and after."),
        ]),
    ],
    "illustrations": {
        "B": ("70-affectation-ajouter", "Recording a transfer with its decision."),
        "C": ("73-interim-ajouter", "Recording an interim: the form names the replaced holder."),
        "D": ("76-renouvellement-refuse", "D1: a second renewal is refused."),
        "F": ("79-fiche-sortie", "An agent who has left: status, date and Sortie block."),
        "G": ("81-retraites", "The forecast: overdue agents first, then one block per year."),
        "H": ("84-sanction-ajouter", "A mise à pied asks for its last day and its deduction."),
    },
    "pas_encore": [
        "<b>Carrière</b> in the menu still opens a « not built yet » page: everything is on the agent's summary.",
        "<b>Contract renewals</b> and corrections of validated entries: in the administration site (<b>/admin/</b>).",
        "<b>Pay effects</b> (deductions, premiums, back-pay, final settlement): Milestone 6. Only the record is tested here.",
        "<b>Retirement by 30 years of career</b> is not visible in the demo: its contracts start in 2015. Automated tests cover it.",
        "<b>An entry about your own superior goes to that superior</b>: the circuit follows the author, not the agent concerned. Known; hence demo.chef-carriere in section I.",
        "<b>A sanction's decision document</b> stays listed in the agent's Pièces unless its document type is confidential. Known, to be decided.",
        "<b>Downgrades, evaluations, promotion eligibility lists</b>: later.",
    ],
}  # fmt: skip

# --- Milestone 4 ---------------------------------------------------------------------------------

M4 = {
    "n": 4,
    "titre": "Alerts and notifications",
    "intro": "Every morning SyRH looks for the deadlines coming up, opens an alert for each one that enters one of its "
    "lead times, and tells the profiles concerned: the Alertes page, the bell, the dashboard card and a daily email. "
    "This guide tests what opens an alert, what closes it, who receives it, and that running the engine again changes nothing.",
    "couverture": ("92-alertes-carriere", "The Alertes page, as Gestion de carrière reads it."),
    "duree": "About 1 h 15 for the whole guide",
    "comptes": [
        (PER, "Receives the child, sick leave limit, maternity and internship alerts."),
        (CP, "Receives the same alerts; validates the entry of section C."),
        (CAR, "Receives the five career alerts; edits the alert types."),
        (CB, "Validates the return of section C."),
        (DIR, "Receives every type except the return from maternity leave."),
        (REM, "Receives nothing: no menu entry, no bell."),
        (ADM, "Edits the alert types; receives nothing."),
        (AUD, "Reads the audit log."),
    ],
    "couvre": [
        ("4.1 Alert engine", "TRA-04", "A, C, E"),
        ("4.2 Career alerts", "CAR-04, CAR-15", "A, B, C"),
        ("4.3 Dependant alerts", "ADM-16", "B, C, D"),
        ("4.4 Notifications: bell, « vue », dashboard, email", "TRA-04", "F, G"),
    ],
    "regles": [
        ["Alert", "Lead times (days)", "Closes when", "In the demo"],
        ["Enfant atteignant la limite d'âge", "90, 30", "End of status validated", "Two children of Ilunga"],
        ["Fin de période d'essai", "30, 15", "Date corrected", "Mutombo Ruth"],
        ["Fin de contrat", "90, 30", "Renewal validated", "Kabeya"],
        ["Départ à la retraite", "365, 180, 90", "Date moves", "Ilunga, Lokwa"],
        ["Fin de suspension", "30, 15", "Renewal or return validated", "Ngalula"],
        ["Fin d'intérim", "30, 7", "Date corrected", "Mbuyi"],
        ["Limite de congé de maladie", "30", "The agent comes back", "Bahati"],
        ["Retour de congé de maternité", "15", "Leave shortened or cancelled", "Mwamba"],
        ["Congés de maladie répétés", "At once", "Fewer than 3 in 12 months", "Mbuyi"],
        ["Fin de stage", "30, 7", "Extended, shortened or cancelled", "Ngalula Merveille"],
    ],
    "regles_intro": "The last four types came with Milestone 5 and run on the same engine. An exited agent never has an "
    "open alert, and only validated entries count. The demo dates are relative to the day the data was loaded: load it "
    "on the day of the test, or some alerts will already be past due.",
    "commandes": True,
    "sections": [
        ("A. The engine", "Roadmap 4.1. Commands run in backend/, or in /srv/syrh/backend on the test server with <b>uv run --no-sync</b>.", [
            ("A1", SHELL, "Run <b>calculer_alertes</b>, then run it again.",
             "« Calcul du … : Réussi — N ouverte(s)… ». The second run says <b>0 ouverte(s), 0 échue(s), 0 résolue(s)</b>: no duplicate."),
            ("A2", CAR, "Open <b>Alertes</b>.", "<b>Dernier calcul le …</b> shows today with its totals. It is orange when no run took place today, red when the last one failed."),
            ("A3", SHELL, "Run <b>planifier_alertes</b> with the worker running.", "« Calcul des alertes mis en file »; the worker log shows the task; the page's line shows the new time."),
            ("A4", SHELL, "On the server: <b>systemctl list-timers syrh-alertes.timer</b>.", "Next start at 06:00, Kinshasa time."),
        ]),
        ("B. The Alertes page and who receives what", "Roadmap 4.1 to 4.3. Compare with the table of section 2.", [
            ("B1", CAR, "Open <b>Alertes</b>, then the <b>Type d'alerte</b> list.",
             "Soonest first. Five types only: période d'essai, contrat, retraite, suspension, intérim. No child, no sick leave."),
            ("B2", CAR, "Read the row of Mutombo Ruth, then those of Ilunga's retirement.",
             "Due date and days left (red within 30 days, orange within 90), the person, the object, the type and the <b>Délai atteint</b>. One row per lead time reached: three for Ilunga (365, 180 and 90 days)."),
            ("B3", CAR, "Click the person.", "The agent's summary opens."),
            ("B4", PER, "Open <b>Alertes</b>.", "Children, sick leave limit, return from maternity leave, end of internship. No career alert. The internship row opens the intern's page."),
            ("B5", DIR, "Open <b>Alertes</b>.", "Everything above except the return from maternity leave, plus <b>Congés de maladie répétés</b> (Mbuyi), which no other profile sees."),
            ("B6", REM, f"Look at the menu and the top bar; type <b>{URL}/alertes</b>.", "No <b>Alertes</b> entry, no bell, no dashboard card; <b>Accès refusé</b>."),
            ("B7", PER, "Switch <b>Ouvertes</b> to <b>Échues</b>, then <b>Résolues</b>.", "The alerts closed in the last 90 days, with the day they closed. Empty on fresh data."),
        ]),
        ("C. An alert closes by itself", "Nothing is closed by hand: the next run does it, once the entry is validated. Run calculer_alertes where the step says so.", [
            ("C1", PER, "On ARPTC/0003/2010 (Ilunga), <b>Fin de qualité</b> for Esther: Mariage de l'enfant, two days ago. Attach the Acte de mariage, submit. <b>Run the engine.</b>",
             "« 0 résolue(s) »: a pending entry changes nothing."),
            ("C2", CP, "Validate it. <b>Run the engine.</b>", "« 2 résolue(s) »: her 90 and 30-day rows move to <b>Résolues</b>. Her brother David's alert stays open."),
            ("C3", f"{CAR}<br/>{CB}", "On ARPTC/0010/2020 (Ngalula), record a <b>Reprise de service</b> for today with a decision; attach, submit, validate. <b>Run the engine.</b>",
             "The <b>Fin de suspension</b> alert is resolved."),
            ("C4", DIR, "Filter on <b>Résolues</b>.", "The rows of C2 and C3 are there with today's date. None was deleted."),
        ]),
        ("D. Alert types", "Roadmap 4.1. Référentiels → Alertes. Put the values back in D6.", [
            ("D1", PER, "Open <b>Référentiels → Alertes</b>.", "Every type with lead times, profiles and state; no pencil: read only."),
            ("D2", CAR, "Pencil on <b>Enfant atteignant la limite d'âge</b>: lead times empty, then <b>60, 60</b>, then <b>0</b>, then <b>800</b>.",
             "All refused: « Indiquez au moins un délai d'alerte. »; « Un délai figure deux fois : 60 jours. »; « Chaque délai est un nombre de jours de 1 à 730. »"),
            ("D3", CAR, "Enter <b>120, 60, 30</b>, save. Queue a run with <b>planifier_alertes</b>.",
             "New rows for David, one per new lead time reached (120, and 60 once he is within 60 days). His 90-day row stays open."),
            ("D4", CAR, "Switch <b>Fin d'intérim</b> to inactive. Run the engine.", "Its open alerts are resolved."),
            ("D5", CAR, "Add the profile <b>Social</b> to <b>Fin de contrat</b>; sign in as demo.social.", "demo.social now has <b>Alertes</b> and the bell, with the contract alerts only."),
            ("D6", CAR, "Put back 90, 30; <b>Fin d'intérim</b> active; remove Social. Run the engine.", "The interim alert opens again; demo.social loses the menu entry."),
            ("D7", AUD, "<b>Journal d'audit</b>, author demo.carriere.", "Each change of type, before and after."),
        ]),
        ("E. Missing parameter", "Roadmap 4.2. Only on a local database: it stops a kind of alert for everyone.", [
            ("E1", CAR, "<b>Référentiels → Paramètres</b>: close <b>Âge de la retraite</b> as of today. Run the engine.",
             "The run succeeds and warns: « Aucune valeur du paramètre « Âge de la retraite »… Aucune alerte de retraite n'a été calculée. » The open retirement alerts are resolved; the other kinds are computed."),
            ("E2", CAR, "Add the parameter again: 65, from today. Run the engine.", "No warning; the retirement alerts open again."),
        ]),
        ("F. Bell, « vue » and dashboard", "Roadmap 4.4. « Vue » is per user: use two recipients of the same alerts.", [
            ("F1", CAR, "Look at the bell, then open it.", "The number of new alerts (« 9+ » past nine). Ten at most in the panel, new ones first with a red dot."),
            ("F2", CAR, "Click one.", "The Alertes page opens, the number drops by one. The others keep <b>Nouvelle</b>: opening the page marks nothing."),
            ("F3", CAR, "<b>Marquer comme vue</b> on a row, then <b>Tout marquer comme vu</b>.", "The tags go; the bell shows no number."),
            ("F4", DIR, "Open the bell.", "The same alerts are still new for the Direction RH."),
            ("F5", DIR, "Open the <b>Tableau de bord</b>.", "<b>Mes alertes</b>: the number of new ones and the five soonest; <b>Voir toutes les alertes</b> opens the page."),
            ("F6", DIR, "Open the panel on a phone-sized window and in the dark theme.", "It fits the screen and stays readable."),
        ]),
        ("G. The daily email", "Roadmap 4.4. Without EMAIL_URL the worker prints the emails in its log. Only planifier_alertes sends them, not calculer_alertes.", [
            ("G1", CP, "Your name → <b>Mes préférences</b>: switch off <b>Recevoir le résumé quotidien par courriel</b>.", "Saved at once; the page shows the account's address."),
            ("G2", CAR, "Make a new alert appear: lead times <b>150, 90, 30</b> on the child alert. Run <b>planifier_alertes</b>; read the worker log.",
             "One email each to personnel@ and direction@syrh.example, none to chef-personnel@ (opted out) nor carriere@ (not concerned)."),
            ("G3", SHELL, "Read one email.", "« SyRH — N nouvelle(s) alerte(s) du … »: in French, text and HTML, grouped by type, with due date, person, object, lead time and the link to Alertes."),
            ("G4", SHELL, "Run <b>planifier_alertes</b> again, then <b>envoyer_resume</b>.", "No email; « 0 résumé(s) envoyé(s), 0 erreur(s) »."),
            ("G5", f"{CP}<br/>{CAR}", "Switch the email back on; put the lead times back to 90, 30.", "Saved."),
        ]),
    ],
    "illustrations": {
        "B": ("89-alertes", "The alerts Administration du personnel receives."),
        "D": ("91-type-alerte-modifier", "Changing the lead times of an alert type."),
        "F": ("94-cloche", "The bell's panel, new alerts first."),
    },
    "pas_encore": [
        "<b>Real emails</b>: the test server has no mail server yet (EMAIL_URL).",
        "<b>A failed run</b> (red line, error shown to the administrator) is hard to provoke by hand: automated tests cover it.",
        "<b>Two rows for one deadline</b> within two lead times is intended, on the page and in the email.",
        "<b>Contract renewals</b> are entered in <b>/admin/</b> for now.",
        "<b>The rest of the dashboard</b> shows example figures, marked <i>Données de démonstration</i>, and overflows on a phone. Known.",
    ],
}  # fmt: skip

# --- Milestone 5 ---------------------------------------------------------------------------------

M5 = {
    "n": 5,
    "titre": "Administration du personnel",
    "intro": "Milestone 5 covers absences and their effect on pay, annual leave, sick and maternity leave, overtime, the "
    "monthly statement for pay, the attendance report, and two registers apart from the agents: interns and day "
    "labourers. Each section tests one feature: the normal path, what SyRH must refuse and with which message, the "
    "figures, and who may not do it.",
    "couverture": ("107-absences-paie", "Relevé pour la paie: the month's days, overtime and corrections."),
    "duree": "About 3 h 30 for the whole guide",
    "comptes": [
        (PER, "Enters absences, leave, overtime, interns, day labourers; submits the statements."),
        (CP, "Validates the entries of demo.personnel; corrects the identity of a validated intern."),
        (DIR, "Approves leave beyond the balance, sick leave past six months, overtime past the ceiling."),
        (CAR, "Edits the reference data; hires an intern or a day labourer."),
        (REM, "Reads the statements, the allowances and the amounts."),
        (SOC, "Reads absences and the certificat médical; no amounts."),
        (FOR, "Reader without the confidential pieces."),
        (AUD, "Reads the attendance report and the audit log."),
    ],
    "couvre": [
        ("5.1 Absence types", "ADM-02", "A"),
        ("5.2 Absences", "ADM-02, ADM-03", "B"),
        ("5.3 Annual leave", "ADM-04", "C"),
        ("5.4 Maternity and sickness", "ADM-05, ADM-06", "D"),
        ("5.5 Days of absence for pay", "ADM-01, ADM-07", "F, G"),
        ("5.6 Overtime", "ADM-09, ADM-10", "E, G"),
        ("5.7 Monthly attendance report", "ADM-08", "H"),
        ("5.8 Interns", "ADM-19, 20, 22, 23", "I"),
        ("5.9 Day labourers", "ADM-21, 22, 23", "J"),
    ],
    "regles": [
        ["Figure", "Days counted", "What counts"],
        ["Congé annuel", "Monday to Friday, no holidays", "Validated and submitted leave, against the balance"],
        ["Cumul de maladie", "Calendar days over 12 months", "Validated and submitted sick leave; six months = 181 to 184 days"],
        ["Relevé pour la paie", "Monday to Saturday, no holidays; a full month = 26", "Validated absences that change pay; frozen once submitted"],
        ["Présences", "Monday to Friday, no holidays", "Every validated absence, paid or not; always live"],
        ["Primes de stage", "Calendar days ÷ days of the month", "Validated internships with an allowance"],
        ["Jours prestés", "The days ticked, Sundays included", "Days × daily rate; frozen once submitted"],
    ],
    "regles_intro": "The same absence gives different numbers on different pages, on purpose. Everything entered by "
    "demo.personnel is validated by demo.chef-personnel. It goes on to the Direction RH in three cases only: leave beyond "
    "the balance, sick leave past six months in 12, overtime past the monthly ceiling (10 h in the demo).",
    "sections": [
        ("A. Reference data", "Roadmap 5.1, 5.3, 5.6, 5.8. The rates and the ceiling of the demo are invented.", [
            ("A1", CAR, "<b>Référentiels → Absences</b>.", "Seven types with effect on pay, piece, longest duration and tags: Nature (maladie, maternité), Compte sur le congé, Absentéisme."),
            ("A2", CAR, "<b>Corriger</b> Maladie and change its effect on pay.", "Refused: « Des absences de ce type sont déjà enregistrées : l'effet sur la paie ne peut plus changer… »"),
            ("A3", CAR, "Add a type <b>TST-initials</b>, Rémunérée, no piece, <b>Sans validation</b>.", "Listed with its tag. Used in B9."),
            ("A4", CAR, "<b>Jours fériés</b>: add a holiday with this year, on a working day of next week.", "Shown in calendar order. Used in C4."),
            ("A5", CAR, "<b>Heures supplémentaires</b>, <b>Types de stage</b>, <b>Paramètres</b>.", "Four bands with their rates; two kinds of internship; days of leave per month, 26 days, night 19 h to 5 h, ceiling 10 h."),
            ("A6", PER, "Open the same tabs.", "Read only."),
        ]),
        ("B. Absences", "Roadmap 5.2. Subject: AR/0103/18 (Lukusa Rebecca), <b>Absences</b> card of her summary.", [
            ("B1", PER, "<b>Ajouter une absence</b>: Maladie, from six to two days ago, no certificate. Save, then <b>Soumettre</b>.",
             "Saved as <b>Brouillon</b>, 5 days. Submission refused: « Absence : pièces obligatoires manquantes (Certificat médical). »"),
            ("B2", PER, "<b>Corriger</b>: upload a PDF as the certificate; submit.", "<b>Soumise</b>; the piece is also in her documents."),
            ("B3", PER, "Add an Absence autorisée three days ago.", "Refused: « L'agent est déjà absent sur une partie de ces jours : Maladie du … au … »"),
            ("B4", CP, "Validate the maladie.", "<b>Validée</b>. <b>Corriger</b> has gone; <b>Retour anticipé</b> and <b>Annuler l'absence</b> appear for demo.personnel."),
            ("B5", PER, "<b>Retour anticipé</b>: last day absent four days ago.", "3 days; « fin prévue le … » keeps the planned date."),
            ("B6", f"{PER}<br/>{CP}", "Add an Absence autorisée for yesterday, submit, validate; then <b>Annuler l'absence</b> without, then with, a reason.",
             "The reason is required. The absence stays on the card, <b>Annulée</b>, and no longer counts."),
            ("B7", PER, "On ARPTC/0010/2020 (Ngalula, en disponibilité), add any absence. (Skip if her return was recorded with the Milestone 4 guide.)", "Refused: « L'agent est en disponibilité ou détaché sur une partie de la période. »"),
            ("B8", f"{SOC}<br/>{FOR}", "Open AR/0103/18 with each account.", "Social opens the certificate; Formation sees <b>Pièce confidentielle</b>. Neither has a button."),
            ("B9", PER, "Add an absence of your type of A3, next month.", "<b>Validée</b> as soon as it is saved, without the circuit."),
            ("B10", FOR, "Menu <b>Absences</b>: filter by name, type, service, period, status.", "25 a page, newest first. A row opens the agent at the Absences card."),
        ]),
        ("C. Annual leave", "Roadmap 5.3. Subject: AR/0102/17 (Mutombo Gédéon), <b>Congé annuel</b> card.", [
            ("C1", PER, "Read the card; switch to last year and back.",
             "Report, Acquis (so far and for the year, with the seniority bonus: 1 day for 5 years), Pris, En attente, Solde = report + acquis − pris − en attente."),
            ("C2", f"{PER}<br/>{CP}", "<b>Solde initial</b>: this year, <b>4,5</b> days, a reason. Submit; validate.", "The report becomes 4,5 (<b>Solde initial</b>) and the balance follows. It can no longer be corrected, and no second one can be added."),
            ("C3", PER, "Open ARPTC/0013/2019 (Kalala).", "A negative opening balance (−2) is accepted and comes off her days."),
            ("C4", PER, "On AR/0102/17, add a Congé annuel from Monday to Sunday of the week of your holiday (A4).", "The form counts <b>4 jours ouvrés</b> (the weekend and the holiday are out) and the balance after."),
            ("C5", f"{PER}<br/>{CP}", "Save, submit, validate.", "No approval step. <b>Pris</b> goes up by 4."),
            ("C6", PER, "Add a Congé annuel of two months starting after it.", "Orange warning: beyond the balance, approval of the Direction RH needed. Saving stays possible."),
            ("C7", f"{PER}<br/>{CP}<br/>{DIR}", "Submit; validate; then open <b>Validations</b> as the directeur and reject with a reason.", "<b>À approuver</b>, with « Au-delà du solde : N jours. ». Once rejected, the days no longer count."),
            ("C8", FOR, "<b>Planning des congés</b>: change month and service; point at a day.", "One row per agent; validated filled, awaiting hatched, weekends and holidays shaded. The name opens the Congé annuel card."),
        ]),
        ("D. Sick and maternity leave", "Roadmap 5.4. Subjects: AR/0103/18 and AR/0105/21 (women), AR/0102/17 (man).", [
            ("D1", PER, "AR/0103/18, Maladie, over seven months.", "Refused: « Le type « Maladie » permet 6 mois au plus… »"),
            ("D2", PER, "Same agent, ten days next month; do not save.", "« Cumul de maladie sur 12 mois : N jours sur … » under the dates; it includes the sick leave of section B."),
            ("D3", PER, "Open ARPTC/0005/2012 (Bahati). Add a Maladie of 30 days from the day after his current leave; do not save.", "Orange warning: past six months of cumul, approval needed."),
            ("D4", DIR, "<b>Validations</b>: the sick leave of ARPTC/0007/2015 (Tshibangu).", "« Au-delà de six mois de maladie : N jours ». Leave it or approve it."),
            ("D5", PER, "On AR/0102/17, open the type list.", "<b>Maternité</b> is not offered for a man."),
            ("D6", PER, "On AR/0105/21, Maternité from next week, with a certificate.", "The last day is set three months later, minus one day, and cannot be typed."),
            ("D7", f"{PER}<br/>{CP}", "Save, submit, validate. On ARPTC/0015/2017 (Mwamba), use <b>Date de naissance</b>.", "The actual birth date is recorded after validation, without moving the leave. A future date is refused."),
            ("D8", f"{REM}<br/>{CAR}", "Open Mwamba.", "The leave shows, the birth dates do not."),
        ]),
        ("E. Overtime", "Roadmap 5.6. Subject: AR/0102/17 (Mutombo Gédéon). Choose past days of one month, with no absence.", [
            ("E1", PER, "<b>Heures supplémentaires → Ajouter des heures</b>: the agent, a past <b>Saturday</b>, 18:00 to 02:00.",
             "8 h, ending the next day: <b>1 h jour ouvrable, 5 h nuit, 2 h repos hebdomadaire</b>."),
            ("E2", PER, "Try without the signed document; 08:00 to 21:00; tomorrow; an authorisation dated after the work.",
             "« Joignez l'autorisation signée. »; « 12 heures au plus par saisie. »; « Ce travail n'est pas terminé… »; « L'autorisation ne peut pas être postérieure au travail. »"),
            ("E3", PER, "Add a second agent on leave that day: ARPTC/0015/2017 (Mwamba), during her maternity leave.", "Refused, naming her and why. <b>Nothing is saved</b>, not even for the first agent."),
            ("E4", PER, "Remove her, <b>Enregistrer et soumettre</b>.", "<b>Soumise</b>; the authorisation is in the agent's documents."),
            ("E5", PER, "Add 3 h on a weekday of the <b>same month</b>.", "Warning: « Au-delà du plafond mensuel : 11 h sur 10 h. » It can be saved."),
            ("E6", f"{CP}<br/>{DIR}", "Validate both.", "The first is in force; the second goes to the directeur with that reason. Approve it."),
            ("E7", PER, "Add an Absence autorisée on the day of E5.", "Refused: « L'agent a des heures supplémentaires le … : faites-les annuler ou rejeter d'abord. »"),
            ("E8", PER, "Summary, <b>Heures supplémentaires</b> card: <b>Annuler les heures</b> on E5, with a reason.", "<b>Annulée</b>, kept on the card; the month's total goes down."),
            ("E9", FOR, "Open the page and the card.", "Readable; no <b>Ajouter des heures</b>."),
        ]),
        ("F. Entering a month for a service", "Roadmap 5.5. Relevé pour la paie → Saisie du mois. Pick days without absences.", [
            ("F1", PER, "Service DRH-CAR, this month. Open the type list.", "Only types without a piece or rules of their own, such as Absence autorisée and Absence injustifiée."),
            ("F2", PER, "Absence injustifiée. For Lukusa, click a Friday, the Saturday and the Monday; for another agent, a Friday and the Monday. Try a Sunday.",
             "Sundays and holidays cannot be clicked. Existing absences are in violet, hatched until validated."),
            ("F3", PER, "Try to change the service.", "Locked while days are chosen; <b>Tout effacer</b> frees it."),
            ("F4", PER, "<b>Enregistrer et soumettre</b>.", "Three absences: one from Friday to Monday, and two of one day (a Saturday left out separates)."),
            ("F5", CP, "<b>Validations</b>: validate Lukusa's, leave the others.", "Validated one by one. The others are listed as pending in G5."),
        ]),
        ("G. The monthly statement for pay", "Roadmap 5.5, 5.6. Last month is already validated in the demo. Submitting this month cannot be undone once validated.", [
            ("G1", PER, "<b>Relevé pour la paie</b>, last month.", "Validated and frozen; no <b>Soumettre le relevé</b>."),
            ("G2", PER, "This month.", "Days by effect (Non rémunérée, Retenue sur salaire, Transport non versé) with calendar days beside; overtime by band; <b>Corrections des mois précédents</b>: +2 days for Kabeya, −1 for Kanku."),
            ("G3", PER, "Check Lukusa's line by hand. Check that a congé annuel is absent.", "Friday, Saturday and Monday = 3 days non rémunérés; her sick days are under Retenue. Paid absences are left out."),
            ("G4", PER, "Go to next month.", "It cannot be submitted: « Ce mois n'a pas encore commencé… »"),
            ("G5", PER, "This month: <b>Soumettre le relevé</b>.", "The dialog lists what is not validated yet: not counted, not blocking. Then <b>Soumise</b>, figures fixed."),
            ("G6", CP, "<b>Validations</b>: open the month, reject with a reason.", "The reason shows on the page for demo.personnel."),
            ("G7", f"{PER}<br/>{CP}", "Submit the month again from the page; validate.", "In <b>Mes saisies</b> the rejected one cannot be resubmitted; the new one is validated."),
            ("G8", PER, "Cancel Lukusa's absence of F4; open this month, then next month.", "This month does not move. Next month shows −3 days under Corrections."),
            ("G9", f"{REM}<br/>{SOC}", "Open the page with each account.", "Rémunération reads, without <b>Saisie du mois</b> or <b>Soumettre</b>. Social has no menu entry; the address gives <b>Accès refusé</b>."),
        ]),
        ("H. The attendance report", "Roadmap 5.7. Présences. Use last month.", [
            ("H1", PER, "Last month, <b>Par agent</b>. Check one row by hand.", "Attendus = présents + every absence column. Weekends and holidays are out."),
            ("H2", PER, "<b>Par service</b>; then choose one service.", "A unit includes those below it; the total follows."),
            ("H3", PER, "This month; then next month.", "This month stops today; next month cannot be opened."),
            ("H4", CAR, "<b>Référentiels → Absences</b>: correct Congé annuel, <b>Compte dans l'absentéisme</b>. Reload the report as demo.personnel, then put it back.", "Allowed on a type in use. The column gets a * and the rate goes up; then back."),
            ("H5", AUD, "<b>Exporter (Excel)</b> and <b>Imprimer</b>.", "Two sheets, the figures of the page; A4 landscape."),
            ("H6", REM, f"Type <b>{URL}/personnel</b>.", "<b>Accès refusé</b>."),
        ]),
        ("I. Interns", "Roadmap 5.8. A register apart: an intern is in no agent list, count or pay. Use your initials in the names.", [
            ("I1", PER, "<b>Stagiaires → Ajouter un stagiaire</b>: Mbala Nsimba Grâce, born 04/05/2002.", "The existing intern is shown: use <b>Ajouter un stage</b> on her page instead."),
            ("I2", PER, "A fictional person; internship from 20 days ago to <b>today</b>, supervisor Kabeya, allowance −5, then 100 USD. <b>Enregistrer et soumettre</b>.", "−5 refused: « La prime doit être positive… ». Then <b>Soumise</b>."),
            ("I3", CP, "Validate.", "The internship no longer changes. demo.personnel can still edit phone and email, not the name; demo.chef-personnel can correct the name."),
            ("I4", PER, "Add a second internship over the same dates.", "Refused: « Ce stagiaire a déjà un stage du … au … »"),
            ("I5", f"{PER}<br/>{CP}", "On Ngalula Merveille: <b>Prolonger ou terminer</b>, one month later, with a reason. Validate.", "The new last day counts once validated; the first one stays on the page. After the next run, the Fin de stage alert follows."),
            ("I6", PER, "Add a document, then withdraw it with a reason.", "Kept, marked withdrawn. demo.social sees neither documents, phone nor email."),
            ("I7", PER, "On your intern: <b>Établir l'attestation</b>; print; open it again.", "A number <b>ATS/year/nnnn</b>, the same when reopened; A4. No button on an internship still running."),
            ("I8", PER, "Try to extend that internship.", "No longer possible: « L'attestation de ce stage est établie : il ne change plus. »"),
            ("I9", REM, "<b>Primes du mois</b>; <b>Exporter (Excel)</b>.", "Full month: full allowance. Partial: allowance × days ÷ days of the month, to the cent. The file matches."),
            ("I10", CAR, "On your intern, <b>Engager</b>; contract from today, then from tomorrow.", "Identity filled in. Today refused: the contract starts after the last day. Then hired; the two pages link to each other."),
        ]),
        ("J. Day labourers", "Roadmap 5.9. Same register rules as the interns. Use your initials in the names.", [
            ("J1", PER, "<b>Journaliers → Ajouter un journalier</b>: a fictional person, DAF-LOG, task Manutention, this month from the 1st to the last day, rate 0, then 12 USD. Submit.", "0 refused: « Le taux journalier doit être positif. » Then <b>Soumise</b>."),
            ("J2", PER, "<b>Jours prestés</b>, this month.", "No open box for that person before validation."),
            ("J3", f"{CP}<br/>{PER}", "Validate; tick two weekdays and a past Sunday; <b>Enregistrer</b>.", "Days after today are closed. 3 days × 12 = 36 USD: the Sunday is paid at the normal rate."),
            ("J4", PER, "On the person's page: <b>Annuler l'engagement</b>; then <b>Prolonger ou terminer</b>, ending before the last ticked day.", "Both refused: « Des jours sont déjà prestés… »; « Le … est déjà presté : l'engagement ne peut pas finir avant. »"),
            ("J5", PER, "Read the statement below the grid.", "One line per engagement; under <b>Corrections des mois précédents</b>, 1 day for Makiese (12,50 USD). The total adds up."),
            ("J6", f"{PER}<br/>{CP}", "<b>Soumettre le relevé</b>; validate.", "Lines fixed."),
            ("J7", PER, "Tick one more past day of this month; open next month.", "Accepted; this month's lines do not move; the day comes under next month's corrections."),
            ("J8", f"{REM}<br/>{SOC}", "Open <b>Journaliers</b> with each account.", "Rémunération reads rates, days and amounts, without ticking. Social sees the register without any amount."),
            ("J9", CAR, "<b>Engager</b> the person; contract from tomorrow.", "Works as in I10: the contract starts after the last day worked."),
            ("J10", AUD, "<b>Journal d'audit</b>, author <b>demo.personnel</b>.", "Every entry of this guide. No birth date of a maternity leave and no amount of a day labourer."),
        ]),
    ],
    "illustrations": {
        "C": ("102-absence-solde", "A congé annuel beyond the balance."),
        "D": ("106-absence-maternite", "Maternity leave: SyRH sets the last day."),
        "E": ("112-heures-dialog", "The bands of a Saturday night, and the ceiling warning."),
        "F": ("109-saisie-mois", "Saisie du mois: click the days of each agent."),
        "H": ("114-presences", "The attendance report by agent."),
        "I": ("120-attestation", "The internship certificate."),
        "J": ("125-jours-prestes", "Jours prestés: the grid, then the statement."),
    },
    "pas_encore": [
        "<b>Amounts withheld or paid</b> for absences and overtime: Milestone 6. Here, days and hours only.",
        "<b>No time clock</b>: an agent is present unless an absence says otherwise.",
        "<b>Group validation</b>: the absences of Saisie du mois are validated one by one. Known.",
        "<b>The reason (Motif) of a sick leave</b> is read by every profile that opens Agents: do not type a diagnosis.",
        "<b>The certificate is printed from live data</b>: a name corrected later shows on the next printout. Templates come with 9.1.",
        "<b>An issued certificate cannot be withdrawn.</b> Intended.",
    ],
}  # fmt: skip


def insecable(texte):
    """Keeps the French quotes, colons and semicolons with their word."""
    for avant, apres in (("« ", "«\u00a0"), (" »", "\u00a0»"), (" :", "\u00a0:")):
        texte = texte.replace(avant, apres)
    return texte


def checklist(rows):
    """The Milestone 2 checklist, with a first column wide enough for « A10 »."""
    data = [["#", "Account", "What to do", "What you should see", "OK?"]]
    for tid, account, todo, expected in rows:
        data.append([p(tid, "cellb"), mono(account, 7), p(insecable(todo), "cell"),
                     p(insecable(expected), "cell"), p("☐ OK<br/>☐ Issue", "box")])  # fmt: skip
    return table(data, [11 * mm, 41 * mm, 51 * mm, 54 * mm, 17 * mm])


def commandes():
    """The commands the Milestone 4 steps name."""
    prefixe = "uv run python manage.py"
    rows = [["Command (from backend/)", "What it does"]]
    for cmd, effet in (
        (f"{prefixe} calculer_alertes", "Computes the alerts now, without the worker and without email"),
        (f"{prefixe} planifier_alertes", "Queues the run for the worker, as the timer does; then emails"),
        (f"{prefixe} db_worker", "The worker, locally (on the server: the syrh-worker service)"),
        (f"{prefixe} envoyer_resume", "Sends the emails of the last run that were not sent"),
        ("sudo journalctl -u syrh-worker -n 100", "On the server: the worker's log, emails included"),
    ):
        rows.append([mono(cmd, 7.5), effet])
    return table(rows, [84 * mm, WIDTH - 84 * mm])


def preparation(sujets):
    """Loading the demo data and, where the steps use them, the five test subjects."""
    parts = [
        p("Before you start", "h2"),
        p("The server must run the current <b>main</b> with the demo data of docs/deployment.md (« Demo data »), "
          "loaded on the day of the test if possible: its dates are relative to that day."),
        p(SUJETS),
        p("If they are missing: as <b>demo.direction</b>, <b>Agents → Importer des dossiers</b>, choose "
          "<b>docs/demo/import-dossiers.xlsx</b> from the repository, <b>Vérifier</b>, <b>Importer</b>."),
    ]  # fmt: skip
    return parts if sujets else parts[:2]


def build(guide):
    n, titre = guide["n"], guide["titre"]
    out = ROOT / "docs" / "test-guide" / f"syrh-test-guide-milestone-{n}.pdf"

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Arial", 7.5)
        canvas.setFillColor(GREY)
        canvas.drawString(18 * mm, 10 * mm, f"SyRH — Milestone {n} test guide · Test data only")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
        canvas.setStrokeColor(LIME)
        canvas.setLineWidth(2)
        canvas.line(18 * mm, A4[1] - 12 * mm, A4[0] - 18 * mm, A4[1] - 12 * mm)
        canvas.restoreState()

    image, legende = guide["couverture"]
    story = [
        Spacer(1, 6 * mm),
        p("SyRH", "title"),
        p(f"Test guide · Milestone {n} — {titre}", "subtitle"),
        p(f"For developers · Système de gestion des ressources humaines de l'ARPTC · {jour_fr(date.today())}", "smallgrey"),
        Spacer(1, 8 * mm),
        p(guide["intro"]),
        Spacer(1, 3 * mm),
        boxed([
            ["Address", f"<b>{URL}</b>"],
            ["Network", "ARPTC local network only (office network or VPN)"],
            ["Browser", "A recent Chrome, Edge, Firefox or Safari; Excel for the exports; any small PDF for the pieces"],
            ["Accounts", "Demo accounts, all with the password of section 1"],
            ["Data", "Fictional. Add and change freely: nothing here reaches real records. Run the guide once per data load."],
            ["Time", f"{guide['duree']}; {sum(len(s[2]) for s in guide['sections'])} tests."],
        ]),  # fmt: skip
        Spacer(1, 4 * mm),
        shot(image, width=WIDTH * 0.8, crop_height=1290, caption=legende),
    ]

    # 1. Accounts and coverage
    pw = Table([[p("Password for all accounts", "cellb"),
                 Paragraph(f"<font name='Courier-Bold' size='13'>{PASSWORD}</font>", S["cell"])]],
               colWidths=[50 * mm, WIDTH - 50 * mm])  # fmt: skip
    pw.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIME_SOFT), ("BOX", (0, 0), (-1, -1), 1, LIME),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7), ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]))  # fmt: skip
    rows = [["User name", "Profile", "Linked agent and post", "In this milestone"]]
    for user, role in guide["comptes"]:
        rows.append([mono(user, 6.6, bold=True), *POSTES[user], role])
    couvre = [["Feature (roadmap)", "Requirements", "Sections"], *map(list, guide["couvre"])]
    story += [
        PageBreak(),
        p("1. Who tests what", "h1"),
        pw,
        Spacer(1, 4 * mm),
        table(rows, [42 * mm, 34 * mm, 46 * mm, WIDTH - 122 * mm]),
        Spacer(1, 2 * mm),
        p("Please don't change these accounts' passwords: other testers share them.", "small"),
        Spacer(1, 2 * mm),
        KeepTogether([p("Features covered", "h2"),
                      table(couvre, [100 * mm, 40 * mm, WIDTH - 140 * mm])]),
    ]  # fmt: skip

    # 2. Preparation and rules
    colonnes = {3: [42 * mm, 58 * mm, WIDTH - 100 * mm],
                4: [56 * mm, 38 * mm, 44 * mm, WIDTH - 138 * mm]}[len(guide["regles"][0])]  # fmt: skip
    story += [PageBreak(), p("2. Preparation and rules", "h1"), *preparation(n != 4),
              p("The rules to keep in mind", "h2"), p(guide["regles_intro"]),
              table(guide["regles"], colonnes)]  # fmt: skip
    if guide.get("commandes"):
        story += [KeepTogether([p("Commands used in the steps", "h2"), commandes()])]

    # 3. Checklist
    story += [
        PageBreak(),
        p("3. What to test", "h1"),
        p("Each line names the account to sign in with; two accounts mean one after the other. Tick <b>OK</b> when "
          "you see what the last column describes, <b>Issue</b> otherwise, and write what you saw on the last page. "
          "Refusals matter as much as successes: check the message and that nothing was saved."),
    ]  # fmt: skip
    for titre_section, intro, tests in guide["sections"]:
        story += [CondPageBreak(60 * mm), p(titre_section, "h2"), p(intro, "small"), Spacer(1, 2 * mm), checklist(tests)]
        if titre_section[0] in guide["illustrations"]:
            name, caption = guide["illustrations"][titre_section[0]]
            story.append(shot(name, width=WIDTH * 0.66, crop_height=1290, caption=caption))

    # 4-5. Not tested here, notes
    notes = [["Test #", "Account", "What you saw"]] + [["", "", ""] for _ in range(12)]
    t = table(notes, [18 * mm, 34 * mm, WIDTH - 52 * mm], zebra=False)
    t.setStyle(TableStyle([("TOPPADDING", (0, 1), (-1, -1), 11), ("BOTTOMPADDING", (0, 1), (-1, -1), 11)]))
    story += [
        PageBreak(),
        p("4. Known limits, not to report", "h1"),
        *bullets(guide["pas_encore"]),
        Spacer(1, 6 * mm),
        p("5. Your notes", "h1"),
        p("For each issue: the test number, the account, what you did and what you saw. A screenshot helps."),
        t,
        Spacer(1, 4 * mm),
        KeepTogether([boxed([["Tester", ""], ["Commit", ""], ["Date", ""]], 24 * mm)]),
    ]

    out.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=18 * mm, bottomMargin=18 * mm,
                            title=f"SyRH — Milestone {n} test guide", author="SyRH")  # fmt: skip
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(f"wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    for guide in (M3, M4, M5):
        if not sys.argv[1:] or str(guide["n"]) in sys.argv[1:]:
            build(guide)
