"""Who validates an entry: the author's superiors (validation workflow D3 to D5).

The author's assignment in force gives their unit and their function's level.
Going up from that unit through its parents (bureau, service, direction), the
validators are the agents of the nearest unit holding a function of a higher
level, the lowest such level, and only those linked to a user account. A vacant
level is skipped. Nothing is stored: a change of chef reroutes pending entries.
"""

from datetime import date

from apps.agents.models import Affectation
from apps.referentiels.models import NiveauHierarchique

AUCUN_SUPERIEUR = "Aucun supérieur hiérarchique ne peut valider cette saisie."
SANS_AGENT = (
    "Votre compte n'est lié à aucun agent : l'administrateur doit le lier pour que vos "
    "saisies puissent être validées."
)


def niveau(fonction) -> int:
    """A function's level; a function without one counts as attaché de bureau (D1)."""
    return fonction.niveau_hierarchique or NiveauHierarchique.ATTACHE_BUREAU


def poste(user, jour: date) -> Affectation | None:
    """The user's assignment in force on the day, through their agent."""
    if user is None or user.agent_id is None:
        return None
    return (
        Affectation.objects.en_vigueur(jour)
        .filter(agent_id=user.agent_id)
        .select_related("unite", "fonction")
        .first()
    )


def niveau_de(user, jour: date) -> int | None:
    affectation = poste(user, jour)
    return niveau(affectation.fonction) if affectation else None


def _chaine(unite):
    while unite is not None:
        yield unite
        unite = unite.parent


def _titulaires(unite, jour: date) -> list[Affectation]:
    return list(
        Affectation.objects.en_vigueur(jour)
        .filter(unite=unite, agent__utilisateur__is_active=True)
        .select_related("fonction", "agent__utilisateur")
    )


def _au_dessus(user, jour: date, retenir) -> list:
    """Users found going up from the author's unit; `retenir(niveaux)` picks, in one
    unit, the level wanted among those above the author's, or None to go on."""
    affectation = poste(user, jour)
    if affectation is None:
        return []
    mien = niveau(affectation.fonction)
    for unite in _chaine(affectation.unite):
        titulaires = [
            a
            for a in _titulaires(unite, jour)
            if niveau(a.fonction) > mien and a.agent_id != user.agent_id
        ]
        voulu = retenir({niveau(a.fonction) for a in titulaires})
        if voulu is not None:
            users = [a.agent.utilisateur for a in titulaires if niveau(a.fonction) == voulu]
            return sorted({u.pk: u for u in users}.values(), key=lambda u: u.pk)
    return []


def validateurs(user, jour: date) -> list:
    """The users who validate an entry of `user` on that day (D3)."""
    return _au_dessus(user, jour, lambda niveaux: min(niveaux) if niveaux else None)


def approbateurs(user, jour: date) -> list:
    """The directeurs above `user`, who approve for the Direction RH (D10)."""
    directeur = NiveauHierarchique.DIRECTEUR
    return _au_dessus(user, jour, lambda niveaux: directeur if directeur in niveaux else None)
