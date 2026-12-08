"""Entering interns and internships, changing and cancelling them (interns D1 to D7).

Each action locks the intern first, so two entries at once cannot overlap. Refusals are French
ValidationErrors on their field. Submitting, validating and rejecting go through
apps.validations, which calls verifier_stage() each time.
"""

from datetime import date

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.base import ContentFile
from django.db import connection, transaction
from django.db.models import Max
from django.utils import timezone

from apps.agents.documents import clean_original_name, lire_fichier
from apps.agents.recherche import sans_accents
from apps.referentiels.models import fr
from apps.validations import services
from apps.validations.models import EN_COURS, MODIFIABLES, Operation, StatutOperation, TypeOperation

from .models import (
    DEJA_ENGAGE,
    FIN_AVANT_DEBUT,
    ChangementStage,
    DocumentStagiaire,
    Stage,
    Stagiaire,
)

IDENTITE = ("nom", "postnom", "prenom", "sexe", "date_naissance", "lieu_naissance", "nationalite")
CONTACT = ("telephone", "courriel")
IDENTITE_FIXE = (
    "Un stage de ce stagiaire est validé ou en cours de validation : seuls le Chef de service et "
    "la Direction RH corrigent son identité."
)
PAS_VALIDE = "Seul un stage validé se prolonge, se termine plus tôt ou s'annule."
MEME_FIN = "Le stage finit déjà le {jour}."
CHANGEMENT_EN_ATTENTE = "Une modification de ce stage attend déjà sa validation."
CHANGEMENT_ANCIEN = "Seule la dernière modification d'un stage se corrige."
MOTIF_REQUIS = "Indiquez le motif."
STAGE_ANNULE = "Ce stage est annulé."
ATTESTE = "L'attestation de ce stage est établie : il ne change plus."
PAS_ATTESTABLE = "Seul un stage validé donne une attestation."
PAS_FINI = "L'attestation s'établit à partir du dernier jour du stage, le {jour}."
ENGAGE_DEJA = "Ce stagiaire a déjà été engagé comme agent."
ENGAGEMENT_EN_ATTENTE = (
    "Un stage ou sa modification attend sa validation : le stagiaire s'engage ensuite."
)
CONTRAT_TROP_TOT = "Le contrat commence après le dernier jour du stage, le {jour}."
DOUBLONS_MAX = 10
VERROU_ATTESTATION = 0x53795248_0508  # pg_advisory_xact_lock key: "SyRH" + 5.8


def verrouiller(stagiaire_id: int) -> Stagiaire:
    return Stagiaire.objects.select_for_update().get(pk=stagiaire_id)


def charger(stage_id: int) -> Stage:
    """The internship with its actual last day and status."""
    return (
        Stage.objects.complets()
        .select_related("stagiaire", "operation__auteur", "type", "unite", "encadreur")
        .get(pk=stage_id)
    )


def doublons(nom: str, date_naissance: date):
    """D4: the interns with the same name, case and accents ignored, and birth date."""
    return Stagiaire.objects.filter(
        nom__unaccent__iexact=sans_accents(nom.strip()), date_naissance=date_naissance
    )[:DOUBLONS_MAX]


def ouvrir(type_operation: str, auteur) -> Operation:
    return Operation.objects.create(
        type_operation=type_operation, auteur=auteur, cree_par=auteur, modifie_par=auteur
    )


def identite(stagiaire: Stagiaire | None, data: dict, auteur) -> Stagiaire:
    """A new intern, or a correction (D5)."""
    if stagiaire is None:
        stagiaire = Stagiaire(cree_par=auteur)
    else:
        stagiaire = verrouiller(stagiaire.pk)
    avant = {name: getattr(stagiaire, name) for name in IDENTITE}
    for name, value in data.items():
        setattr(stagiaire, name, value)
    stagiaire.modifie_par = auteur
    stagiaire.full_clean()
    change = any(avant[name] != getattr(stagiaire, name) for name in IDENTITE)
    if (
        stagiaire.pk
        and change
        and not auteur.has_perm("stagiaires.corriger_identite")
        and stagiaire.stages.exclude(operation__statut__in=MODIFIABLES).exists()
    ):
        raise PermissionDenied(IDENTITE_FIXE)
    stagiaire.save()
    return stagiaire


@transaction.atomic
def corriger_identite(stagiaire: Stagiaire, data: dict, auteur) -> Stagiaire:
    return identite(stagiaire, data, auteur)


@transaction.atomic
def ajouter_stage(stagiaire: Stagiaire, data: dict, auteur, soumettre: bool) -> Stage:
    stagiaire = verrouiller(stagiaire.pk)
    stage = Stage(stagiaire=stagiaire, cree_par=auteur, modifie_par=auteur, **data)
    stage.full_clean(exclude=["operation"])
    stage.operation = ouvrir(TypeOperation.STAGE, auteur)
    stage.save()
    if soumettre:
        services.soumettre(stage.operation, auteur)
    return stage


