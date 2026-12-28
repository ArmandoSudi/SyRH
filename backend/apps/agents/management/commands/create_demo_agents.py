from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.accounts.management.commands.create_demo_users import lier_comptes_demo
from apps.agents.documents import create_document
from apps.agents.durees import Seuils, ajoute_mois
from apps.agents.management.commands.demo_files import pdf, png
from apps.agents.models import (
    Affectation,
    Agent,
    Classement,
    CompteBancaire,
    Conjoint,
    Contrat,
    Coordonnees,
    Distinction,
    Document,
    Enfant,
    FinDependance,
    Interim,
    PieceJointe,
    Reprise,
    Sanction,
    Sortie,
    Suspension,
)
from apps.agents.validation import ouvrir_operation
from apps.referentiels.models import (
    Banque,
    Echelon,
    Fonction,
    Grade,
    MotifSortie,
    TypeContrat,
    TypeDistinction,
    TypeDocument,
    TypeSanction,
    TypeSuspension,
    UniteOrganisationnelle,
)
from apps.validations import services

# matricule, nom, postnom, prénom, sexe, date and place of birth[, nationality].
# Fictional agents, for development only: the real ones come with the data
# import of phase 2.15. Matricules in the payslip style (Q5).
AGENTS = [
    ("ARPTC/0001/2008", "Mukendi", "Kalonji", "Patrick", "M", date(1972, 4, 18), "Kananga"),
    ("ARPTC/0002/2008", "Nsimba", "Lukau", "Christine", "F", date(1975, 9, 2), "Matadi"),
    ("ARPTC/0003/2010", "Ilunga", "Kasongo", "Jean-Pierre", "M", date(1968, 1, 30), "Lubumbashi"),
    ("ARPTC/0004/2011", "Mbuyi", "", "Esther", "F", date(1984, 12, 11), "Mbuji-Mayi"),
    ("ARPTC/0005/2012", "Bahati", "Mugisha", "Josué", "M", date(1980, 6, 25), "Bukavu"),
    ("ARPTC/0006/2014", "Lokwa", "Bolamba", "Sylvie", "F", date(1987, 3, 8), "Mbandaka"),
    ("ARPTC/0007/2015", "Tshibangu", "", "Didier", "M", date(1979, 11, 19), "Kinshasa"),
    ("ARPTC/0008/2016", "Kahindo", "Masika", "Grâce", "F", date(1990, 7, 14), "Goma"),
    ("ARPTC/0009/2018", "Mavungu", "Phambu", "", "M", date(1964, 2, 5), "Boma"),
    ("ARPTC/0010/2020", "Ngalula", "Ntumba", "Rachel", "F", date(1993, 10, 27), "Kinshasa"),
    ("ARPTC/0011/2022", "Kabeya", "Mulumba", "Olivier", "M", date(1995, 5, 3), "Kinshasa"),
    ("ARPTC/0012/2024", "Uwimana", "", "Aline", "F", date(1996, 8, 21), "Kigali", "Rwandaise"),
    # The validation circuit's bureau (validation workflow): its chef and an attaché.
    ("ARPTC/0013/2019", "Kalala", "Mbombo", "Henriette", "F", date(1983, 2, 9), "Kinshasa"),
    ("ARPTC/0014/2021", "Kanku", "Tshimanga", "Benjamin", "M", date(1994, 9, 16), "Kinshasa"),
    # The chef of Service Administration du personnel, who validates its entries (wife).
    ("ARPTC/0015/2017", "Mwamba", "Ilunga", "Agnès", "F", date(1981, 6, 30), "Likasi"),
    # A recent hire on probation (career alerts): her dates follow today.
    ("ARPTC/0016/2026", "Mutombo", "Kasa", "Ruth", "F", date(1998, 4, 12), "Lubumbashi"),
    # The chef of Service Rémunération, who validates the pay closing (pay period).
    ("ARPTC/0017/2016", "Matondo", "Luzolo", "Célestin", "M", date(1982, 5, 21), "Matadi"),
]

# Fictional contact details by matricule (contact details D19): phones that
# reach nobody, emails on the reserved .example domain. Some agents have no
# second phone, no email or no emergency contact; ARPTC/0012/2024 has none.
COORDONNEES = {
    "ARPTC/0001/2008": {
        "adresse": "Avenue de la Justice 12", "commune": "Gombe", "ville": "Kinshasa",
        "telephone": "+243 81 000 0101", "telephone_secondaire": "+243 99 000 0101",
        "courriel": "p.mukendi@arptc.example",
        "urgence_nom": "Mukendi Tshiela", "urgence_lien": "Épouse",
        "urgence_telephone": "+243 81 000 0102",
    },
    "ARPTC/0002/2008": {
        "adresse": "Avenue Kasa-Vubu 40", "commune": "Kalamu", "ville": "Kinshasa",
        "telephone": "+243 82 000 0201", "courriel": "c.nsimba@arptc.example",
        "urgence_nom": "Nsimba Mbala", "urgence_lien": "Frère",
        "urgence_telephone": "+243 82 000 0202",
    },
    "ARPTC/0003/2010": {
        "adresse": "Avenue Mama Yemo 7", "commune": "Lubumbashi", "ville": "Lubumbashi",
        "telephone": "+243 97 000 0301",
        "urgence_nom": "Ilunga Mujinga", "urgence_lien": "Épouse",
        "urgence_telephone": "+243 97 000 0302",
    },
    "ARPTC/0004/2011": {
        "adresse": "Avenue Lumumba 3", "commune": "Lingwala", "ville": "Kinshasa",
        "telephone": "0810000401", "courriel": "e.mbuyi@arptc.example",
    },
    "ARPTC/0005/2012": {
        "adresse": "Avenue Patrice Lumumba 18", "commune": "Ibanda", "ville": "Bukavu",
        "telephone": "+243 99 000 0501", "telephone_secondaire": "+243 85 000 0501",
        "courriel": "j.bahati@arptc.example",
        "urgence_nom": "Bahati Neema", "urgence_lien": "Épouse",
        "urgence_telephone": "+243 99 000 0502",
    },
    "ARPTC/0006/2014": {
        "adresse": "Avenue du Fleuve 22", "commune": "Mbandaka", "ville": "Mbandaka",
        "telephone": "+243 81 000 0601", "courriel": "s.lokwa@arptc.example",
        "urgence_nom": "Lokwa Ekofo", "urgence_lien": "Père",
        "urgence_telephone": "+243 81 000 0602",
    },
    "ARPTC/0007/2015": {
        "adresse": "Avenue Bongolo 9", "commune": "Kasa-Vubu", "ville": "Kinshasa",
        "telephone": "+243 89 000 0701",
    },
    "ARPTC/0008/2016": {
        "adresse": "Avenue des Volcans 5", "commune": "Goma", "ville": "Goma",
        "telephone": "+243 97 000 0801", "courriel": "g.kahindo@arptc.example",
        "urgence_nom": "Kahindo Kavira", "urgence_lien": "Sœur",
        "urgence_telephone": "+243 97 000 0802",
    },
    "ARPTC/0009/2018": {
        "adresse": "Avenue du Port 3", "ville": "Boma",
        "telephone": "+243 85 000 0901",
        "urgence_nom": "Mavungu Nlandu", "urgence_lien": "Fils",
        "urgence_telephone": "+243 85 000 0902",
    },
    "ARPTC/0010/2020": {
        "adresse": "Avenue de la Victoire 61", "commune": "Kalamu", "ville": "Kinshasa",
        "telephone": "+243 81 000 1001", "telephone_secondaire": "+243 99 000 1001",
        "courriel": "r.ngalula@arptc.example",
        "urgence_nom": "Ngalula Kapinga", "urgence_lien": "Mère",
        "urgence_telephone": "+243 81 000 1002",
    },
    "ARPTC/0011/2022": {
        "adresse": "Boulevard du 30 Juin 150", "commune": "Gombe", "ville": "Kinshasa",
        "telephone": "+243 82 000 1101", "courriel": "o.kabeya@arptc.example",
    },
    "ARPTC/0016/2026": {
        "adresse": "Avenue Kasa-Vubu 12", "commune": "Kasa-Vubu", "ville": "Kinshasa",
        "telephone": "+243 82 000 1601", "courriel": "r.mutombo@arptc.example",
    },
    "ARPTC/0013/2019": {
        "adresse": "Avenue des Huileries 21", "commune": "Lingwala", "ville": "Kinshasa",
        "telephone": "+243 81 000 1301", "courriel": "h.kalala@arptc.example",
    },
    "ARPTC/0014/2021": {
        "adresse": "Avenue Kabinda 8", "commune": "Kinshasa", "ville": "Kinshasa",
        "telephone": "+243 82 000 1401",
    },
    "ARPTC/0015/2017": {
        "adresse": "Avenue Tombalbaye 4", "commune": "Gombe", "ville": "Kinshasa",
        "telephone": "+243 81 000 1501",
    },
    "ARPTC/0017/2016": {
        "adresse": "Avenue Kasa-Vubu 31", "commune": "Kalamu", "ville": "Kinshasa",
        "telephone": "+243 81 000 1701",
    },
}  # fmt: skip

