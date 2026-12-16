"""Saving and reading pay scale versions (pay scales D1 to D8, specs/2026-12-15-pay-scales).

enregistrer() creates or corrects a version with all its lines in one transaction, after checking
that no saved month uses the one corrected (payroll run D12, specs/2026-12-16-payroll-run), and
them against the item's kind of scale; refusals are French ValidationErrors keyed by field
("montants" and "tranches" name the grade or the line). valeur_au() is what the pay engine of
phases 6.4 to 6.10 reads.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Max

from apps.agents.jours_paie import fin_du_mois
from apps.agents.releves import du_mois
from apps.referentiels.models import Grade, fr

from .models import (
    MONTANT_NEGATIF,
    STATUTS_RETENUS,
    TAUX_HORS_BORNES,
    VERSION_EXISTE,
    Bareme,
    GenreBareme,
    MontantGrade,
    PeriodePaie,
    RubriquePaie,
    TrancheIPR,
)

SANS_BAREME = "La rubrique « {code} » ne prend pas de barème : {mode}."
DATE_REQUISE = "Indiquez la date d'effet."
TAUX_REQUIS = "Indiquez le taux."
MONTANT_REQUIS = "Indiquez le montant."
GRADES_MANQUANTS = "Indiquez un montant pour chaque grade ouvert au {date} : il manque {grades}."
GRADE_FERME = "Le grade {grade} n'est pas ouvert au {date}."
GRADE_INCONNU = "Un des grades n'existe pas."
GRADE_EN_DOUBLE = "Le grade {grade} figure deux fois."
TRANCHES_REQUISES = "Indiquez au moins une tranche."
TRANCHE_MONTANTE = "Tranche {n} : le plafond doit dépasser celui de la tranche précédente."
TRANCHE_APRES_OUVERTE = "Tranche {n} : seule la dernière tranche est sans plafond."
DERNIERE_OUVERTE = "La dernière tranche doit être sans plafond."
TRANCHE_TAUX = "Tranche {n} : un taux va de 0 à 100 %."
VERSION_PAYEE = (
    "La paie {mois} est enregistrée : une version en vigueur avant la fin de ce mois ne se corrige "
    "plus. Ajoutez une nouvelle version."
)
TRANCHE_TAUX_REQUIS = "Tranche {n} : indiquez le taux."


@dataclass(frozen=True)
class Tranche:
    plafond: Decimal | None
    taux: Decimal


@dataclass(frozen=True)
class Allocations:
    enfant: Decimal
    epouse: Decimal


def dernier_mois_paye() -> date | None:
    """The last month whose saved figures count: in the circuit or closed (payroll run D12)."""
    return PeriodePaie.objects.filter(
        clotures__remplace=False, clotures__calcul__isnull=False,
        clotures__operation__statut__in=STATUTS_RETENUS,
    ).aggregate(mois=Max("mois"))["mois"]  # fmt: skip


def correction_refusee(bareme: Bareme, paye: date | None) -> str:
    """Why a version is no longer corrected, or ""; `paye` is dernier_mois_paye()."""
    if paye is None or bareme.date_effet > fin_du_mois(paye):
        return ""
    return VERSION_PAYEE.format(mois=du_mois(paye))


def version_au(rubrique: RubriquePaie, jour: date) -> Bareme | None:
    """The version in force on jour: the latest on or before it (D1)."""
    return rubrique.baremes.filter(date_effet__lte=jour).order_by("-date_effet").first()


def valeur_au(rubrique: RubriquePaie, jour: date, grade: Grade | int | None = None):
    """The value of rubrique in force on jour (D8): the amount of grade, the rate, the brackets
    in order, or the two family amounts. None before the first version, or for a grade without
    an amount."""
    version = version_au(rubrique, jour)
    if version is None:
        return None
    genre = rubrique.genre_bareme
    if genre == GenreBareme.PAR_GRADE:
        grade_id = grade.pk if isinstance(grade, Grade) else grade
        ligne = version.montants.filter(grade_id=grade_id).first()
        return ligne.montant if ligne else None
    if genre == GenreBareme.TAUX:
        return version.taux
    if genre == GenreBareme.TRANCHES_IPR:
        return [Tranche(t.plafond, t.taux) for t in version.tranches.all()]
    if genre == GenreBareme.ALLOCATIONS:
        return Allocations(version.montant_enfant, version.montant_epouse)
    return None


def _decimal(value) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value))
    except ArithmeticError:
        return None


def _taux(value, errors, champ, requis=TAUX_REQUIS) -> Decimal | None:
    taux = _decimal(value)
    if taux is None:
        errors.setdefault(champ, []).append(requis)
    elif not 0 <= taux <= 100:
        errors.setdefault(champ, []).append(TAUX_HORS_BORNES)
    return taux


def _montant(value, errors, champ) -> Decimal | None:
    montant = _decimal(value)
    if montant is None:
        errors.setdefault(champ, []).append(MONTANT_REQUIS)
    elif montant < 0:
        errors.setdefault(champ, []).append(MONTANT_NEGATIF)
    return montant


def _montants(lignes, jour: date, errors) -> list[tuple[int, Decimal]]:
    """The amounts per grade: every grade open on jour, once, none closed (D4)."""
    ouverts = {g.pk: g for g in Grade.objects.ouvertes(jour)}
    tous = Grade.objects.in_bulk({ligne.get("grade") for ligne in lignes} - {None})
    vus: set[int] = set()
    retenus = []
    for ligne in lignes:
        grade = tous.get(ligne.get("grade"))
        if grade is None:
            errors.setdefault("montants", []).append(GRADE_INCONNU)
            continue
        if grade.pk in vus:
            errors.setdefault("montants", []).append(GRADE_EN_DOUBLE.format(grade=grade.code))
            continue
        vus.add(grade.pk)
        if grade.pk not in ouverts:
            errors.setdefault("montants", []).append(
                GRADE_FERME.format(grade=grade.code, date=fr(jour))
            )
            continue
        montant = _decimal(ligne.get("montant"))
        if montant is None:
            errors.setdefault("montants", []).append(f"{grade.code} : {MONTANT_REQUIS}")
        elif montant < 0:
            errors.setdefault("montants", []).append(f"{grade.code} : {MONTANT_NEGATIF}")
        else:
            retenus.append((grade.pk, montant))
    manquants = [g.code for pk, g in ouverts.items() if pk not in vus]
    if manquants:
        errors.setdefault("montants", []).append(
            GRADES_MANQUANTS.format(date=fr(jour), grades=", ".join(sorted(manquants)))
        )
    return retenus


def _tranches(lignes, errors) -> list[tuple[Decimal | None, Decimal]]:
    """The IPR brackets: rising bounds, only the last one open (D6)."""
    if not lignes:
        errors.setdefault("tranches", []).append(TRANCHES_REQUISES)
        return []
    retenues = []
    precedent = Decimal(0)
    for n, ligne in enumerate(lignes, start=1):
        plafond = _decimal(ligne.get("plafond"))
        taux = _decimal(ligne.get("taux"))
        if taux is None:
            errors.setdefault("tranches", []).append(TRANCHE_TAUX_REQUIS.format(n=n))
        elif not 0 <= taux <= 100:
            errors.setdefault("tranches", []).append(TRANCHE_TAUX.format(n=n))
        derniere = n == len(lignes)
        if plafond is None and not derniere:
            errors.setdefault("tranches", []).append(TRANCHE_APRES_OUVERTE.format(n=n))
        elif plafond is not None and derniere:
            errors.setdefault("tranches", []).append(DERNIERE_OUVERTE)
        elif plafond is not None:
            if plafond <= precedent:
                errors.setdefault("tranches", []).append(TRANCHE_MONTANTE.format(n=n))
            precedent = plafond
        retenues.append((plafond, taux))
    return retenues


@transaction.atomic
def enregistrer(rubrique: RubriquePaie, data: dict, auteur, bareme: Bareme | None = None) -> Bareme:
    """Create a version of rubrique, or correct bareme, with all its lines (D1 to D7).

    data holds date_effet, and by kind: taux; montant_enfant and montant_epouse; montants as
    [{"grade": id, "montant": ...}]; tranches as [{"plafond": ... or None, "taux": ...}] in
    order.
    """
    if bareme is not None:
        # Wait for a submission under way: it holds its month's lock (periodes.soumettre()).
        list(PeriodePaie.objects.select_for_update().values_list("pk"))
        actuelle = Bareme.objects.get(pk=bareme.pk)
        if motif := correction_refusee(actuelle, dernier_mois_paye()):
            raise ValidationError(motif)
    genre = rubrique.genre_bareme
    if not genre:
        raise ValidationError(
            {
                "rubrique": [
                    SANS_BAREME.format(code=rubrique.code, mode=rubrique.get_mode_calcul_display())
                ]
            }
        )
    errors: dict[str, list[str]] = {}
    jour = data.get("date_effet")
    if not jour:
        errors["date_effet"] = [DATE_REQUISE]

    valeurs = {"taux": None, "montant_enfant": None, "montant_epouse": None}
    montants: list = []
    tranches: list = []
    if genre == GenreBareme.TAUX:
        valeurs["taux"] = _taux(data.get("taux"), errors, "taux")
    elif genre == GenreBareme.ALLOCATIONS:
        valeurs["montant_enfant"] = _montant(data.get("montant_enfant"), errors, "montant_enfant")
        valeurs["montant_epouse"] = _montant(data.get("montant_epouse"), errors, "montant_epouse")
    elif genre == GenreBareme.PAR_GRADE and jour:
        montants = _montants(data.get("montants") or [], jour, errors)
    elif genre == GenreBareme.TRANCHES_IPR:
        tranches = _tranches(data.get("tranches") or [], errors)

    if (
        jour
        and rubrique.baremes.filter(date_effet=jour)
        .exclude(pk=bareme.pk if bareme else None)
        .exists()
    ):
        errors.setdefault("date_effet", []).append(VERSION_EXISTE)
    if errors:
        raise ValidationError(errors)

    try:
        with transaction.atomic():
            if bareme is None:
                bareme = Bareme(rubrique=rubrique, cree_par=auteur)
            bareme.date_effet = jour
            for champ, valeur in valeurs.items():
                setattr(bareme, champ, valeur)
            bareme.modifie_par = auteur
            bareme.save()
            _remplacer_montants(bareme, montants, auteur)
            _remplacer_tranches(bareme, tranches, auteur)
    except IntegrityError as error:  # two saves of the same date at once
        raise ValidationError({"date_effet": [VERSION_EXISTE]}) from error
    return bareme


def _remplacer_montants(bareme: Bareme, montants, auteur) -> None:
    """Update the grades' amounts in place; a grade no longer listed is removed, audited."""
    existants = {ligne.grade_id: ligne for ligne in bareme.montants.all()}
    for grade_id, montant in montants:
        ligne = existants.pop(grade_id, None)
        if ligne is None:
            MontantGrade(
                bareme=bareme, grade_id=grade_id, montant=montant, cree_par=auteur,
                modifie_par=auteur,
            ).save()  # fmt: skip
        elif ligne.montant != montant:
            ligne.montant = montant
            ligne.modifie_par = auteur
            ligne.save()
    for ligne in existants.values():
        ligne.delete(auteur=auteur)


def _remplacer_tranches(bareme: Bareme, tranches, auteur) -> None:
    """Rewrite the brackets when they changed, each change audited."""
    actuelles = list(bareme.tranches.all())
    if [(t.plafond, t.taux) for t in actuelles] == tranches:
        return
    for tranche in actuelles:
        tranche.delete(auteur=auteur)
    for plafond, taux in tranches:
        TrancheIPR(
            bareme=bareme, plafond=plafond, taux=taux, cree_par=auteur, modifie_par=auteur
        ).save()