def ajouter_stagiaire(personne: dict, data: dict, auteur, soumettre: bool) -> Stagiaire:
    """D1, D2: the intern and their first internship, or neither; the errors of both."""
    errors: dict[str, list[str]] = {}
    with transaction.atomic():
        stagiaire = None
        try:
            stagiaire = identite(None, personne, auteur)
        except ValidationError as error:
            errors.update(error.message_dict)
        try:
            if stagiaire is None:
                stage = Stage(**data)
                stage.full_clean(exclude=["operation", "stagiaire"])
            else:
                ajouter_stage(stagiaire, data, auteur, soumettre)
        except ValidationError as error:
            if not hasattr(error, "error_dict"):  # the circuit's
                raise
            errors.update(error.message_dict)
        if errors:
            raise ValidationError(errors)
    return stagiaire


@transaction.atomic
def corriger_stage(stage: Stage, data: dict, auteur, soumettre: bool) -> Stage:
    """D5: while it is a draft or rejected."""
    verrouiller(stage.stagiaire_id)
    stage = charger(stage.pk)
    for name, value in data.items():
        setattr(stage, name, value)
    stage.modifie_par = auteur
    stage.full_clean()
    stage.save()
    if soumettre:
        services.soumettre(stage.operation, auteur)
    return stage


def verifier_changement(stage: Stage, changement: ChangementStage) -> dict[str, list[str]]:
    """D6, D18: why a new last day cannot move on, by field. `stage` comes from charger()."""
    if stage.stagiaire.agent_id:
        return {"__all__": [DEJA_ENGAGE]}
    if stage.date_annulation:
        return {"__all__": [STAGE_ANNULE]}
    if stage.operation.statut != StatutOperation.VALIDEE:
        return {"__all__": [PAS_VALIDE]}
    if stage.numero_attestation:
        return {"__all__": [ATTESTE]}
    autres = stage.changements.exclude(pk=changement.pk)
    if autres.exclude(operation__statut__in=(StatutOperation.VALIDEE, StatutOperation.REJETEE)):
        return {"__all__": [CHANGEMENT_EN_ATTENTE]}
    if changement.pk and autres.filter(pk__gt=changement.pk).exists():
        return {"__all__": [CHANGEMENT_ANCIEN]}
    errors: dict[str, list[str]] = {}
    if not changement.motif.strip():
        errors["motif"] = [MOTIF_REQUIS]
    if changement.date_fin < stage.date_debut:
        errors["date_fin"] = [FIN_AVANT_DEBUT]
    elif changement.date_fin == stage.fin:
        errors["date_fin"] = [MEME_FIN.format(jour=fr(stage.fin))]
    else:
        stage.check_chevauchement(changement.date_fin, errors)
    return errors


@transaction.atomic
def changer_fin(
    stage: Stage, date_fin: date, motif: str, auteur, changement: ChangementStage | None = None
) -> ChangementStage:
    """D6: a new last day, or the correction of the last rejected one, submitted at once."""
    verrouiller(stage.stagiaire_id)
    stage = charger(stage.pk)
    if changement is None:
        changement = ChangementStage(stage=stage, cree_par=auteur)
    changement.date_fin = date_fin
    changement.motif = motif.strip()
    changement.modifie_par = auteur
    errors = verifier_changement(stage, changement)
    if errors:
        raise ValidationError(errors)
    if changement.pk is None:
        changement.operation = ouvrir(TypeOperation.CHANGEMENT_STAGE, auteur)
    changement.save()
    changement.operation = services.soumettre(changement.operation, auteur)
    return changement


@transaction.atomic
def annuler(stage: Stage, motif: str, auteur) -> Stage:
    """D7: a validated internship that did not take place."""
    verrouiller(stage.stagiaire_id)
    stage = charger(stage.pk)
    if stage.date_annulation or stage.operation.statut != StatutOperation.VALIDEE:
        raise ValidationError(PAS_VALIDE)
    if stage.numero_attestation:
        raise ValidationError(ATTESTE)
    if stage.changements.filter(operation__statut__in=EN_COURS).exists():
        raise ValidationError(CHANGEMENT_EN_ATTENTE)
    motif = (motif or "").strip()
    if not motif:
        raise ValidationError({"motif_annulation": [MOTIF_REQUIS]})
    stage.date_annulation = timezone.now()
    stage.motif_annulation = motif
    stage.annule_par = auteur
    stage.modifie_par = auteur
    stage.save(update_fields=["date_annulation", "motif_annulation", "annule_par"])
    return stage