# Contracts by matricule (contract D20): type code, first day, last day, last day of
# probation. The demo types open on 1 January 2015 (create_demo_types_contrat), so
# agents hired earlier start there, as if their older contracts were never loaded.
# ARPTC/0012/2024 has no contract yet.
CONTRATS = {
    "ARPTC/0001/2008": [("CDI", date(2015, 1, 1), None, None)],
    "ARPTC/0002/2008": [("CDI", date(2015, 1, 1), None, None)],
    "ARPTC/0003/2010": [("CDI", date(2015, 1, 1), None, None)],
    "ARPTC/0004/2011": [("CDI", date(2015, 1, 1), None, None)],
    "ARPTC/0005/2012": [("CDI", date(2015, 1, 1), None, None)],
    # A CDD renewed once, then a CDI.
    "ARPTC/0006/2014": [
        ("CDD", date(2015, 1, 1), date(2015, 12, 31), None),
        ("CDD", date(2016, 1, 1), date(2016, 12, 31), None),
        ("CDI", date(2017, 1, 1), None, None),
    ],
    "ARPTC/0007/2015": [("CDI", date(2015, 3, 1), None, date(2015, 5, 31))],
    # A CDD with probation, renewed once, then a CDI.
    "ARPTC/0008/2016": [
        ("CDD", date(2016, 2, 1), date(2017, 1, 31), date(2016, 4, 30)),
        ("CDD", date(2017, 2, 1), date(2018, 1, 31), None),
        ("CDI", date(2018, 2, 1), None, None),
    ],
    "ARPTC/0009/2018": [("CDI", date(2018, 4, 1), None, date(2018, 6, 30))],
    "ARPTC/0010/2020": [("CDI", date(2020, 9, 1), None, date(2020, 11, 30))],
    # Still on a CDD, renewed once, ending 60 days from the first run (career alerts).
    "ARPTC/0011/2022": [
        ("CDD", date(2022, 7, 1), date(2024, 6, 30), date(2022, 9, 30)),
        ("CDD", date(2024, 7, 1), 60, None),
    ],
    "ARPTC/0013/2019": [("CDI", date(2019, 3, 1), None, None)],
    "ARPTC/0014/2021": [("CDI", date(2021, 10, 1), None, date(2021, 12, 31))],
    "ARPTC/0015/2017": [("CDI", date(2017, 5, 2), None, None)],
    # Hired 60 days ago on a one-year CDD, probation ending in 20 days (career alerts).
    "ARPTC/0016/2026": [("CDD", -60, 304, 20)],
    "ARPTC/0017/2016": [("CDI", date(2016, 3, 1), None, None)],
}  # fmt: skip

# A whole number in CONTRATS, AFFECTATIONS, CLASSEMENTS or COMPTES_BANCAIRES is a day counted
# from today, so the career alerts always show (career alerts, group 5). A row whose first
# day is relative is created only with its agent's first such row: a later run, on another
# day, would otherwise add a second one.

# Assignments by matricule (position history D22): effective date, unit code,
# function code, looked up among the rows open on that date. Each agent with a
# contract is placed on their hiring date; ARPTC/0012/2024 has none.
# Assignments by matricule: effective date, unit code, function code, and the decision
# behind a transfer or a function change (transfers D1): reference and date.
AFFECTATIONS = {
    "ARPTC/0001/2008": [(date(2015, 1, 1), "DRH", "DIR")],
    "ARPTC/0002/2008": [(date(2015, 1, 1), "DRH-CAR", "CS")],
    "ARPTC/0003/2010": [(date(2015, 1, 1), "DT", "DIR")],
    # Moved to the treasury bureau as its head.
    "ARPTC/0004/2011": [
        (date(2015, 1, 1), "DAF-FIN-CPT", "CPT"),
        (date(2021, 7, 1), "DAF-FIN-TRE", "CB", "DEC/DG/2021/098", date(2021, 6, 15)),
    ],
    # Transferred to Goma as head of service.
    "ARPTC/0005/2012": [
        (date(2015, 1, 1), "DT-TEL-FRQ", "ING"),
        (date(2019, 1, 1), "RP-NK-TEC", "CS", "DEC/DG/2018/233", date(2018, 12, 10)),
    ],
    "ARPTC/0006/2014": [(date(2015, 1, 1), "DG-SEC", "SEC")],
    "ARPTC/0007/2015": [(date(2015, 3, 1), "DRH-ADM", "ASS")],
    # The Contrôle service becomes a department on 1 July 2025; she heads it.
    "ARPTC/0008/2016": [
        (date(2016, 2, 1), "DT-CTL", "ING"),
        (date(2025, 7, 1), "DT-CTL", "CDEP", "DEC/DG/2025/077", date(2025, 6, 2)),
    ],
    "ARPTC/0009/2018": [(date(2018, 4, 1), "DAF-LOG", "CHF")],
    # "Chargé d'études" renamed "Analyste régulation" on 1 January 2024.
    "ARPTC/0010/2020": [
        (date(2020, 9, 1), "DT-POS-REG", "CE"),
        (date(2024, 1, 1), "DT-POS-REG", "CE"),
    ],
    "ARPTC/0011/2022": [(date(2022, 7, 1), "DRH-REM-PAI", "CPT")],
    "ARPTC/0013/2019": [(date(2019, 3, 1), "DRH-CAR-GES", "CB")],
    "ARPTC/0014/2021": [(date(2021, 10, 1), "DRH-CAR-GES", "ATB")],
    "ARPTC/0015/2017": [(date(2017, 5, 2), "DRH-ADM", "CS")],
    "ARPTC/0016/2026": [(-60, "DRH-REM-PAI", "CPT")],
    "ARPTC/0017/2016": [(date(2016, 3, 1), "DRH-REM", "CS")],
}

