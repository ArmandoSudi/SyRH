"""Who validates an entry: the author's superiors (validation workflow D3 to D5).

The author's assignment in force gives their unit and their function's level.
Going up from that unit through its parents (bureau, service, direction), the
validators are the agents of the nearest unit holding a function of a higher
level, the lowest such level, and only those linked to a user account. A vacant
level is skipped. Nothing is stored: a change of chef reroutes pending entries.

A suspended agent neither holds a post nor validates (suspensions D15). A validated
interim in force holds its post for the day (interims D11): the interim
holder counts as holding the function's level in the unit, and whoever holds that
level there by assignment does not. The author's own level stays their assignment's.
"""

from datetime import date

from django.db.models import Exists, OuterRef

from apps.agents.models import Affectation, Agent, Interim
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
    """The user's assignment in force on the day, through their agent; None while the
    agent is suspended (suspensions D15)."""
    if user is None or user.agent_id is None:
        return None
    if Agent.objects.hors_service(jour).filter(pk=user.agent_id).exists():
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


def _titulaires(unite, jour: date) -> list[Affectation | Interim]:
    """Who holds a post in the unit on the day: the assignments in force, except at
    the levels an interim in force holds, plus those interims (interims D11). Both
    give `agent` and `fonction`."""
    suspendus = Agent.objects.hors_service(jour)  # suspensions D15, exit D9
    en_vigueur = list(
        Interim.objects.en_vigueur(jour)
        .filter(unite=unite)
        .annotate(suspendu=Exists(suspendus.filter(pk=OuterRef("agent_id"))))
        .select_related("fonction", "agent__utilisateur")
    )
    # An interim in force holds its level even when its holder is suspended: the
    # replaced holder does not take the post back, the entries go up.
    tenus = {niveau(i.fonction) for i in en_vigueur}
    interims = [
        i
        for i in en_vigueur
        if not i.suspendu
        and getattr(i.agent, "utilisateur", None)
        and i.agent.utilisateur.is_active
    ]
    affectations = [
        a
        for a in Affectation.objects.en_vigueur(jour)
        .filter(unite=unite, agent__utilisateur__is_active=True)
        .exclude(agent__in=suspendus)
        .select_related("fonction", "agent__utilisateur")
        if niveau(a.fonction) not in tenus
    ]
    return [*affectations, *interims]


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
