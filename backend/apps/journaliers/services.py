"""The day labourers' register (day labourers D1 to D8, D15, D16): its models and messages, on the
actions of apps.registres.services. The days worked are in jours.py.
"""

from datetime import date

from django.db.models import Max

from apps.referentiels.models import fr
from apps.registres.services import Registre
from apps.validations.models import TypeOperation

from .models import ChangementEngagement, DocumentJournalier, Engagement, Journalier, JourPreste

JOURS_PRESTES = "Des jours sont déjà prestés : cet engagement ne s'annule plus."
FIN_AVANT_PRESTE = "Le {jour} est déjà presté : l'engagement ne peut pas finir avant."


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

    def refus_annulation(self, periode: Engagement) -> str | None:
        """D6."""
        return JOURS_PRESTES if periode.jours_prestes else None

    def refus_fin(self, periode: Engagement, fin: date) -> str | None:
        """D5."""
        dernier = periode.dernier_preste
        return FIN_AVANT_PRESTE.format(jour=fr(dernier)) if dernier and fin < dernier else None

    def dernier_jour(self, personne: Journalier) -> date | None:
        """D16: the last day worked, whatever the engagement's last day."""
        jours = JourPreste.objects.filter(engagement__journalier=personne, preste=True)
        return jours.aggregate(jour=Max("jour"))["jour"]


registre = RegistreJournaliers()