# Classifications by matricule (position history D22): effective date, grade code,
# échelon number, looked up among the rows open on that date, and the decision behind a
# promotion or an advancement (promotions D1): reference and date. Entered before the
# workflow, so already in force.
CLASSEMENTS = {
    "ARPTC/0001/2008": [(date(2015, 1, 1), "DIR", 3)],
    "ARPTC/0002/2008": [(date(2015, 1, 1), "CDP", 2)],
    "ARPTC/0003/2010": [(date(2015, 1, 1), "DIR", 2)],
    # A retroactive promotion: decided in September for July (promotions D5).
    "ARPTC/0004/2011": [
        (date(2015, 1, 1), "AT1", 2),
        (date(2021, 7, 1), "ATP", 1, "DEC/DG/2021/112", date(2021, 9, 14)),
    ],
    "ARPTC/0005/2012": [
        (date(2015, 1, 1), "AT1", 3),
        (date(2019, 1, 1), "ATP", 2, "DEC/DG/2018/240", date(2018, 12, 10)),
    ],
    "ARPTC/0006/2014": [
        (date(2015, 1, 1), "AGM", 1),
        (date(2020, 1, 1), "AMP", 1, "DEC/DG/2019/301", date(2019, 11, 28)),
    ],
    "ARPTC/0007/2015": [(date(2015, 3, 1), "AEP", 2)],
    # Moved to the 2025 grid of AT2 (an advancement without decision), then promoted
    # with her new post.
    "ARPTC/0008/2016": [
        (date(2016, 2, 1), "AT2", 1),
        (date(2025, 1, 1), "AT2", 2),
        (date(2025, 7, 1), "CDP", 1, "DEC/DG/2025/077", date(2025, 6, 2)),
    ],
    "ARPTC/0009/2018": [(date(2018, 4, 1), "AGE", 3)],
    # A promotion already decided, effective in 2027: not current yet.
    "ARPTC/0010/2020": [
        (date(2020, 9, 1), "AT2", 1),
        (date(2027, 1, 1), "AT1", 1, "DEC/DG/2026/150", date(2026, 10, 15)),
    ],
    "ARPTC/0011/2022": [(date(2022, 7, 1), "AGM", 2)],
    "ARPTC/0013/2019": [(date(2019, 3, 1), "ATP", 1)],
    "ARPTC/0014/2021": [(date(2021, 10, 1), "AT2", 1)],
    "ARPTC/0015/2017": [(date(2017, 5, 2), "CDP", 1)],
    "ARPTC/0016/2026": [(-60, "AGM", 1)],
    "ARPTC/0017/2016": [(date(2016, 3, 1), "CDP", 1)],
}

# A transfer entered through the workflow (transfers, group 5): demo.carriere enters it
# with its decision and submits it; it waits for demo.chef-bureau-carriere.
MUTATION_EN_ATTENTE = {
    "matricule": "ARPTC/0006/2014",
    "date_effet": date(2026, 11, 15),
    "unite": "DRH-ADM",
    "fonction": "SEC",
    "reference_decision": "DEC/DG/2026/180",
    "date_decision": date(2026, 11, 5),
    "document": (
        "DEC",
        "Décision de mutation Lokwa.pdf",
        date(2026, 11, 5),
        (
            "pdf",
            "Décision de mutation",
            "Sylvie Lokwa Bolamba",
            "Service Administration du personnel",
        ),
    ),  # fmt: skip
    "auteur": "demo.carriere",
}

# Interims entered through the workflow (interims, group 5), dated from today so the
# first one is always in force: demo.carriere enters each with its decision and submits
# it; demo.chef-bureau-carriere validates the first. Neither post is in the Direction
# RH's circuit, so the demo validations keep their usual validators.
INTERIMS = [
    {
        "matricule": "ARPTC/0004/2011",  # Mbuyi, chef de bureau Trésorerie
        "unite": "DT",
        "fonction": "DIR",
        "debut": -10,
        "fin": 25,
        "reference_decision": "DEC/DG/2026/171",
        "decision": -15,
        "document": ("Décision d'intérim Mbuyi.pdf", "Directeur technique"),
        "valideur": "demo.chef-bureau-carriere",
    },
    {
        "matricule": "ARPTC/0005/2012",  # Bahati
        "unite": "DRH-CAR",
        "fonction": "CS",
        "debut": 30,
        "fin": 90,
        "reference_decision": "DEC/DG/2026/185",
        "decision": -2,
        "document": ("Décision d'intérim Bahati.pdf", "Chef du service Carrière"),
        "valideur": None,
    },
]

# Suspensions entered through the workflow (suspensions, group 5), dated in months from
# this month: demo.carriere enters and submits each period, demo.chef-bureau-carriere
# validates it. Ngalula is en disponibilité, renewed once (the limit) until the end of this
# month (career alerts); Kahindo is détachée, her period over without a reprise. Neither is
# in the Direction RH circuit.
SUSPENSIONS_DEMO = [
    {
        "matricule": "ARPTC/0010/2020",
        "type": "DISPO",
        "periodes": [(-26, 24, "DEC/DG/2024/141"), (None, 3, "DEC/DG/2026/150")],
        "document": "Décision de mise en disponibilité Ngalula.pdf",
    },
    {
        "matricule": "ARPTC/0008/2016",
        "type": "DETA",
        "periodes": [(-14, 13, "DEC/DG/2025/090")],
        "document": "Décision de détachement Kahindo.pdf",
    },
]

# The retirement forecast (retirement forecast, group 4): births set from today so these
# agents reach the retirement age that many months from now: Ilunga within 3 months, Lokwa
# within 12, and Uwimana a month ago, overdue without an exit. A career departure cannot be
# shown: the demo contract types open in 2015, so no demo career reaches 30 years before 2045.
RETRAITES_DEMO = {"ARPTC/0003/2010": 2, "ARPTC/0006/2014": 10, "ARPTC/0012/2024": -1}

