"""The figures of the dashboard (specs/2026-12-28-dashboard). Nothing is stored: each comes from the
module that owns it."""

from collections import Counter
from collections.abc import Iterable
from datetime import date

from django.db.models import Sum
from django.utils import timezone

from apps.agents.durees import ajoute_mois
from apps.agents.jours_paie import fin_du_mois
from apps.agents.models import VALIDEE, Contrat, Sortie, StatutAgent, validee
from apps.agents.presences import Jours, decompte
from apps.agents.service import JoursDeService
from apps.listes.sources import SOURCES, Demande, Fiche, nom_complet
from apps.paie.models import BulletinPaie, LigneBulletin, NatureRubrique
from apps.referentiels.models import TypeAbsence
from apps.social import consommation as soins
from apps.validations.models import StatutOperation

MOIS = 12
SANS = "Non renseigné"
AGES = ((30, "Moins de 30 ans"), (40, "30 à 39 ans"), (50, "40 à 49 ans"), (60, "50 à 59 ans"))
AGE_MAX = "60 ans et plus"
HORS_EFFECTIF = (StatutAgent.DETACHE, StatutAgent.EN_DISPONIBILITE)


def derniers_mois(jour: date) -> list[date]:
    """The first days of the last twelve months, this one included."""
    premier = jour.replace(day=1)
    return [ajoute_mois(premier, -n) for n in reversed(range(MOIS))]


def _tranche(age: int) -> str:
    return next((nom for limite, nom in AGES if age < limite), AGE_MAX)


def _parts(valeurs: Iterable, ordre: list[str] | None = None) -> list[dict]:
    """The number of agents by value: in the order given, or the largest first; those without a
    value last."""
    comptes = Counter(v or SANS for v in valeurs)
    rang = {nom: n for n, nom in enumerate(ordre or ())}
    noms = sorted(comptes, key=lambda n: (n == SANS, rang.get(n, 0), -comptes[n], n))
    return [{"nom": nom, "nombre": comptes[nom]} for nom in noms]


def _depart(fiche: Fiche, limite: date) -> tuple[date, str] | None:
    """The first reason an agent leaves for before the limit (D4)."""
    sortie = getattr(fiche.agent, "sortie", None)
    if sortie is not None and validee(sortie) and sortie.date_sortie <= limite:
        return sortie.date_sortie, sortie.motif.nom
    motifs = []
    if fiche.retraite:
        motifs.append((fiche.retraite.date, "Retraite"))
    if fiche.contrat and fiche.contrat.date_fin:
        motifs.append((fiche.contrat.date_fin, "Fin de contrat"))
    premier = min(motifs, default=None)
    return premier if premier and premier[0] <= limite else None


def effectif() -> dict:
    """D2 to D4."""
    jour = timezone.localdate()
    source = SOURCES["agents"]
    colonnes = {c.cle: c.lire for c in source.colonnes}
    fiches = list(source.lignes(Demande(jour, jour, jour)))
    presents = [f for f in fiches if f.statut == StatutAgent.ACTIF]

    def parts(cle: str) -> list[dict]:
        return _parts(colonnes[cle](f) for f in presents)

    limite = ajoute_mois(jour, MOIS)
    departs = [
        {
            "agent": f.agent.pk, "nom": nom_complet(f.agent),
            "service": f.unite("service") or f.unite("direction"), "date": d[0], "motif": d[1],
        }
        for f in presents
        if (d := _depart(f, limite))
    ]  # fmt: skip
    debut = jour.replace(month=1, day=1)
    # An agent's first contract is their hiring.
    engages = (
        Contrat.objects.filter(VALIDEE, date_debut__range=(debut, jour))
        .exclude(agent__in=Contrat.objects.filter(VALIDEE, date_debut__lt=debut).values("agent"))
        .values("agent").distinct().count()
    )  # fmt: skip
    return {
        "jour": jour,
        "effectif": len(presents),
        "hors_effectif": sum(f.statut in HORS_EFFECTIF for f in fiches),
        "engagements": engages,
        "sorties": Sortie.objects.filter(VALIDEE, date_sortie__range=(debut, jour)).count(),
        "evolution": _evolution(jour),
        "repartitions": {
            "sexe": parts("sexe"),
            "age": _parts(
                (_tranche(colonnes["age"](f)) for f in presents),
                [*(nom for _, nom in AGES), AGE_MAX],
            ),
            "categorie": parts("categorie"),
            "grade": parts("grade"),
            "service": _parts(f.unite("service") or f.unite("direction") for f in presents),
        },
        "departs": sorted(departs, key=lambda d: (d["date"], d["nom"])),
    }


def _evolution(jour: date) -> list[dict]:
    mois = derniers_mois(jour)
    fins = [min(fin_du_mois(m), jour) for m in mois]
    service = JoursDeService(mois[0], jour)
    return [
        {"mois": f"{m:%Y-%m}", "valeur": sum(service.en_service(a, fin) for a in service.agents)}
        for m, fin in zip(mois, fins, strict=True)
    ]


def absenteisme() -> dict:
    """The rate of the attendance report, by month (D6)."""
    jour = timezone.localdate()
    comptes = set(TypeAbsence.objects.filter(compte_absenteisme=True).values_list("pk", flat=True))
    lus = []
    for mois in derniers_mois(jour):
        total = Jours()
        for unites in decompte(mois, min(fin_du_mois(mois), jour)).values():
            for jours in unites.values():
                total.ajouter(jours)
        lus.append({"mois": f"{mois:%Y-%m}", "valeur": total.as_dict(comptes)["taux"]})
    return {"mois": lus}


def masse_salariale() -> dict:
    """What the pay of the closed months costs the ARPTC (D5), in USD."""
    premier = derniers_mois(timezone.localdate())[0]
    payes = {
        "cloture__remplace": False,
        "cloture__operation__statut": StatutOperation.VALIDEE,
        "cloture__periode__mois__gte": premier,
    }
    mois = {
        m["cloture__periode__mois"]: m
        for m in BulletinPaie.objects.filter(**payes).order_by()
        .values("cloture__periode__mois")
        .annotate(brut=Sum("total_brut"), avantages=Sum("avantages"))
    }  # fmt: skip
    patronales = dict(
        LigneBulletin.objects.filter(
            nature=NatureRubrique.COTISATION_PATRONALE,
            **{f"bulletin__{champ}": valeur for champ, valeur in payes.items()},
        )
        .order_by()
        .values_list("bulletin__cloture__periode__mois")
        .annotate(Sum("montant"))
    )
    return {
        "mois": [
            {"mois": f"{m:%Y-%m}", "valeur": lu["brut"] + lu["avantages"] + patronales.get(m, 0)}
            for m, lu in sorted(mois.items())
        ]
    }


def depenses_medicales() -> dict:
    """The medical consumption by month (D7), a list for each currency with a spend."""
    mois = derniers_mois(timezone.localdate())
    lue = soins.consommation(soins.Demande(soins.Groupe.MOIS, mois[0], mois[-1]))
    rangs = {r.cle: r.montants for r in lue.rangs}
    return {
        "devises": [
            {
                "devise": devise,
                "total": total,
                "mois": [
                    {"mois": cle, "valeur": rangs.get(cle, {}).get(devise, 0)}
                    for cle in (f"{m:%Y-%m}" for m in mois)
                ],
            }
            for devise, total in lue.totaux.items()
            if total
        ]
    }


__all__ = ["absenteisme", "depenses_medicales", "effectif", "masse_salariale"]