def numero_suivant(annee: int) -> str:
    """D14: one series per year. The lock makes two issues at once wait for each other."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [VERROU_ATTESTATION])
    prefixe = f"ATS/{annee}/"
    pris = Stage.objects.filter(numero_attestation__startswith=prefixe).values_list(
        "numero_attestation", flat=True
    )
    dernier = max((int(numero.removeprefix(prefixe)) for numero in pris), default=0)
    return f"{prefixe}{dernier + 1:04d}"


@transaction.atomic
def attester(stage: Stage, auteur) -> Stage:
    """D14: give the internship its certificate, once; asked again, the same one."""
    verrouiller(stage.stagiaire_id)
    stage = charger(stage.pk)
    if stage.numero_attestation:
        return stage
    if stage.date_annulation or stage.operation.statut != StatutOperation.VALIDEE:
        raise ValidationError(PAS_ATTESTABLE)
    if stage.changements.filter(operation__statut__in=EN_COURS).exists():
        raise ValidationError(CHANGEMENT_EN_ATTENTE)
    jour = timezone.localdate()
    if jour < stage.fin:
        raise ValidationError(PAS_FINI.format(jour=fr(stage.fin)))
    stage.numero_attestation = numero_suivant(jour.year)
    stage.date_attestation = jour
    stage.attestation_par = auteur
    stage.modifie_par = auteur
    stage.save(update_fields=["numero_attestation", "date_attestation", "attestation_par"])
    return stage


def derniere_fin(stagiaire: Stagiaire) -> date | None:
    """The actual last day of their last validated internship."""
    return stagiaire.stages.valides().complets().aggregate(jour=Max("fin"))["jour"]


def refus_engagement(stagiaire: Stagiaire) -> str | None:
    """D18: why an intern cannot be hired now, whatever the contract."""
    if stagiaire.agent_id:
        return ENGAGE_DEJA
    if (
        stagiaire.stages.filter(operation__statut__in=EN_COURS).exists()
        or ChangementStage.objects.filter(
            stage__stagiaire=stagiaire, operation__statut__in=EN_COURS
        ).exists()
    ):
        return ENGAGEMENT_EN_ATTENTE
    return None


def contrat_trop_tot(stagiaire: Stagiaire, debut: date) -> str | None:
    """D18: the first contract starts after the last internship."""
    fin = derniere_fin(stagiaire)
    return CONTRAT_TROP_TOT.format(jour=fr(fin)) if fin and debut <= fin else None


def lier_agent(stagiaire: Stagiaire, agent, auteur) -> None:
    """D17, in the hiring's transaction, with the intern locked."""
    stagiaire.agent = agent
    stagiaire.modifie_par = auteur
    stagiaire.save()


def deposer(stagiaire: Stagiaire, titre: str, fichier, auteur) -> DocumentStagiaire:
    """D11: the checks of the agents' documents, then the encrypted file."""
    content, mime = lire_fichier(fichier)
    document = DocumentStagiaire(
        stagiaire=stagiaire,
        titre=titre.strip(),
        nom_original=clean_original_name(getattr(fichier, "name", ""), mime),
        type_mime=mime,
        taille=len(content),
        cree_par=auteur,
        modifie_par=auteur,
    )
    document.full_clean(exclude=["fichier"])
    try:
        with transaction.atomic():
            document.fichier.save("document", ContentFile(content), save=False)
            document.save()
    except Exception:
        # No row, so no file.
        if document.fichier.name:
            document.fichier.storage.delete(document.fichier.name)
        raise
    return document


def verifier_stage(operation: Operation) -> list[str]:
    """Why an internship, its change or an intern's hiring cannot move on: the intern was hired
    meanwhile, or, when a draft or rejected entry is sent again, a check that no longer holds."""
    errors: dict[str, list[str]] = {}
    if operation.type_operation == TypeOperation.STAGE:
        stage = operation.stage
        if stage.stagiaire.agent_id:
            return [DEJA_ENGAGE]
        if operation.statut in MODIFIABLES:
            stage.check_saisie(errors)
            stage.check_chevauchement(stage.date_fin, errors)
    elif operation.type_operation == TypeOperation.CHANGEMENT_STAGE:
        changement = operation.changement_stage
        errors = verifier_changement(charger(changement.stage_id), changement)
    elif operation.type_operation == TypeOperation.ENGAGEMENT:
        # A contract corrected since the hiring (D18).
        stagiaire = Stagiaire.objects.filter(agent=operation.agent_id).first()
        premier = operation.contrats.order_by("date_debut").first()
        if stagiaire and premier:
            refus = contrat_trop_tot(stagiaire, premier.date_debut)
            return [refus] if refus else []
    return [message for messages in errors.values() for message in messages]