# An exit entered through the workflow (exit, group 5): Mavungu retires on the last day of
# last month; demo.carriere enters it, demo.chef-bureau-carriere validates it and
# demo.direction approves it.
SORTIE_DEMO = {
    "matricule": "ARPTC/0009/2018",
    "motif": "RET-ANC",
    "reference_decision": "DEC/DG/2026/170",
    "document": ("DRT", "Décision de retraite Mavungu.pdf"),
}

# Sanctions and distinctions entered through the workflow (sanctions and distinctions,
# group 5) for Bahati, dated in months from this month's 10th: demo.carriere enters and
# submits each, demo.chef-bureau-carriere validates it and demo.direction approves the
# blâme; the retenue waits for that approval; the distinction needs none.
DECISIONS_DEMO = {
    "matricule": "ARPTC/0005/2012",
    "entrees": [
        # model, type code, months, reason, extra fields, reference, approved
        (
            "sanction",
            "BLA",
            -8,
            "Absences répétées sans justification",
            {},
            "DEC/DG/2026/031",
            True,
        ),
        (
            "distinction",
            "FEL",
            -4,
            "Conduite du projet de numérisation des dossiers",
            {},
            "DEC/DG/2026/097",
            True,
        ),
        (
            "sanction",
            "RET",
            -1,
            "Retards répétés après le blâme",
            {"taux_retenue": 20, "mois_retenue": 3},
            "DEC/DG/2026/178",
            False,
        ),
    ],
}

# A promotion entered through the workflow (promotions, group 5): demo.carriere enters
# it with its decision, submits it, and the chef de bureau validates it, so it waits
# for the Direction RH's approval.
PROMOTION_EN_ATTENTE = {
    "matricule": "ARPTC/0011/2022",
    "date_effet": date(2026, 10, 1),
    "grade": "AMP",
    "numero": 1,
    "reference_decision": "DEC/DG/2026/162",
    "date_decision": date(2026, 9, 20),
    "document": (
        "DEC",
        "Décision de promotion Kabeya.pdf",
        date(2026, 9, 20),
        (
            "pdf",
            "Décision de promotion",
            "Olivier Kabeya Mulumba",
            "Agent de maîtrise principal, échelon 1",
        ),
    ),  # fmt: skip
    "auteur": "demo.carriere",
    "valideur": "demo.chef-bureau-carriere",
}


# Bank accounts by matricule (bank account D19): effective date, bank code, number,
# the bank looked up among the rows open on that date. Fictional numbers in a few
# shapes (Q36). Each agent with a contract is paid from their hiring date;
# ARPTC/0012/2024 has none.
COMPTES_BANCAIRES = {
    "ARPTC/0001/2008": [(date(2015, 1, 1), "BCF", "05100 0001001")],
    "ARPTC/0013/2019": [(date(2019, 3, 1), "BCF", "05100 0001013")],
    "ARPTC/0014/2021": [(date(2021, 10, 1), "BCF", "05100 0001014")],
    "ARPTC/0015/2017": [(date(2017, 5, 2), "BCF", "05100 0001015")],
    "ARPTC/0016/2026": [(-60, "BCF", "05100 0001016")],
    "ARPTC/0017/2016": [(date(2016, 3, 1), "BCF", "05100 0001017")],
    # A change of bank already announced, effective in 2027: not current yet.
    "ARPTC/0002/2008": [
        (date(2015, 1, 1), "BCF", "05100 0001002"),
        (date(2027, 1, 1), "BIK", "BIK-2027-000102"),
    ],
    # The Kasaï bank merged on 1 January 2022: a new account at its successor.
    "ARPTC/0003/2010": [
        (date(2015, 1, 1), "UBK", "UBK 0300 1003"),
        (date(2022, 1, 1), "UBK", "CD08 0003 0001 0000 0000 1003"),
    ],
    "ARPTC/0004/2011": [(date(2015, 1, 1), "CEQ", "1004-77-201500")],
    # Paid in Goma after the transfer: a change of bank.
    "ARPTC/0005/2012": [
        (date(2015, 1, 1), "BCF", "05100 0001005"),
        (date(2019, 3, 1), "CEQ", "1005-12-201903"),
    ],
    "ARPTC/0006/2014": [(date(2015, 1, 1), "TRC", "TRC0006")],
    "ARPTC/0007/2015": [(date(2015, 3, 1), "BIK", "BIK-2015-000107")],
    "ARPTC/0008/2016": [(date(2016, 2, 1), "CEQ", "1008-34-201602")],
    "ARPTC/0009/2018": [(date(2018, 4, 1), "CPM", "CPM 09 2018")],
    "ARPTC/0010/2020": [(date(2020, 9, 1), "BCF", "05100 0001010")],
    "ARPTC/0011/2022": [(date(2022, 7, 1), "BIK", "BIK-2022-000111")],
}


# Scanned documents by matricule (document storage D23): type code, file name, date
# printed on it, how to build it, and a retirement reason for a wrong upload. Built
# in code; CNI and CMD are confidential demo types (create_demo_pieces).
DOCUMENTS = {
    "ARPTC/0001/2008": [
        ("AMA", "Acte de mariage Mukendi.pdf", date(2001, 7, 21),
         ("pdf", "Acte de mariage", "Patrick Mukendi Kalonji et Tshiela Mbuyi"), None),
        ("ANA", "Acte de naissance Daniel Mukendi.pdf", date(2003, 5, 20),
         ("pdf", "Acte de naissance", "Daniel Mukendi Kalonji, né le 10/05/2003"), None),
        ("ANA", "Acte de naissance Sarah Mukendi.pdf", date(2008, 10, 1),
         ("pdf", "Acte de naissance", "Sarah Mukendi Tshiela, née le 22/09/2008"), None),
        ("CJ", "Extrait de casier judiciaire 2014.pdf", date(2014, 11, 20),
         ("pdf", "Extrait de casier judiciaire", "Néant"), None),
        ("CTR", "Contrat Mukendi 2008.pdf", date(2008, 3, 1),
         ("pdf", "Contrat de travail", "Patrick Mukendi Kalonji", "Kinshasa, le 1er mars 2008"),
         None),
        ("CNI", "Carte d'électeur Mukendi.png", date(2017, 5, 4), ("png",), None),
        ("DIP", "Diplôme de licence en droit.pdf", date(1996, 7, 15),
         ("pdf", "Diplôme de licence", "Université de Kinshasa", "Faculté de droit"), None),
    ],
    "ARPTC/0002/2008": [
        ("CTR", "Contrat Nsimba 2008.pdf", date(2008, 6, 1),
         ("pdf", "Contrat de travail", "Christine Nsimba Lukau"), None),
        ("CMD", "Certificat médical novembre 2026.pdf", date(2026, 11, 3),
         ("pdf", "Certificat médical", "Repos de cinq jours"), None),
        ("CNI", "Carte d'électeur Nsimba.png", date(2018, 2, 10), ("png",), None),
        ("CJ", "Extrait de casier judiciaire Nsimba.pdf", date(2014, 12, 2),
         ("pdf", "Extrait de casier judiciaire", "Néant"), None),
    ],
    "ARPTC/0004/2011": [
        ("DEC", "Décision d'affectation trésorerie.pdf", date(2021, 6, 15),
         ("pdf", "Décision d'affectation", "Esther Mbuyi", "Bureau Trésorerie"), None),
    ],
    "ARPTC/0005/2012": [
        ("DEC", "Décision de mutation Goma.pdf", date(2019, 2, 15),
         ("pdf", "Décision de mutation", "Josué Bahati Mugisha", "Affecté à Goma"), None),
        ("CTR", "Contrat Tshibangu.pdf", date(2015, 3, 1),
         ("pdf", "Contrat de travail", "Didier Tshibangu"),
         "Déposée sur le mauvais agent : contrat de M. Tshibangu."),
        ("AMA", "Acte de mariage Bahati.pdf", date(2009, 5, 16),
         ("pdf", "Acte de mariage", "Josué Bahati Mugisha et Esther Kavira Muhindo"), None),
        ("JDV", "Jugement de divorce Bahati.pdf", date(2021, 3, 12),
         ("pdf", "Jugement de divorce", "Bahati Mugisha c. Kavira Muhindo"), None),
    ],
}  # fmt: skip

