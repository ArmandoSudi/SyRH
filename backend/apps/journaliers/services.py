"""The day labourers' register (day labourers D1 to D8): its models and messages, on the actions
of apps.registres.services.
"""

from apps.registres.services import Registre
from apps.validations.models import TypeOperation

from .models import ChangementEngagement, DocumentJournalier, Engagement, Journalier


class RegistreJournaliers(Registre):
    personne = Journalier
    periode = Engagement
    changement = ChangementEngagement
    document = DocumentJournalier
    periodes = "engagements"
    type_periode = TypeOperation.JOURNALIER
    type_changement = TypeOperation.CHANGEMENT_JOURNALIER
    changement_de = "changement_engagement"
    liees = ("journalier", "operation__auteur", "unite")

    IDENTITE_FIXE = (
        "Un engagement de ce journalier est validé ou en cours de validation : seuls le Chef de "
        "service et la Direction RH corrigent son identité."
    )
    PAS_VALIDE = "Seul un engagement validé se prolonge, se termine plus tôt ou s'annule."
    MEME_FIN = "L'engagement finit déjà le {jour}."
    CHANGEMENT_EN_ATTENTE = "Une modification de cet engagement attend déjà sa validation."
    CHANGEMENT_ANCIEN = "Seule la dernière modification d'un engagement se corrige."
    ANNULE = "Cet engagement est annulé."
    ENGAGE_DEJA = "Ce journalier a déjà été engagé comme agent."
    ENGAGEMENT_EN_ATTENTE = (
        "Un engagement ou sa modification attend sa validation : le journalier s'engage comme "
        "agent ensuite."
    )
    CONTRAT_TROP_TOT = "Le contrat commence après le dernier jour presté, le {jour}."


registre = RegistreJournaliers()
