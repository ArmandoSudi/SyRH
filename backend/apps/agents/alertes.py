"""The agents' alert kinds, registered with the alert engine (alert engine D8, D16; career
alerts D1 to D11)."""

from collections import defaultdict
from datetime import date, timedelta

from django.db.models import DateField, Exists, ExpressionWrapper, OuterRef

from apps.alertes.registre import Contexte, Echeance, enregistrer
from apps.referentiels.models import Cle, JourFerie, NatureAbsence, Parametre, ParametreManquant
from apps.validations.models import StatutOperation

from .conges import jours_ouvres
from .dependants import enfants_atteignant, limite_au
from .durees import Motif, Seuils, ajoute_mois, retraite_prevue, veille_anniversaire
from .maladies import cumul, limite
from .models import VALIDEE, Absence, Agent, Contrat, Interim, Reprise, Sortie, Suspension

CARRIERE = ("Gestion de carrière", "Chef de service — Gestion de carrière", "Direction RH")

ENFANT_LIMITE_AGE = "ENFANT_LIMITE_AGE"
SANS_LIMITE = (
    "Le paramètre « Âge limite des enfants à charge » n'a pas de valeur au {jour} : aucune "
    "alerte d'enfant n'a été calculée."
)


def libelle_enfant(enfant, echeance: date | None = None) -> str:
    noms = " ".join(p.strip() for p in (enfant.prenom, enfant.nom, enfant.postnom) if p.strip())
    return f"Enfant : {noms}, né(e) le {enfant.date_naissance:%d/%m/%Y}"


@enregistrer(
    ENFANT_LIMITE_AGE,
    libelle=libelle_enfant,
    groupes=(
        "Administration du personnel",
        "Chef de service — Administration du personnel",
        "Direction RH",
    ),
)
def enfants_limite_age(contexte: Contexte):
    """A child reaching the age limit (ADM-16): the object is the child, the agent its
    parent, the due date the day it reaches the limit. An exited parent's children have no
    alert; without the parameter, nothing, with a warning."""
    limite = limite_au(contexte.jour)
    if limite is None:
        contexte.avertir(SANS_LIMITE.format(jour=f"{contexte.jour:%d/%m/%Y}"))
        return []
    sortis = set(Agent.objects.sortis(contexte.jour).values_list("pk", flat=True))
    return [
        Echeance(enfant.agent_id, enfant, jour_limite)
        for enfant, jour_limite in enfants_atteignant(contexte.jour, contexte.fin, limite)
        if enfant.agent_id not in sortis
    ]


def fr(jour: date) -> str:
    return f"{jour:%d/%m/%Y}"


def sorties() -> dict[int, date]:
    """The last day in service of each agent with a validated exit, in one query."""
    return dict(Sortie.objects.filter(VALIDEE).values_list("agent_id", "date_sortie"))


def en_service(sortie: dict[int, date], agent_id: int, echeance: date) -> bool:
    """Whether the agent is still in service on a deadline: a validated exit on or before
    it settles it (career alerts D3)."""
    depart = sortie.get(agent_id)
    return depart is None or depart > echeance


# Contracts (career alerts D6, D7).
FIN_CONTRAT = "FIN_CONTRAT"
FIN_PERIODE_ESSAI = "FIN_PERIODE_ESSAI"


def contrats():
    return Contrat.objects.select_related("type_contrat")


def libelle_contrat(contrat: Contrat, echeance: date | None = None) -> str:
    code = contrat.type_contrat.code
    if contrat.date_fin:
        texte = f"Contrat {code} du {fr(contrat.date_debut)} au {fr(contrat.date_fin)}"
    else:
        texte = f"Contrat {code} depuis le {fr(contrat.date_debut)}"
    if contrat.fin_periode_essai:
        texte += f" — essai jusqu'au {fr(contrat.fin_periode_essai)}"
    return texte


@enregistrer(FIN_CONTRAT, libelle=libelle_contrat, groupes=CARRIERE, objets=contrats)
def fins_de_contrat(contexte: Contexte):
    """A validated fixed-term contract ending within the horizon, unless a validated contract
    of the same agent starts the next day (a renewal, D7)."""
    lendemain = ExpressionWrapper(
        OuterRef("date_fin") + timedelta(days=1), output_field=DateField()
    )
    suivant = Contrat.objects.filter(VALIDEE, agent=OuterRef("agent"), date_debut=lendemain)
    rows = (
        contrats()
        .filter(VALIDEE, date_fin__range=(contexte.jour, contexte.fin))
        .exclude(Exists(suivant))
    )
    sortie = sorties()
    return [
        Echeance(c.agent_id, c, c.date_fin)
        for c in rows
        if en_service(sortie, c.agent_id, c.date_fin)
    ]