# Documents attached to events (documents on events D25): matricule -> file name,
# event model, event date. 0001's engagement is complete; 0002's misses the diploma;
# 0005's transfer and promotion share one decision; 0004's transfer decision is then
# retired (RETRAITS_APRES_LIENS), so the transfer is incomplete again.
LIENS = {
    "ARPTC/0001/2008": [
        ("Contrat Mukendi 2008.pdf", "contrat", date(2015, 1, 1)),
        ("Carte d'électeur Mukendi.png", "contrat", date(2015, 1, 1)),
        ("Diplôme de licence en droit.pdf", "contrat", date(2015, 1, 1)),
        ("Extrait de casier judiciaire 2014.pdf", "contrat", date(2015, 1, 1)),
        ("Acte de mariage Mukendi.pdf", "conjoint", date(2001, 7, 21)),
        ("Acte de naissance Daniel Mukendi.pdf", "enfant", date(2003, 5, 10)),
        ("Acte de naissance Sarah Mukendi.pdf", "enfant", date(2008, 9, 22)),
    ],
    "ARPTC/0002/2008": [
        ("Contrat Nsimba 2008.pdf", "contrat", date(2015, 1, 1)),
        ("Carte d'électeur Nsimba.png", "contrat", date(2015, 1, 1)),
        ("Extrait de casier judiciaire Nsimba.pdf", "contrat", date(2015, 1, 1)),
    ],
    "ARPTC/0004/2011": [
        ("Décision d'affectation trésorerie.pdf", "affectation", date(2021, 7, 1)),
    ],
    "ARPTC/0005/2012": [
        ("Décision de mutation Goma.pdf", "affectation", date(2019, 1, 1)),
        ("Décision de mutation Goma.pdf", "classement", date(2019, 1, 1)),
        ("Acte de mariage Bahati.pdf", "conjoint", date(2009, 5, 16)),
        ("Jugement de divorce Bahati.pdf", "findependance", date(2021, 3, 12)),
    ],
}
RETRAITS_APRES_LIENS = {
    "Décision d'affectation trésorerie.pdf": "Version non signée : à remplacer par l'originale.",
}
EVENEMENT_DATE = {"contrat": "date_debut", "affectation": "date_effet", "classement": "date_effet",
                  "conjoint": "date_mariage", "enfant": "date_naissance",
                  "findependance": "date_fin", "interim": "date_debut",
                  "suspension": "date_debut", "reprise": "date_reprise",
                  "sortie": "date_sortie", "sanction": "date_effet",
                  "distinction": "date_effet"}  # fmt: skip

# Wives by matricule (wife D1): entered before the workflow, so already dependants.
CONJOINTS = {
    "ARPTC/0001/2008": {"nom": "Mbuyi", "postnom": "Tshiela", "prenom": "Marie",
                        "date_naissance": date(1976, 3, 12), "lieu_naissance": "Kananga",
                        "date_mariage": date(2001, 7, 21)},
    # Divorced in 2021 (FINS): no longer a dependant; the agent may remarry.
    "ARPTC/0005/2012": {"nom": "Kavira", "postnom": "Muhindo", "prenom": "Esther",
                        "date_naissance": date(1984, 4, 10), "lieu_naissance": "Goma",
                        "date_mariage": date(2009, 5, 16)},
}  # fmt: skip

# Children by matricule (children D1): entered before the workflow, so already
# dependants. A female agent's child counts too.
ENFANTS = {
    "ARPTC/0001/2008": [
        {"nom": "Mukendi", "postnom": "Kalonji", "prenom": "Daniel", "sexe": "M",
         "date_naissance": date(2003, 5, 10), "lieu_naissance": "Kinshasa"},
        {"nom": "Mukendi", "postnom": "Tshiela", "prenom": "Sarah", "sexe": "F",
         "date_naissance": date(2008, 9, 22), "lieu_naissance": "Kinshasa"},
    ],
    "ARPTC/0002/2008": [
        {"nom": "Nsimba", "postnom": "Lukau", "prenom": "Michée", "sexe": "M",
         "date_naissance": date(2012, 4, 15), "lieu_naissance": "Matadi"},
    ],
}  # fmt: skip

# Children who reach 25 a number of days after the day the command first runs, for the
# dashboard's deadlines (end of dependant status D14) and the alerts (alert engine): David
# within 90 days, Esther within 30.
ENFANTS_PROCHES_25 = {"ARPTC/0003/2010": [
    ({"nom": "Ilunga", "postnom": "Kasongo", "prenom": "David", "sexe": "M",
      "lieu_naissance": "Lubumbashi"}, 45),
    ({"nom": "Ilunga", "postnom": "Mwamba", "prenom": "Esther", "sexe": "F",
      "lieu_naissance": "Lubumbashi"}, 20),
]}  # fmt: skip

# Ends of dependant status (end of dependant status D1), entered before the workflow:
# matricule -> the wife's marriage date, cause, end date.
FINS = {"ARPTC/0005/2012": [(date(2009, 5, 16), FinDependance.Motif.DIVORCE, date(2021, 3, 12))]}


def jour_demo(value, today: date):
    """A demo date: a date as is, a whole number as that many days from today."""
    return today + timedelta(days=value) if isinstance(value, int) else value


def deja_relatif(modele, agent, value) -> bool:
    """A relative first day: the agent's row is created once, on the first run."""
    return isinstance(value, int) and modele.objects.filter(agent=agent).exists()


def demo_file(recipe: tuple) -> bytes:
    kind, *lines = recipe
    if kind == "png":
        return png()
    return pdf(*(line.encode("latin-1", "replace").decode("latin-1") for line in lines))


