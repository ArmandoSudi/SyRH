"""The entries of a month: adding for one or several agents, correcting and removing (typed items
D12 to D18, specs/2026-12-15-typed-items).

Every write holds the month's lock through periodes.verifier_modifiable(), so nothing changes once
the closing is submitted. Refusals are French ValidationErrors, keyed by field when there is one.
"""

from collections.abc import Sequence
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.agents.jours_paie import fin_du_mois
from apps.agents.models import Agent
from apps.agents.service import JoursDeService
from apps.referentiels.models import fr

from .models import (
    MODES_SAISIS,
    SAISIE_MOTIF,
    SAISIE_POSITIVE,
    ModeCalcul,
    PeriodePaie,
    RubriquePaie,
    SaisiePaie,
)
from .periodes import verifier_modifiable
from .prestation import presences

REQUIS = "Ce champ est requis."
DEUX_DECIMALES = "Indiquez un nombre avec deux décimales au plus."
TROP_GRAND = "Ce nombre est trop grand."
MOTIF_LONG = "Le motif ne dépasse pas 255 caractères."
MONTANT_INUTILE = "Cette rubrique se saisit en quantité et taux, sans montant."
QUANTITE_INUTILE = "Cette rubrique se saisit en montant, sans quantité ni taux."
NON_SAISIE = "La rubrique « {rubrique} » ne se saisit pas : SyRH la calcule."
NON_OUVERTE = "La rubrique « {rubrique} » n'est pas ouverte au {jour}."
SANS_AGENT = "Choisissez au moins un agent."
SANS_SERVICE = "Sans jour de service ce mois-ci : {agents}."
DEJA_SAISIS = "Déjà une saisie de cette rubrique ce mois-ci : {agents}."
DEJA_RETIREE = "Cette saisie a déjà été retirée."


def _nombre(valeur, champ: str, errors: dict) -> Decimal | None:
    """Above zero, with two decimals at most (D13), and within its column."""
    if valeur in (None, ""):
        errors[champ] = [REQUIS]
        return None
    try:
        nombre = Decimal(str(valeur))
    except InvalidOperation:
        nombre = Decimal("NaN")
    colonne = SaisiePaie._meta.get_field(champ)
    if not nombre.is_finite():
        errors[champ] = [DEUX_DECIMALES]
    elif nombre <= 0:
        errors[champ] = [SAISIE_POSITIVE]
    elif nombre >= Decimal(10) ** (colonne.max_digits - colonne.decimal_places):
        errors[champ] = [TROP_GRAND]
    elif nombre != nombre.quantize(Decimal("0.01")):
        errors[champ] = [DEUX_DECIMALES]
    else:
        return nombre.quantize(Decimal("0.01"))
    return None


def _valeurs(rubrique: RubriquePaie, data: dict, errors: dict) -> dict:
    """The values of the item's mode, and the reason (D12)."""
    par_mode = {
        ModeCalcul.MONTANT_SAISI: (("montant",), QUANTITE_INUTILE),
        ModeCalcul.QUANTITE_TAUX: (("quantite", "taux_unitaire"), MONTANT_INUTILE),
    }
    champs, inutile = par_mode[rubrique.mode_calcul]
    valeurs = {}
    for champ in ("montant", "quantite", "taux_unitaire"):
        valeurs[champ] = None
        if champ in champs:
            valeurs[champ] = _nombre(data.get(champ), champ, errors)
        elif data.get(champ) not in (None, ""):
            errors[champ] = [inutile]
    motif = " ".join(str(data.get("motif") or "").split())
    if len(motif) < 3:
        errors["motif"] = [SAISIE_MOTIF]
    elif len(motif) > 255:
        errors["motif"] = [MOTIF_LONG]
    return {**valeurs, "motif": motif}


def _noms(agents: Sequence[Agent]) -> str:
    return ", ".join(f"{a.matricule} {a.nom}" for a in agents)


def _verifier_agents(periode: PeriodePaie, rubrique, agents: Sequence[Agent]) -> list[str]:
    """Why these agents cannot all have the entry, naming them (D15, D17)."""
    if not agents:
        return [SANS_AGENT]
    mois = periode.mois
    service = JoursDeService(mois, fin_du_mois(mois), [a.pk for a in agents])
    _, presents = presences(mois, service)
    deja = set(
        SaisiePaie.objects.filter(periode=periode, rubrique=rubrique, agent__in=agents).values_list(
            "agent_id", flat=True
        )
    )
    return [
        message.format(agents=_noms(concernes))
        for message, concernes in (
            (SANS_SERVICE, [a for a in agents if a.pk not in presents]),
            (DEJA_SAISIS, [a for a in agents if a.pk in deja]),
        )
        if concernes
    ]


@transaction.atomic
def enregistrer(
    periode: PeriodePaie, rubrique: RubriquePaie, agents: Sequence[Agent], data: dict, auteur
) -> list[SaisiePaie]:
    """The same entry for every agent, all or none (D17)."""
    periode = verifier_modifiable(periode)
    if rubrique.mode_calcul not in MODES_SAISIS:
        raise ValidationError({"rubrique": [NON_SAISIE.format(rubrique=rubrique.libelle)]})
    errors: dict[str, list[str]] = {}
    if not rubrique.ouverte_le(periode.mois):
        errors["rubrique"] = [NON_OUVERTE.format(rubrique=rubrique.libelle, jour=fr(periode.mois))]
    agents = list({a.pk: a for a in agents}.values())
    if raisons := _verifier_agents(periode, rubrique, agents):
        errors["agents"] = raisons
    valeurs = _valeurs(rubrique, data, errors)
    if errors:
        raise ValidationError(errors)
    return [
        SaisiePaie.objects.create(
            periode=periode, agent=agent, rubrique=rubrique, cree_par=auteur, modifie_par=auteur,
            **valeurs,
        )
        for agent in agents
    ]  # fmt: skip


def _relire(saisie: SaisiePaie) -> SaisiePaie:
    """The entry as it is now, under the month's lock (D16)."""
    verifier_modifiable(saisie.periode)
    actuelle = SaisiePaie.objects.select_related("rubrique").filter(pk=saisie.pk).first()
    if actuelle is None:
        raise ValidationError(DEJA_RETIREE)
    return actuelle


@transaction.atomic
def corriger(saisie: SaisiePaie, data: dict, auteur) -> SaisiePaie:
    """Change the values and the reason; the agent, the item and the month stay."""
    saisie = _relire(saisie)
    errors: dict[str, list[str]] = {}
    valeurs = _valeurs(saisie.rubrique, data, errors)
    if errors:
        raise ValidationError(errors)
    for champ, valeur in valeurs.items():
        setattr(saisie, champ, valeur)
    saisie.modifie_par = auteur
    saisie.save()
    return saisie


@transaction.atomic
def retirer(saisie: SaisiePaie, auteur) -> None:
    """Delete it for good; the audit log keeps it (D18)."""
    _relire(saisie).delete(auteur=auteur)