@enregistrer(FIN_PERIODE_ESSAI, libelle=libelle_contrat, groupes=CARRIERE, objets=contrats)
def fins_de_periode_essai(contexte: Contexte):
    """A validated contract whose probation ends within the horizon (D6)."""
    rows = contrats().filter(VALIDEE, fin_periode_essai__range=(contexte.jour, contexte.fin))
    sortie = sorties()
    return [
        Echeance(c.agent_id, c, c.fin_periode_essai)
        for c in rows
        if en_service(sortie, c.agent_id, c.fin_periode_essai)
    ]


# Suspensions (career alerts D9).
FIN_SUSPENSION = "FIN_SUSPENSION"


def suspensions():
    return Suspension.objects.select_related("type_suspension")


def libelle_suspension(suspension: Suspension, echeance: date | None = None) -> str:
    return (
        f"{suspension.type_suspension.nom} du {fr(suspension.date_debut)} "
        f"au {fr(suspension.date_fin)}"
    )


@enregistrer(FIN_SUSPENSION, libelle=libelle_suspension, groupes=CARRIERE, objets=suspensions)
def fins_de_suspension(contexte: Contexte):
    """The planned end of a chain's last validated period, within the horizon: a validated
    renewal moves it to the new period, a validated reprise de service settles it (D9)."""
    renouvelee = Suspension.objects.filter(VALIDEE, renouvelle=OuterRef("pk"))
    reprise = Reprise.objects.filter(VALIDEE, suspension=OuterRef("pk"))
    rows = (
        suspensions()
        .filter(VALIDEE, date_fin__range=(contexte.jour, contexte.fin))
        .exclude(Exists(renouvelee))
        .exclude(Exists(reprise))
    )
    sortie = sorties()
    return [
        Echeance(s.agent_id, s, s.date_fin)
        for s in rows
        if en_service(sortie, s.agent_id, s.date_fin)
    ]


# Interims (career alerts D10).
FIN_INTERIM = "FIN_INTERIM"


def interims():
    return Interim.objects.select_related("fonction", "unite")


def libelle_interim(interim: Interim, echeance: date | None = None) -> str:
    return f"Intérim {interim.poste} du {interim.periode}"


@enregistrer(FIN_INTERIM, libelle=libelle_interim, groupes=CARRIERE, objets=interims)
def fins_d_interim(contexte: Contexte):
    """A validated interim ending within the horizon; the agent is the one assuring it
    (D10)."""
    rows = interims().filter(VALIDEE, date_fin__range=(contexte.jour, contexte.fin))
    sortie = sorties()
    return [
        Echeance(i.agent_id, i, i.date_fin)
        for i in rows
        if en_service(sortie, i.agent_id, i.date_fin)
    ]


# Retirement (career alerts D8).
RETRAITE = "RETRAITE"
SANS_SEUILS = "{erreur} Aucune alerte de retraite n'a été calculée."


def motif_retraite(agent: Agent, echeance: date) -> str:
    """The reason of a retirement due on a day: the age when the day is the eve of a
    birthday (the age wins a tie, retirement forecast D2), else the career."""
    annees = (echeance + timedelta(days=1)).year - agent.date_naissance.year
    if veille_anniversaire(agent.date_naissance, annees) == echeance:
        return Motif.AGE
    return Motif.CARRIERE


def libelle_retraite(agent: Agent, echeance: date | None = None) -> str:
    if echeance is None:
        return "Retraite"
    if motif_retraite(agent, echeance) == Motif.AGE:
        annees = (echeance + timedelta(days=1)).year - agent.date_naissance.year
        return f"Retraite : {Motif.LABELS[Motif.AGE].lower()}, {annees} ans"
    return f"Retraite : {Motif.LABELS[Motif.CARRIERE]}"


@enregistrer(RETRAITE, libelle=libelle_retraite, groupes=CARRIERE)
def retraites(contexte: Contexte):
    """The last day in service of each agent in service, from the retirement forecast
    (3.7), when it falls within the horizon; an exit validated on or before it settles it
    (D3, D8). Without the age or career parameter, nothing, with a warning."""
    from .retraites import agents_en_service

    try:
        seuils = Seuils.au(contexte.jour)
    except ParametreManquant as erreur:
        contexte.avertir(SANS_SEUILS.format(erreur=erreur))
        return []
    echeances = []
    for agent in agents_en_service(contexte.jour):
        retraite = retraite_prevue(agent, contexte.jour, seuils)
        if retraite is None or not contexte.jour <= retraite.date <= contexte.fin:
            continue
        if retraite.date_sortie is not None and retraite.date_sortie <= retraite.date:
            continue
        echeances.append(Echeance(agent.pk, agent, retraite.date))
    return echeances


# Sick and maternity leave (maternity and sickness D14 to D17).
LIMITE_MALADIE = "LIMITE_MALADIE"
RETOUR_MATERNITE = "RETOUR_MATERNITE"
MALADIES_REPETEES = "MALADIES_REPETEES"
PERSONNEL = ("Administration du personnel", "Chef de service — Administration du personnel")
SANS_NOMBRE = "{erreur} Aucune alerte de congés de maladie répétés n'a été calculée."