class Command(BaseCommand):
    help = (
        "Charge des agents fictifs, pour la démonstration. "
        "Développement uniquement : refuse de s'exécuter quand DEBUG est désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Agents de démonstration refusés : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )

        # Contracts, positions and bank accounts need the demo reference
        # data; these commands are idempotent.
        for command in (
            "create_demo_types_contrat",
            "create_demo_organisation",
            "create_demo_fonctions",
            "create_demo_classification",
            "create_demo_banques",
            "create_demo_pieces",
            "create_demo_parametres",
            "create_demo_sanctions",
        ):
            call_command(command, stdout=self.stdout)

        created = contacts = contracts = assignments = classifications = accounts = documents = (
            links
        ) = conjoints = enfants = fins = 0
        today = timezone.localdate()
        age_retraite = Seuils.au(today).age
        with transaction.atomic():
            for matricule, nom, postnom, prenom, sexe, naissance, lieu, *nationalite in AGENTS:
                if matricule in RETRAITES_DEMO:
                    naissance = ajoute_mois(today, RETRAITES_DEMO[matricule] - 12 * age_retraite)
                agent, new = Agent.objects.get_or_create(
                    matricule=matricule,
                    defaults={
                        "nom": nom,
                        "postnom": postnom,
                        "prenom": prenom,
                        "sexe": sexe,
                        "date_naissance": naissance,
                        "lieu_naissance": lieu,
                        "nationalite": nationalite[0] if nationalite else "Congolaise",
                    },
                )
                if new:
                    self.stdout.write(f"créé  {agent}")
                created += int(new)

                if matricule in COORDONNEES:
                    row, new = Coordonnees.objects.get_or_create(
                        agent=agent, defaults=COORDONNEES[matricule]
                    )
                    if new:
                        self.stdout.write(f"créé  {row}")
                    contacts += int(new)

                for code, debut, fin, essai in CONTRATS.get(matricule, []):
                    if deja_relatif(Contrat, agent, debut):
                        continue
                    debut, fin, essai = (jour_demo(v, today) for v in (debut, fin, essai))
                    # create_demo_periodes corrects the start of one of them.
                    corrige = agent.contrats.filter(date_debut__lt=debut)
                    if corrige.filter(Q(date_fin=None) | Q(date_fin__gte=debut)).exists():
                        continue
                    type_contrat = TypeContrat.objects.ouvertes(debut).get(code=code)
                    row, new = Contrat.objects.get_or_create(
                        agent=agent,
                        date_debut=debut,
                        defaults={
                            "type_contrat": type_contrat,
                            "date_fin": fin,
                            "fin_periode_essai": essai,
                        },
                    )
                    if new:
                        self.stdout.write(f"créé  {row}")
                    contracts += int(new)

                for jour, unite, fonction, *decision in AFFECTATIONS.get(matricule, []):
                    if deja_relatif(Affectation, agent, jour):
                        continue
                    jour = jour_demo(jour, today)
                    reference, decide = decision or ("", None)
                    row, new = Affectation.objects.get_or_create(
                        agent=agent,
                        date_effet=jour,
                        defaults={
                            "unite": UniteOrganisationnelle.objects.ouvertes(jour).get(code=unite),
                            "fonction": Fonction.objects.ouvertes(jour).get(code=fonction),
                            "reference_decision": reference,
                            "date_decision": decide,
                        },
                    )
                    if new:
                        self.stdout.write(f"créé  {row}")
                    elif reference and not row.reference_decision:
                        # Rows loaded before transfers D1 get their decision.
                        row.reference_decision, row.date_decision = reference, decide
                        row.save()
                    assignments += int(new)

                for jour, grade, numero, *decision in CLASSEMENTS.get(matricule, []):
                    if deja_relatif(Classement, agent, jour):
                        continue
                    jour = jour_demo(jour, today)
                    echelon = Echelon.objects.ouvertes(jour).get(
                        grade__code=grade, grade__in=Grade.objects.ouvertes(jour), numero=numero
                    )
                    reference, decide = decision or ("", None)
                    row, new = Classement.objects.get_or_create(
                        agent=agent,
                        date_effet=jour,
                        defaults={
                            "echelon": echelon,
                            "reference_decision": reference,
                            "date_decision": decide,
                        },
                    )
                    if new:
                        self.stdout.write(f"créé  {row}")
                    elif reference and not row.reference_decision:
                        # Rows loaded before promotions D1 get their decision.
                        row.reference_decision, row.date_decision = reference, decide
                        row.save()
                    classifications += int(new)
                for jour, banque, numero in COMPTES_BANCAIRES.get(matricule, []):
                    if deja_relatif(CompteBancaire, agent, jour):
                        continue
                    jour = jour_demo(jour, today)
                    row, new = CompteBancaire.objects.get_or_create(
                        agent=agent,
                        date_effet=jour,
                        defaults={
                            "banque": Banque.objects.ouvertes(jour).get(code=banque),
                            "numero": numero,
                        },
                    )
                    if new:
                        self.stdout.write(f"créé  {row}")
                    accounts += int(new)
                if matricule in CONJOINTS:
                    row, new = Conjoint.objects.get_or_create(
                        agent=agent, defaults=CONJOINTS[matricule]
                    )
                    if new:
                        self.stdout.write(f"créé  {row}")
                    conjoints += int(new)
                enfants_demo = list(ENFANTS.get(matricule, []))
                for values, jours in ENFANTS_PROCHES_25.get(matricule, []):
                    naissance = ajoute_mois(timezone.localdate() + timedelta(days=jours), -12 * 25)
                    enfants_demo.append({**values, "date_naissance": naissance})
                for values in enfants_demo:
                    row, new = Enfant.objects.get_or_create(
                        agent=agent, nom=values["nom"], prenom=values["prenom"], defaults=values
                    )
                    if new:
                        self.stdout.write(f"créé  {row}")
                    enfants += int(new)
                for mariage, motif, jour in FINS.get(matricule, []):
                    epouse = Conjoint.objects.get(agent=agent, date_mariage=mariage)
                    row, new = FinDependance.objects.get_or_create(
                        conjoint=epouse, defaults={"agent": agent, "motif": motif, "date_fin": jour}
                    )
                    if new:
                        self.stdout.write(f"créé  {row}")
                    fins += int(new)
                for code, nom, jour, recipe, motif in DOCUMENTS.get(matricule, []):
                    documents += self.document(agent, code, nom, jour, recipe, motif)
                for nom, modele, jour in LIENS.get(matricule, []):
                    links += self.lien(agent, nom, modele, jour)
                for nom, motif in RETRAITS_APRES_LIENS.items():
                    row = Document.objects.filter(agent=agent, nom_original=nom).first()
                    if row is not None and not row.retire:
                        row.retirer(motif)

            liens_comptes = lier_comptes_demo()
            en_attente = self.promotion_en_attente()
            mutation = self.mutation_en_attente()
            interims = sum(self.interim(demo) for demo in INTERIMS)
            suspensions = sum(self.suspension(demo) for demo in SUSPENSIONS_DEMO)
            sorties = self.sortie(SORTIE_DEMO)
            decisions = self.decisions(DECISIONS_DEMO)

        done = (
            f"Agents de démonstration prêts : {created} créés, "
            f"{contacts} fiches de coordonnées créées, {contracts} contrats créés, "
            f"{assignments} affectations créées, {classifications} classements créés, "
            f"{accounts} comptes bancaires créés, {conjoints} épouses créées, "
            f"{enfants} enfants créés, {fins} fins de qualité de dépendant créées, "
            f"{documents} pièces déposées, "
            f"{links} pièces jointes à des événements, {liens_comptes} comptes liés à leur agent, "
            f"{en_attente} promotion en attente d'approbation créée, "
            f"{mutation} mutation en attente de validation créée, {interims} intérims créés, "
            f"{suspensions} périodes de suspension créées, {sorties} sortie créée, "
            f"{decisions} sanctions et distinctions créées."
        )
        self.stdout.write(self.style.SUCCESS(done))
        # The alerts of the demo data, as the daily run would find them (alert engine).
        call_command("calculer_alertes", stdout=self.stdout)

    def promotion_en_attente(self) -> int:
        """Enter, submit and validate PROMOTION_EN_ATTENTE once, when the demo accounts
        exist and are linked to their agents; it then waits for approval."""
        demo = PROMOTION_EN_ATTENTE
        User = get_user_model()
        auteur = User.objects.filter(username=demo["auteur"], agent__isnull=False).first()
        valideur = User.objects.filter(username=demo["valideur"], agent__isnull=False).first()
        agent = Agent.objects.filter(matricule=demo["matricule"]).first()
        jour = demo["date_effet"]
        if None in (auteur, valideur, agent) or agent.classements.filter(date_effet=jour).exists():
            return 0
        echelon = Echelon.objects.ouvertes(jour).get(
            grade__code=demo["grade"], grade__in=Grade.objects.ouvertes(jour),
            numero=demo["numero"],
        )  # fmt: skip
        row = Classement(agent=agent, echelon=echelon, date_effet=jour,
                         reference_decision=demo["reference_decision"],
                         date_decision=demo["date_decision"], cree_par=auteur,
                         modifie_par=auteur)  # fmt: skip
        row.circuit = True
        row.full_clean()
        row.save()
        operation = ouvrir_operation(row, auteur)
        code, nom, date_document, recipe = demo["document"]
        self.document(agent, code, nom, date_document, recipe, None)
        self.lien(agent, nom, "classement", jour)
        operation = services.valider(services.soumettre(operation, auteur), valideur)
        self.stdout.write(f"créé  {row} ({operation.get_statut_display()})")
        return 1

    def mutation_en_attente(self) -> int:
        """Enter and submit MUTATION_EN_ATTENTE once, when demo.carriere exists and is
        linked to its agent; it then waits for its chef de bureau."""
        demo = MUTATION_EN_ATTENTE
        auteur = (
            get_user_model().objects.filter(username=demo["auteur"], agent__isnull=False).first()
        )
        agent = Agent.objects.filter(matricule=demo["matricule"]).first()
        jour = demo["date_effet"]
        if None in (auteur, agent) or agent.affectations.filter(date_effet=jour).exists():
            return 0
        row = Affectation(
            agent=agent, date_effet=jour,
            unite=UniteOrganisationnelle.objects.ouvertes(jour).get(code=demo["unite"]),
            fonction=Fonction.objects.ouvertes(jour).get(code=demo["fonction"]),
            reference_decision=demo["reference_decision"], date_decision=demo["date_decision"],
            cree_par=auteur, modifie_par=auteur,
        )  # fmt: skip
        row.circuit = True
        row.full_clean()
        row.save()
        operation = ouvrir_operation(row, auteur)
        code, nom, date_document, recipe = demo["document"]
        self.document(agent, code, nom, date_document, recipe, None)
        self.lien(agent, nom, "affectation", jour)
        operation = services.soumettre(operation, auteur)
        self.stdout.write(f"créé  {row} ({operation.get_statut_display()})")
        return 1

    def interim(self, demo: dict) -> int:
        """Enter and submit one demo interim once, validated when it names a validator,
        when demo.carriere exists and is linked to its agent (interims, group 5)."""
        User = get_user_model()
        auteur = User.objects.filter(username="demo.carriere", agent__isnull=False).first()
        valideur = demo["valideur"] and (
            User.objects.filter(username=demo["valideur"], agent__isnull=False).first()
        )
        agent = Agent.objects.filter(matricule=demo["matricule"]).first()
        if auteur is None or agent is None or (demo["valideur"] and valideur is None):
            return 0
        today = timezone.localdate()
        debut = today + timedelta(days=demo["debut"])
        unite = UniteOrganisationnelle.objects.ouvertes(debut).get(code=demo["unite"])
        fonction = Fonction.objects.ouvertes(debut).get(code=demo["fonction"])
        if Interim.objects.filter(agent=agent, unite=unite, fonction=fonction).exists():
            return 0
        decide = today + timedelta(days=demo["decision"])
        row = Interim(agent=agent, unite=unite, fonction=fonction, date_debut=debut,
                      date_fin=today + timedelta(days=demo["fin"]),
                      reference_decision=demo["reference_decision"], date_decision=decide,
                      cree_par=auteur, modifie_par=auteur)  # fmt: skip
        row.circuit = True
        row.full_clean()
        row.save()
        operation = ouvrir_operation(row, auteur)
        nom, poste = demo["document"]
        nom_agent = " ".join(p for p in (agent.prenom, agent.nom, agent.postnom) if p)
        recipe = ("pdf", "Décision d'intérim", nom_agent, poste)
        self.document(agent, "DEC", nom, decide, recipe, None)
        self.lien(agent, nom, "interim", debut)
        operation = services.soumettre(operation, auteur)
        if valideur is not None:
            operation = services.valider(operation, valideur)
        self.stdout.write(f"créé  {row} ({operation.get_statut_display()})")
        return 1

    def suspension(self, demo: dict) -> int:
        """Enter, submit and validate one demo suspension once, period by period, when the
        demo accounts exist and are linked (suspensions, group 5). Each period starts the
        given number of months from this month's first day (or the day after the previous
        one) and lasts the given number of months."""
        User = get_user_model()
        auteur = User.objects.filter(username="demo.carriere", agent__isnull=False).first()
        valideur = User.objects.filter(
            username="demo.chef-bureau-carriere", agent__isnull=False
        ).first()
        agent = Agent.objects.filter(matricule=demo["matricule"]).first()
        if None in (auteur, valideur, agent) or agent.suspensions.exists():
            return 0
        if not TypeSuspension.objects.filter(code=demo["type"]).exists():
            return 0  # create_demo_sorties loads the types
        today = timezone.localdate()
        precedent, created = None, 0
        for depart, mois, reference in demo["periodes"]:
            if precedent is None:
                debut = ajoute_mois(today.replace(day=1), depart)
            else:
                debut = precedent.date_fin + timedelta(days=1)
            type_suspension = TypeSuspension.objects.ouvertes(debut).get(code=demo["type"])
            row = Suspension(agent=agent, type_suspension=type_suspension, date_debut=debut,
                             date_fin=ajoute_mois(debut, mois) - timedelta(days=1),
                             renouvelle=precedent, reference_decision=reference,
                             date_decision=debut - timedelta(days=10), cree_par=auteur,
                             modifie_par=auteur)  # fmt: skip
            row.circuit = True
            row.full_clean()
            row.save()
            operation = ouvrir_operation(row, auteur)
            nom = (
                demo["document"]
                if precedent is None
                else demo["document"].replace(".pdf", " (renouvellement).pdf")
            )
            recipe = ("pdf", type_suspension.nom, f"{agent.prenom} {agent.nom}", reference)
            self.document(agent, "DEC", nom, row.date_decision, recipe, None)
            self.lien(agent, nom, "suspension", debut)
            services.valider(services.soumettre(operation, auteur), valideur)
            self.stdout.write(f"créé  {row} (Validée)")
            precedent, created = row, created + 1
        return created

    def sortie(self, demo: dict, jour: date | None = None) -> int:
        """Enter, submit, validate and approve the demo exit once, when the demo accounts
        exist and the exit reasons are loaded (exit, group 5): at the end of last month, or on
        `jour`."""
        User = get_user_model()
        noms = ("demo.carriere", "demo.chef-bureau-carriere", "demo.direction")
        comptes = {
            name: User.objects.filter(username=name, agent__isnull=False).first() for name in noms
        }
        agent = Agent.objects.filter(matricule=demo["matricule"]).first()
        if None in (agent, *comptes.values()) or Sortie.objects.filter(agent=agent).exists():
            return 0
        jour = jour or timezone.localdate().replace(day=1) - timedelta(days=1)
        motif = MotifSortie.objects.ouvertes(jour).filter(code=demo["motif"]).first()
        if motif is None:
            return 0  # create_demo_sorties loads the reasons
        auteur = comptes["demo.carriere"]
        row = Sortie(agent=agent, motif=motif, date_sortie=jour,
                     reference_decision=demo["reference_decision"],
                     date_decision=jour - timedelta(days=30), cree_par=auteur,
                     modifie_par=auteur)  # fmt: skip
        row.circuit = True
        row.full_clean()
        row.save()
        operation = ouvrir_operation(row, auteur)
        code, nom = demo["document"]
        recipe = (
            "pdf",
            motif.nom,
            f"{agent.prenom} {agent.nom}".strip(),
            demo["reference_decision"],
        )
        self.document(agent, code, nom, row.date_decision, recipe, None)
        self.lien(agent, nom, "sortie", jour)
        operation = services.soumettre(operation, auteur)
        operation = services.valider(operation, comptes["demo.chef-bureau-carriere"])
        services.valider(operation, comptes["demo.direction"])
        self.stdout.write(f"créé  {row} (Validée)")
        return 1

    def decisions(self, demo: dict) -> int:
        """Enter and submit the demo sanctions and distinctions once, validated by the chef
        de bureau and approved by the Direction RH when asked, when the demo accounts exist
        and the types are loaded (sanctions and distinctions, group 5)."""
        User = get_user_model()
        noms = ("demo.carriere", "demo.chef-bureau-carriere", "demo.direction")
        comptes = {
            name: User.objects.filter(username=name, agent__isnull=False).first() for name in noms
        }
        agent = Agent.objects.filter(matricule=demo["matricule"]).first()
        if None in (agent, *comptes.values()) or agent.sanctions.exists():
            return 0
        auteur = comptes["demo.carriere"]
        base = timezone.localdate().replace(day=10)
        created = 0
        for modele, code, mois, motif, extra, reference, approuvee in demo["entrees"]:
            jour = ajoute_mois(base, mois)
            model, types = {"sanction": (Sanction, TypeSanction),
                            "distinction": (Distinction, TypeDistinction)}[modele]  # fmt: skip
            type_ = types.objects.ouvertes(jour).get(code=code)
            row = model(agent=agent, type=type_, date_effet=jour, motif=motif,
                        reference_decision=reference, date_decision=jour - timedelta(days=7),
                        cree_par=auteur, modifie_par=auteur, **extra)  # fmt: skip
            row.circuit = True
            row.full_clean()
            row.save()
            operation = ouvrir_operation(row, auteur)
            nom = f"{type_.nom} {agent.nom}.pdf"
            recipe = ("pdf", type_.nom, f"{agent.prenom} {agent.nom}".strip(), reference)
            self.document(agent, type_.type_document.code, nom, row.date_decision, recipe, None)
            self.lien(agent, nom, modele, jour)
            operation = services.soumettre(operation, auteur)
            operation = services.valider(operation, comptes["demo.chef-bureau-carriere"])
            if approuvee and operation.approbation_requise:
                operation = services.valider(operation, comptes["demo.direction"])
            self.stdout.write(f"créé  {row} ({operation.get_statut_display()})")
            created += 1
        return created

    def lien(self, agent, nom, modele, jour) -> int:
        """Attach a demo document to an event once (documents on events D25)."""
        document = Document.objects.get(agent=agent, nom_original=nom)
        model = {"contrat": Contrat, "affectation": Affectation, "classement": Classement,
                 "conjoint": Conjoint, "enfant": Enfant,
                 "findependance": FinDependance, "interim": Interim,
                 "suspension": Suspension, "reprise": Reprise,
                 "sortie": Sortie, "sanction": Sanction,
                 "distinction": Distinction}[modele]  # fmt: skip
        evenement = model.objects.get(agent=agent, **{EVENEMENT_DATE[modele]: jour})
        content_type = ContentType.objects.get_for_model(model)
        if PieceJointe.objects.filter(
            document=document, content_type=content_type, objet_id=evenement.pk
        ).exists():
            return 0
        row = PieceJointe(document=document, content_type=content_type, objet_id=evenement.pk)
        row.save()
        self.stdout.write(f"créé  {row}")
        return 1

    def document(self, agent, code, nom, jour, recipe, motif) -> int:
        """Upload one demo document through the real checks, once; retire it if asked."""
        type_document = TypeDocument.objects.ouvertes(timezone.localdate()).get(code=code)
        row = Document.objects.filter(
            agent=agent, type_document=type_document, nom_original=nom
        ).first()
        new = row is None
        if new:
            upload = ContentFile(demo_file(recipe), name=nom)
            row = create_document(agent, type_document, upload, date_document=jour)
            self.stdout.write(f"créé  {row}")
        if motif and not row.retire:
            row.retirer(motif)
        return int(new)
