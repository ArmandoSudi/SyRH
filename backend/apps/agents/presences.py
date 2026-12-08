"""The monthly attendance report (attendance report D1 to D11, ADM-08), computed at each call from
the validated files; nothing is stored.

- An expected day is a day from Monday to Friday, not a public holiday, on which the agent is under
  contract, not gone and not suspended (D1, D2). The current month stops today (D5).
- An expected day covered by a validated absence is absent, any other present (D3, D4).
- Each day goes to the unit the agent is assigned to that day (D9).
"""

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta
from io import BytesIO

from django.db.models import Q
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from apps.referentiels.models import JourFerie, TypeAbsence, UniteOrganisationnelle
from apps.validations.models import StatutOperation as S
from apps.validations.serializers import nom_agent

from .jours_paie import fin_du_mois, unites_au
from .models import VALIDEE, Absence, Affectation, Agent, Contrat, Sortie, Suspension, fr, validee
from .recherche import sous_unites

SANS_SERVICE = "Sans service"


@dataclass
class Jours:
    """Expected days, and absent ones by type."""

    attendus: int = 0
    absents: Counter = field(default_factory=Counter)

    def ajouter(self, autre: "Jours") -> None:
        self.attendus += autre.attendus
        self.absents.update(autre.absents)

    def as_dict(self, comptes: set[int]) -> dict:
        """With the rate (D6): the absent days of the types that count, over the expected
        days, in percent, rounded half up to one decimal."""
        absents = sum(n for type_id, n in self.absents.items() if type_id in comptes)
        taux = None
        if self.attendus:
            taux = (2000 * absents + self.attendus) // (2 * self.attendus) / 10
        return {
            "attendus": self.attendus,
            "presents": self.attendus - self.absents.total(),
            "absents": dict(self.absents),
            "taux": taux,
        }


def _par_agent(rows: Iterable) -> dict[int, list]:
    groupes = defaultdict(list)
    for row in rows:
        groupes[row.agent_id].append(row)
    return groupes


def _dernier(rows: list, jour: date, champ: str):
    """The last of the rows, sorted by date, that has started on the day."""
    return next((row for row in reversed(rows) if getattr(row, champ) <= jour), None)


def _suspendu(suspensions: list[Suspension], jour: date) -> bool:
    """As Agent.suspension_au(): past its planned end, a suspension runs until the return."""
    periode = _dernier(suspensions, jour, "date_debut")
    if periode is None:
        return False
    reprise = getattr(periode, "reprise", None)
    return reprise is None or not validee(reprise) or reprise.date_reprise > jour


# Agent id -> unit id, None without an assignment -> days, the last unit of the month last.
Decompte = dict[int, dict[int | None, Jours]]


def decompte(debut: date, fin: date) -> Decompte:
    """The days from `debut` to `fin`, in one query per table whatever the number of agents."""
    feries = JourFerie.objects.dates(debut, fin)
    jours = [debut + timedelta(days=n) for n in range((fin - debut).days + 1)]
    ouvrables = [j for j in jours if j.weekday() < 5 and j not in feries]
    contrats = _par_agent(
        Contrat.objects.filter(VALIDEE, date_debut__lte=fin).filter(
            Q(date_fin__isnull=True) | Q(date_fin__gte=debut)
        )
    )
    sorties = dict(
        Sortie.objects.filter(VALIDEE, date_sortie__lt=fin).values_list("agent_id", "date_sortie")
    )
    suspensions = _par_agent(
        Suspension.objects.filter(VALIDEE, date_debut__lte=fin)
        .select_related("reprise__operation")
        .order_by("date_debut")
    )
    affectations = _par_agent(
        Affectation.objects.filter(VALIDEE, date_effet__lte=fin).order_by("date_effet", "pk")
    )
    absences = _par_agent(
        Absence.objects.filter(VALIDEE, date_debut__lte=fin, date_annulation__isnull=True)
        .with_fin_effective()
        .filter(fin_absence__gte=debut)
    )
    resultat: Decompte = {}
    for agent_id, periodes in contrats.items():
        unites: dict[int | None, Jours] = {}
        for jour in ouvrables:
            if (
                not any(c.en_vigueur(jour) for c in periodes)
                or (agent_id in sorties and sorties[agent_id] < jour)
                or _suspendu(suspensions.get(agent_id, []), jour)
            ):
                continue
            poste = _dernier(affectations.get(agent_id, []), jour, "date_effet")
            unite_id = poste.unite_id if poste else None
            # Moved to the end: the last key is the last unit, even after a return to it.
            compte = unites[unite_id] = unites.pop(unite_id, None) or Jours()
            compte.attendus += 1
            for absence in absences.get(agent_id, []):
                if absence.date_debut <= jour <= absence.fin_absence:
                    compte.absents[absence.type_id] += 1
                    break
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
    ws.append([*entetes, "Attendus", "Présents",
               *(f"{t['nom']}{' *' if t['compte'] else ''}" for t in types),
               "Absentéisme (%)"])  # fmt: skip
    for cell in ws[3]:
        cell.font = Font(bold=True)
    for debut, jours in [*lignes, (["Total", *[None] * (len(entetes) - 1)], data["total"])]:
        ws.append([*debut, jours["attendus"], jours["presents"],
                   *(jours["absents"].get(t["id"], 0) for t in types), jours["taux"]])  # fmt: skip
        ws.cell(row=ws.max_row, column=len(entetes) + len(types) + 3).number_format = "0.0"
    for cell in ws[ws.max_row]:
        cell.font = Font(bold=True)
    for index, largeur in enumerate([*largeurs, 12, 12, *[18] * len(types), 16], start=1):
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
