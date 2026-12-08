"""The interns' register (interns D1 to D7): its models and messages, on the actions of
apps.registres.services, and the certificates (D14).
"""

from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.utils import timezone

from apps.referentiels.models import fr
from apps.registres.services import Registre
from apps.validations.models import EN_COURS, StatutOperation, TypeOperation

from .models import ChangementStage, DocumentStagiaire, Stage, Stagiaire

CHANGEMENT_EN_ATTENTE = "Une modification de ce stage attend déjà sa validation."
CHANGEMENT_ANCIEN = "Seule la dernière modification d'un stage se corrige."
STAGE_ANNULE = "Ce stage est annulé."
ATTESTE = "L'attestation de ce stage est établie : il ne change plus."
PAS_ATTESTABLE = "Seul un stage validé donne une attestation."
PAS_FINI = "L'attestation s'établit à partir du dernier jour du stage, le {jour}."
ENGAGE_DEJA = "Ce stagiaire a déjà été engagé comme agent."
ENGAGEMENT_EN_ATTENTE = (
    "Un stage ou sa modification attend sa validation : le stagiaire s'engage ensuite."
)
VERROU_ATTESTATION = 0x53795248_0508  # pg_advisory_xact_lock key: "SyRH" + 5.8


class RegistreStagiaires(Registre):
    personne = Stagiaire
    periode = Stage
    changement = ChangementStage
    document = DocumentStagiaire
    periodes = "stages"
    type_periode = TypeOperation.STAGE
    type_changement = TypeOperation.CHANGEMENT_STAGE
    changement_de = "changement_stage"
    liees = ("stagiaire", "operation__auteur", "type", "unite", "encadreur")

    IDENTITE_FIXE = (
        "Un stage de ce stagiaire est validé ou en cours de validation : seuls le Chef de "
        "service et la Direction RH corrigent son identité."
    )
    PAS_VALIDE = "Seul un stage validé se prolonge, se termine plus tôt ou s'annule."
    MEME_FIN = "Le stage finit déjà le {jour}."
    CHANGEMENT_EN_ATTENTE = CHANGEMENT_EN_ATTENTE
    CHANGEMENT_ANCIEN = CHANGEMENT_ANCIEN
    ANNULE = STAGE_ANNULE
    ENGAGE_DEJA = ENGAGE_DEJA
    ENGAGEMENT_EN_ATTENTE = ENGAGEMENT_EN_ATTENTE
    CONTRAT_TROP_TOT = "Le contrat commence après le dernier jour du stage, le {jour}."

    def refus_changement(self, periode: Stage) -> str | None:
        return ATTESTE if periode.numero_attestation else None


registre = RegistreStagiaires()
charger = registre.charger
ajouter_stage = registre.ajouter_periode
ajouter_stagiaire = registre.ajouter_personne
changer_fin = registre.changer_fin
annuler = registre.annuler
verifier_stage = registre.verifier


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
    registre.verrouiller(stage.stagiaire_id)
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
