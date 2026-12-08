"""The alert engine (alert engine D3, D4, D8 to D13, D15).

`calculer(jour)` asks each active type's calculator for the deadlines within its largest
lead time and brings the stored alerts in line:

- a lead time reached by a deadline, with no open row yet, opens one (D10);
- an open row whose due date has passed becomes past due (`echue`);
- an open row whose deadline is no longer returned (vanished, moved, type inactive or
  without calculator) is resolved (D11).

Running twice on a day changes nothing the second time (D12). The work is a fixed number of
queries per type, whatever the number of agents or alerts (D13). Everything happens in one
transaction under an advisory lock (D3); the journal row is written outside it, so a failed
run keeps its error while its alert writes are rolled back (D15).
"""

import traceback
from collections import defaultdict
from datetime import date

from django.contrib.contenttypes.models import ContentType
from django.db import connection, transaction
from django.utils import timezone

from apps.referentiels.models import TypeAlerte

from . import registre
from .models import Alerte, EtatAlerte, EtatExecution, ExecutionAlertes

# pg_try_advisory_xact_lock key: "SyRH" + 4.1, any constant other code does not use.
VERROU = 0x5352_4841_0401

SANS_CALCUL = "Le type d'alerte « {nom} » ({code}) n'a pas de calcul : ses alertes sont résolues."
DEJA_EN_COURS = "Un autre calcul des alertes était en cours : celui-ci n'a rien fait."


class CalculEchoue(RuntimeError):
    """The run failed; its journal row holds the error."""

    def __init__(self, execution: ExecutionAlertes):
        super().__init__(execution.erreur.splitlines()[-1] if execution.erreur else "")
        self.execution = execution


def calculer(jour: date | None = None) -> ExecutionAlertes:
    """Run the engine for `jour` (default today, D4) and return its journal row.

    Raises CalculEchoue after recording the error when the run fails."""
    jour = jour or timezone.localdate()
    execution = ExecutionAlertes.objects.create(jour=jour)
    try:
        with transaction.atomic():
            if not _verrouiller():
                execution.etat = EtatExecution.IGNOREE
                execution.avertissements = [DEJA_EN_COURS]
            else:
                execution.bilan, execution.avertissements = _appliquer(jour, execution)
                execution.etat = EtatExecution.REUSSIE
    except Exception:
        execution.etat = EtatExecution.ECHOUEE
        execution.erreur = traceback.format_exc()
        execution.fin = timezone.now()
        execution.save()
        raise CalculEchoue(execution) from None
    execution.fin = timezone.now()
    execution.save()
    return execution


def _verrouiller() -> bool:
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_xact_lock(%s)", [VERROU])
        return cursor.fetchone()[0]


def _appliquer(jour: date, execution: ExecutionAlertes):
    bilan: dict[str, dict[str, int]] = {}
    avertissements: list[str] = []
    types = list(TypeAlerte.objects.order_by("code"))
    ouvertes = list(Alerte.objects.filter(etat=EtatAlerte.OUVERTE))
    deja = {(a.type_id, *a.cle, a.delai_jours) for a in ouvertes}

    trouvees: dict[int, set[tuple]] = defaultdict(set)  # type id -> deadlines found
    calcules: set[int] = set()  # the types whose deadlines were computed
    nouvelles: list[Alerte] = []
    for type_ in types:
        compte = bilan.setdefault(type_.code, {"ouvertes": 0, "echues": 0, "resolues": 0})
        if not type_.actif:
            continue
        calcul = registre.calculateur(type_.code)
        if calcul is None:
            avertissements.append(SANS_CALCUL.format(nom=type_.nom, code=type_.code))
            continue
        calcules.add(type_.pk)
        contexte = registre.Contexte(jour=jour, horizon=type_.horizon)
        for echeance in calcul(contexte):
            if not jour <= echeance.date <= contexte.fin:
                continue
            objet_type = ContentType.objects.get_for_model(echeance.objet)  # cached
            cle = (objet_type.pk, echeance.objet.pk, echeance.date)
            trouvees[type_.pk].add(cle)
            reste = (echeance.date - jour).days
            for delai in type_.delais_jours:
                if reste <= delai and (type_.pk, *cle, delai) not in deja:
                    deja.add((type_.pk, *cle, delai))
                    nouvelles.append(
                        Alerte(
                            type=type_,
                            agent_id=echeance.agent_id,
                            stagiaire_id=echeance.stagiaire_id,
                            objet_type_id=objet_type.pk,
                            objet_id=echeance.objet.pk,
                            echeance=echeance.date,
                            delai_jours=delai,
                            ouverte_le=jour,
                            execution_ouverture=execution,
                        )
                    )
                    compte["ouvertes"] += 1
        avertissements.extend(contexte.avertissements)

    codes = {type_.pk: type_.code for type_ in types}
    echues, resolues = [], []
    for alerte in ouvertes:
        if alerte.echeance < jour:
            echues.append(alerte.pk)
            bilan[codes[alerte.type_id]]["echues"] += 1
        elif alerte.type_id not in calcules or alerte.cle not in trouvees[alerte.type_id]:
            resolues.append(alerte.pk)
            bilan[codes[alerte.type_id]]["resolues"] += 1

    fermeture = {"fermee_le": jour, "execution_fermeture": execution}
    if echues:
        Alerte.objects.filter(pk__in=echues).update(etat=EtatAlerte.ECHUE, **fermeture)
    if resolues:
        Alerte.objects.filter(pk__in=resolues).update(etat=EtatAlerte.RESOLUE, **fermeture)
    Alerte.objects.bulk_create(nouvelles, batch_size=500)
    return bilan, avertissements
