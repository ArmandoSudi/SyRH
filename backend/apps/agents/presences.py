"""The monthly attendance report (attendance report D1 to D11, ADM-08), computed at each call from
the validated files; nothing is stored.

- An expected day is a day from Monday to Friday, not a public holiday, on which the agent is under
  contract, not gone and not suspended (D1, D2). The current month stops today (D5).
- An expected day covered by a validated absence is absent, any other present (D3, D4). A day of
  training is neither, unless another absence than an unpaid one covers it (training and absences).
- Each day goes to the unit the agent is assigned to that day (D9).
"""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from io import BytesIO

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from apps.referentiels.models import JourFerie, TypeAbsence, UniteOrganisationnelle
from apps.validations.models import StatutOperation as S
from apps.validations.serializers import nom_agent

from .formations import periodes, sans_solde
from .jours_paie import fin_du_mois, unites_au
from .models import VALIDEE, Absence, Affectation, Agent, fr
from .recherche import sous_unites
from .service import JoursDeService, dernier, par_agent

SANS_SERVICE = "Sans service"


@dataclass
class Jours:
    """Expected days, and absent ones by type."""

    attendus: int = 0
    absents: Counter = field(default_factory=Counter)
    formation: int = 0  # training and absences D5

    def ajouter(self, autre: "Jours") -> None:
        self.attendus += autre.attendus
        self.absents.update(autre.absents)
        self.formation += autre.formation

    def as_dict(self, comptes: set[int]) -> dict:
        """With the rate (D6): the absent days of the types that count, over the expected
        days, in percent, rounded half up to one decimal."""
        absents = sum(n for type_id, n in self.absents.items() if type_id in comptes)
        taux = None
        if self.attendus:
            taux = (2000 * absents + self.attendus) // (2 * self.attendus) / 10
        return {
            "attendus": self.attendus,
            "presents": self.attendus - self.absents.total() - self.formation,
            "formation": self.formation,
            "absents": dict(self.absents),
            "taux": taux,
        }


# Agent id -> unit id, None without an assignment -> days, the last unit of the month last.
Decompte = dict[int, dict[int | None, Jours]]


def decompte(debut: date, fin: date) -> Decompte:
    """The days from `debut` to `fin`, in one query per table whatever the number of agents."""
    feries = JourFerie.objects.dates(debut, fin)
    jours = [debut + timedelta(days=n) for n in range((fin - debut).days + 1)]
    ouvrables = [j for j in jours if j.weekday() < 5 and j not in feries]
    service = JoursDeService(debut, fin)
    affectations = par_agent(
        Affectation.objects.filter(VALIDEE, date_effet__lte=fin).order_by("date_effet", "pk")
    )
    absences = par_agent(
        Absence.objects.filter(VALIDEE, date_debut__lte=fin, date_annulation__isnull=True)
        .with_fin_effective()
        .filter(fin_absence__gte=debut)
        .select_related("type")
    )
    formations = periodes(debut, fin)
    resultat: Decompte = {}
    for agent_id in service.agents:
        unites: dict[int | None, Jours] = {}
        for jour in ouvrables:
            if not service.en_service(agent_id, jour):
                continue
            poste = dernier(affectations.get(agent_id, []), jour)
            unite_id = poste.unite_id if poste else None
            # Moved to the end: the last key is the last unit, even after a return to it.
            compte = unites[unite_id] = unites.pop(unite_id, None) or Jours()
            compte.attendus += 1
            absence = next(
                (a for a in absences.get(agent_id, []) if a.date_debut <= jour <= a.fin_absence),
                None,
            )
            en_formation = any(f.debut <= jour <= f.fin for f in formations.get(agent_id, []))
            if en_formation and (absence is None or sans_solde(absence.type)):
                compte.formation += 1
            elif absence is not None:
                compte.absents[absence.type_id] += 1
        if unites:
            resultat[agent_id] = unites
    return resultat


def _services(compte: Decompte, choix: set[int] | None, racine: int | None, comptes: set[int]):
    """D10: one row per unit, each with the units below it, in the order of the tree; then
    « Sans service », when every service is shown."""
    tous = {u.pk: u for u in UniteOrganisationnelle.objects.all()}
    jours: dict[int | None, Jours] = defaultdict(Jours)
    agents: dict[int | None, set[int]] = defaultdict(set)
    for agent_id, unites in compte.items():
        for unite_id, valeur in unites.items():
            cible = unite_id
            while True:
                jours[cible].ajouter(valeur)
                agents[cible].add(agent_id)
                if cible is None or cible == racine or tous[cible].parent_id is None:
                    break
                cible = tous[cible].parent_id
    enfants = defaultdict(list)
    for pk in jours:
        if pk is not None:
            enfants[None if pk == racine else tous[pk].parent_id].append(tous[pk])
    lignes = []

    def visiter(parent: int | None, niveau: int) -> None:
        for unite in sorted(enfants[parent], key=lambda u: (u.nom, u.pk)):
            lignes.append({"unite": unite.pk, "code": unite.code, "nom": unite.nom,
                           "niveau": niveau, "agents": len(agents[unite.pk]),
                           **jours[unite.pk].as_dict(comptes)})  # fmt: skip
            visiter(unite.pk, niveau + 1)

    visiter(None, 0)
    if choix is None and None in jours:
        lignes.append({"unite": None, "code": "", "nom": SANS_SERVICE, "niveau": 0,
                       "agents": len(agents[None]), **jours[None].as_dict(comptes)})  # fmt: skip
    return lignes


