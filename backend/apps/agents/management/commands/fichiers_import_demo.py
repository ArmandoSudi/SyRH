"""Write demo import files from the template (data import, plan group 6).

    uv run python manage.py fichiers_import_demo --sortie ../docs/demo
    uv run python manage.py fichiers_import_demo --sortie /tmp --agents 500

Without --agents: import-dossiers.xlsx (a few agents with history and dependants,
on the demo reference codes) and import-dossiers-erreurs.xlsx (the same with
errors). With --agents N: import-<N>-agents.xlsx, N agents with a contract, two
assignments and two classifications each, for the volume check. Writes files only.
"""

import random
from datetime import date
from io import BytesIO
from pathlib import Path

from django.core.management.base import BaseCommand
from openpyxl import load_workbook

from apps.agents.importation.colonnes import FEUILLES
from apps.agents.importation.modele import modele

D = "%d/%m/%Y"

AGENTS = [
    ["AR/0101/16", "Kasongo", "Mwila", "Patience", "F", "04/02/1988", "Lubumbashi", "Congolaise",
     "Avenue Kasa-Vubu 40", "Kalamu", "Kinshasa", "+243 81 000 2101", "", "", "", "", ""],
    ["AR/0102/17", "Mutombo", "Ilunga", "Gédéon", "M", "19/08/1982", "Kolwezi", "", "", "", "", "",
     "", "", "", "", ""],
    ["AR/0103/18", "Lukusa", "", "Rebecca", "F", "30/11/1991", "Kananga", "", "", "", "", "", "",
     "", "", "", ""],
    ["AR/0104/19", "Ngoy", "Kabange", "Samuel", "M", "07/05/1979", "Likasi", "", "", "", "", "",
     "", "", "", "", ""],
    ["AR/0105/21", "Mavinga", "Nzuzi", "Ruth", "F", "12/12/1995", "Matadi", "", "", "", "", "", "",
     "", "", "", ""],
]  # fmt: skip
CONTRATS = [
    ["AR/0101/16", "CDI", "01/02/2016", None, "31/07/2016"],
    ["AR/0102/17", "CDD", "01/03/2017", "28/02/2019", None],
    ["AR/0102/17", "CDI", "01/03/2019", None, None],
    ["AR/0103/18", "CDI", "02/05/2018", None, None],
    ["AR/0104/19", "CDI", "01/09/2019", None, None],
    ["AR/0105/21", "CDI", "01/10/2021", None, "31/03/2022"],
]
AFFECTATIONS = [
    ["AR/0101/16", "01/02/2016", "DRH-ADM", "ASS"],
    ["AR/0102/17", "01/03/2017", "DAF-FIN-CPT", "CPT"],
    ["AR/0102/17", "01/07/2022", "DAF-FIN-TRE", "CB"],
    ["AR/0103/18", "02/05/2018", "DRH-CAR", "ATB"],
    ["AR/0104/19", "01/09/2019", "DT-CTL", "ING"],
    ["AR/0105/21", "01/10/2021", "DRH-ADM", "SEC"],
]
CLASSEMENTS = [
    ["AR/0101/16", "01/02/2016", "AT2", 1],
    ["AR/0101/16", "01/02/2020", "AT2", 2],
    ["AR/0102/17", "01/03/2017", "AT1", 1],
    ["AR/0102/17", "01/07/2022", "ATP", 1],
    ["AR/0103/18", "02/05/2018", "AT2", 1],
    ["AR/0104/19", "01/09/2019", "ATP", 2],
    ["AR/0105/21", "01/10/2021", "AT2", 1],
]
EPOUSES = [
    ["AR/0102/17", "Kabedi", "Tshibola", "Esther", "03/03/1986", "Mbuji-Mayi", "15/06/2010"],
    ["AR/0104/19", "Mujinga", "", "Clarisse", "22/01/1983", "Lubumbashi", "09/09/2006"],
]
ENFANTS = [
    ["AR/0101/16", "Kasongo", "", "Daniel", "M", "11/04/2015", "Kinshasa"],
    ["AR/0102/17", "Mutombo", "Kabedi", "Grâce", "F", "20/10/2012", "Kinshasa"],
    ["AR/0102/17", "Mutombo", "Kabedi", "Elie", "M", "05/03/2016", "Kinshasa"],
    ["AR/0104/19", "Ngoy", "", "Miriam", "F", "14/02/2009", "Lubumbashi"],
]
LIGNES = {"Agents": AGENTS, "Contrats": CONTRATS, "Affectations": AFFECTATIONS,
          "Classements": CLASSEMENTS, "Épouses": EPOUSES, "Enfants": ENFANTS}  # fmt: skip