def absences():
    return Absence.objects.select_related("type").with_fin_effective()


def maladies_par_agent(jour: date) -> dict[int, list[Absence]]:
    """Each agent's sick leave that counts (D7) and reaches into the last 13 months, oldest
    first, with `statut` and `fin_absence`, in one query."""
    rows = (
        absences()
        .filter(type__nature=NatureAbsence.MALADIE, date_debut__lte=jour)
        .comptees()
        .exclude(operation__statut=StatutOperation.BROUILLON)
        .with_statut()
        .filter(fin_absence__gte=ajoute_mois(jour, -13))
        .order_by("date_debut")
    )
    result: dict[int, list[Absence]] = defaultdict(list)
    for row in rows:
        result[row.agent_id].append(row)
    return result


def libelle_absence(absence: Absence, echeance: date | None = None) -> str:
    return f"{absence.type.nom} du {fr(absence.date_debut)} au {fr(absence.fin_effective)}"


def libelle_repetees(absence: Absence, echeance: date | None = None) -> str:
    return f"Congés de maladie répétés, le dernier depuis le {fr(absence.date_debut)}"


def depassement(rows: list[Absence], en_cours: Absence, contexte: Contexte) -> date | None:
    """The first day, from today to the horizon, when the cumul passes the limit if the leave
    in progress goes on without a break; None when it does not, or already did."""
    jour = contexte.jour
    maximum = limite(en_cours.type, en_cours.date_debut)
    passees = [(r.date_debut, min(r.fin_absence, jour)) for r in rows if r is not en_cours]

    def total(au: date) -> int:
        return cumul([*passees, (en_cours.date_debut, au)], au)

    if total(jour - timedelta(days=1)) > maximum:
        return None
    for n in range(contexte.horizon + 1):
        if total(jour + timedelta(days=n)) > maximum:
            return jour + timedelta(days=n)
    return None


@enregistrer(LIMITE_MALADIE, libelle=libelle_absence, groupes=(*PERSONNEL, "Direction RH"),
             objets=absences)  # fmt: skip
def limites_maladie(contexte: Contexte):
    """An agent on validated sick leave today whose cumul will pass the limit (D14)."""
    sortie = sorties()
    echeances = []
    for agent_id, rows in maladies_par_agent(contexte.jour).items():
        en_cours = rows[-1]
        if not en_cours.est_validee() or en_cours.fin_absence < contexte.jour:
            continue
        jour = depassement(rows, en_cours, contexte)
        if jour is not None and en_service(sortie, agent_id, jour):
            echeances.append(Echeance(agent_id, en_cours, jour))
    return echeances


@enregistrer(RETOUR_MATERNITE, libelle=libelle_absence, groupes=PERSONNEL, objets=absences)
def retours_maternite(contexte: Contexte):
    """The day after a validated maternity leave (D15)."""
    veille = timedelta(days=1)
    rows = absences().filter(
        VALIDEE,
        type__nature=NatureAbsence.MATERNITE,
        date_annulation__isnull=True,
        fin_absence__range=(contexte.jour - veille, contexte.fin - veille),
    )
    sortie = sorties()
    return [
        Echeance(a.agent_id, a, a.fin_absence + veille)
        for a in rows
        if en_service(sortie, a.agent_id, a.fin_absence + veille)
    ]


def conges_distincts(rows: list[Absence], feries: set[date]) -> list[Absence]:
    """The first absence of each separate sick leave: absences with no working day between
    them are one (D16)."""
    premiers: list[Absence] = []
    fin: date | None = None
    for row in rows:
        lendemain, veille = timedelta(days=1), row.date_debut - timedelta(days=1)
        if fin is None or jours_ouvres(fin + lendemain, veille, feries):
            premiers.append(row)
        fin = row.fin_absence
    return premiers


@enregistrer(MALADIES_REPETEES, libelle=libelle_repetees, groupes=("Direction RH",),
             objets=absences)  # fmt: skip
def maladies_repetees(contexte: Contexte):
    """Several separate validated sick leaves started in the last 12 months (D16): the due
    date is the day there are no longer enough of them."""
    jour = contexte.jour
    try:
        nombre = Parametre.valeur_au(Cle.MALADIES_REPETEES, jour)
    except ParametreManquant as erreur:
        contexte.avertir(SANS_NOMBRE.format(erreur=erreur))
        return []
    sortie = sorties()
    feries = JourFerie.objects.dates(ajoute_mois(jour, -20), jour)
    echeances = []
    for agent_id, rows in maladies_par_agent(jour).items():
        validees = [r for r in rows if r.est_validee()]
        recents = [r for r in conges_distincts(validees, feries)
                   if ajoute_mois(r.date_debut, 12) > jour]  # fmt: skip
        if len(recents) >= nombre and en_service(sortie, agent_id, jour):
            jusqu_au = ajoute_mois(recents[-nombre].date_debut, 12)
            echeances.append(Echeance(agent_id, recents[-1], jusqu_au))
    return echeances