def _en_attente(debut: date, fin: date, choix: set[int] | None) -> int:
    """D8: the absences of the period that are not validated yet, so not counted."""
    agents = list(
        Absence.objects.filter(date_debut__lte=fin)
        .with_statut()
        .filter(statut__in=(S.BROUILLON, S.SOUMISE, S.A_APPROUVER))
        .with_fin_effective()
        .filter(fin_absence__gte=debut)
        .values_list("agent_id", flat=True)
    )
    if choix is None:
        return len(agents)
    postes = unites_au(agents, fin)
    return sum(1 for agent_id in agents if postes.get(agent_id) in choix)


def presences(debut: date, unite: UniteOrganisationnelle | None = None) -> dict:
    """The report of the month starting on `debut`, for a service and those below it or for
    the whole ARPTC."""
    fin = min(fin_du_mois(debut), timezone.localdate())
    choix = sous_unites(unite.pk) if unite else None
    compte = decompte(debut, fin)
    if choix is not None:
        compte = {
            agent_id: retenues
            for agent_id, unites in compte.items()
            if (retenues := {pk: jours for pk, jours in unites.items() if pk in choix})
        }
    types = {t.pk: t for t in TypeAbsence.objects.all()}
    comptes = {pk for pk, t in types.items() if t.compte_absenteisme}
    agents = Agent.objects.in_bulk(compte)
    noms = dict(UniteOrganisationnelle.objects.values_list("pk", "nom"))
    total, lignes = Jours(), []
    for agent_id, unites in compte.items():
        jours = Jours()
        for valeur in unites.values():
            jours.ajouter(valeur)
        total.ajouter(jours)
        agent = agents[agent_id]
        lignes.append({
            "agent": agent_id,
            "matricule": agent.matricule,
            "agent_nom": nom_agent(agent),
            "unite_nom": noms.get(list(unites)[-1]),  # D11
            **jours.as_dict(comptes),
        })  # fmt: skip
    lignes.sort(key=lambda li: (li["agent_nom"], li["agent"]))
    colonnes = sorted((types[pk] for pk in total.absents), key=lambda t: (t.nom, t.pk))
    return {
        "mois": debut.strftime("%Y-%m"),
        "debut": debut,
        "fin": fin,
        "complet": fin == fin_du_mois(debut),
        "unite_nom": unite.nom if unite else None,
        "types": [{"id": t.pk, "nom": t.nom, "compte": t.compte_absenteisme} for t in colonnes],
        "total": total.as_dict(comptes),
        "agents": lignes,
        "services": _services(compte, choix, unite.pk if unite else None, comptes),
        "en_attente": _en_attente(debut, fin, choix),
    }


def _feuille(ws, data: dict, entetes: list[str], largeurs: list[int], lignes: list[tuple]):
    service = data["unite_nom"] or "toute l'ARPTC"
    ws.append([f"État de présence du {fr(data['debut'])} au {fr(data['fin'])} — {service}"])
    ws["A1"].font = Font(bold=True, size=13)
    ws.append(["Jours du lundi au vendredi, sans les jours fériés. * compte dans l'absentéisme."])
    types = data["types"]
    ws.append([*entetes, "Attendus", "Présents", "En formation",
               *(f"{t['nom']}{' *' if t['compte'] else ''}" for t in types),
               "Absentéisme (%)"])  # fmt: skip
    for cell in ws[3]:
        cell.font = Font(bold=True)
    for debut, jours in [*lignes, (["Total", *[None] * (len(entetes) - 1)], data["total"])]:
        ws.append([*debut, jours["attendus"], jours["presents"], jours["formation"],
                   *(jours["absents"].get(t["id"], 0) for t in types), jours["taux"]])  # fmt: skip
        ws.cell(row=ws.max_row, column=len(entetes) + len(types) + 4).number_format = "0.0"
    for cell in ws[ws.max_row]:
        cell.font = Font(bold=True)
    for index, largeur in enumerate([*largeurs, 12, 12, 14, *[18] * len(types), 16], start=1):
        ws.column_dimensions[get_column_letter(index)].width = largeur
    ws.freeze_panes = "A4"


def classeur(data: dict) -> bytes:
    """The report as an .xlsx (D14): by agent, then by service."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Par agent"
    _feuille(ws, data, ["Matricule", "Agent", "Service"], [18, 34, 36], [
        ([li["matricule"], li["agent_nom"], li["unite_nom"] or SANS_SERVICE], li)
        for li in data["agents"]
    ])  # fmt: skip
    _feuille(wb.create_sheet("Par service"), data, ["Code", "Service", "Agents"], [14, 46, 10], [
        ([li["code"], "    " * li["niveau"] + li["nom"], li["agents"]], li)
        for li in data["services"]
    ])  # fmt: skip
    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
