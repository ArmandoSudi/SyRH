"""Default recipients of the alert types (alert engine D7).

A type's data migration creates the row only: on a new database the profile groups do not
exist yet, since ``sync_groups()`` creates them, audited, after ``migrate``. Right after it,
this gives each type the groups its calculator names, with an audit entry and no author,
unless its groups were already set once (by this or by an administrator).
"""

from django.contrib.auth.models import Group

from apps.audit.models import EntreeAudit
from apps.referentiels.models import TypeAlerte

from . import registre


def deja_regles(type_: TypeAlerte) -> bool:
    """Whether the type's groups were ever set: an audit entry that changed them."""
    return EntreeAudit.objects.filter(
        table__app_label="referentiels",
        table__model="typealerte",
        objet_id=type_.pk,
        changements__contains=[{"champ": "groupes"}],
    ).exists()


def lier_groupes_par_defaut() -> None:
    for type_ in TypeAlerte.objects.filter(code__in=registre.codes()):
        noms = registre.groupes_par_defaut(type_.code)
        if not noms or deja_regles(type_):
            continue
        type_.set_groupes(list(Group.objects.filter(name__in=noms)))
