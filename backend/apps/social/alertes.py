"""A care voucher about to expire, for the alert engine (voucher lifecycle D11, TRA-04)."""

from datetime import date

from apps.alertes.registre import Contexte, Echeance, enregistrer

from .models import BonDeSoins, StatutBon

BON_EXPIRE = "BON_EXPIRE"


def libelle_bon(bon: BonDeSoins, echeance: date | None = None) -> str:
    """The number only: neither the provider nor the care leaves Social by email."""
    return f"Bon {bon.numero}"


@enregistrer(
    BON_EXPIRE,
    libelle=libelle_bon,
    groupes=("Social", "Chef de service — Social"),
    objets=BonDeSoins.objects.all,
)
def bons_bientot_expires(contexte: Contexte):
    """The last day of the vouchers nobody has used yet: used or cancelled, their alert goes."""
    rows = BonDeSoins.objects.avec_statut(contexte.jour).filter(
        statut=StatutBon.EMIS, date_fin__range=(contexte.jour, contexte.fin)
    )
    return [Echeance(b.agent_id, b, b.date_fin) for b in rows]