def _erreurs() -> dict[str, list[list]]:
    """The clean rows with one mistake of each kind."""
    lignes = {nom: [list(row) for row in rows] for nom, rows in LIGNES.items()}
    lignes["Agents"][2][4] = "X"  # unknown sex
    lignes["Agents"].append(["AR/0101/16", "Doublon", "", "", "M", "01/01/1990", "Kinshasa"])
    lignes["Agents"].append(["ARPTC/0001/2008", "Mukendi", "", "", "M", "18/04/1972", "Kananga"])
    lignes["Contrats"][4][1] = "CDX"  # unknown contract type
    lignes["Affectations"][4][2] = "DT-XYZ"  # unknown unit
    lignes["Épouses"].append(["AR/0105/21", "Époux", "", "", "01/01/1990", "Matadi", "01/01/2020"])
    lignes["Enfants"].append(["AR/0999/20", "Inconnu", "", "", "M", "01/01/2018", "Kinshasa"])
    return lignes


def _volume(n: int) -> dict[str, list[list]]:
    rng = random.Random(2015)
    noms = ["Kabila", "Mukendi", "Nsimba", "Ilunga", "Mbuyi", "Bahati", "Lokwa", "Kahindo"]
    unites = [("DRH-ADM", "ASS"), ("DRH-CAR", "ATB"), ("DAF-FIN-CPT", "CPT"), ("DT-CTL", "ING")]
    lignes: dict[str, list[list]] = {nom: [] for nom in LIGNES}
    for i in range(n):
        matricule = f"AR/{1000 + i:04d}/15"
        naissance = date(1965 + rng.randrange(30), rng.randrange(1, 13), rng.randrange(1, 29))
        lignes["Agents"].append([matricule, rng.choice(noms), "", f"Agent {i}", rng.choice("MF"),
                                 naissance.strftime(D), "Kinshasa"])  # fmt: skip
        lignes["Contrats"].append([matricule, "CDI", "01/03/2015", None, None])
        premiere, seconde = rng.sample(unites, 2)
        lignes["Affectations"].append([matricule, "01/03/2015", *premiere])
        lignes["Affectations"].append([matricule, "01/03/2020", *seconde])
        lignes["Classements"].append([matricule, "01/03/2015", "AT2", 1])
        lignes["Classements"].append([matricule, "01/03/2020", "AT2", 2])
    return lignes


def ecrire(lignes: dict[str, list[list]], chemin: Path) -> None:
    """The template of today with these rows under the example row."""
    wb = load_workbook(BytesIO(modele(date.today())))
    for feuille in FEUILLES:
        ws = wb[feuille.nom]
        for row in lignes.get(feuille.nom, []):
            ws.append(row)
    wb.save(chemin)


class Command(BaseCommand):
    help = "Écrit des fichiers d'import de démonstration à partir du modèle."

    def add_arguments(self, parser):
        parser.add_argument("--sortie", required=True, help="Dossier où écrire les fichiers.")
        parser.add_argument("--agents", type=int, help="Écrit un fichier de N agents.")

    def handle(self, *args, sortie, agents=None, **options):
        dossier = Path(sortie)
        dossier.mkdir(parents=True, exist_ok=True)
        if agents:
            fichiers = {f"import-{agents}-agents.xlsx": _volume(agents)}
        else:
            fichiers = {"import-dossiers.xlsx": LIGNES, "import-dossiers-erreurs.xlsx": _erreurs()}
        for nom, lignes in fichiers.items():
            ecrire(lignes, dossier / nom)
            self.stdout.write(f"écrit {dossier / nom}")
