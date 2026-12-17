"""The heirs of an agent who died (exit D12): read by the exit and by the transfers of pay (final
settlement D15)."""

from .models import Agent


def ayants_droit(sortie) -> list[dict]:
    """For a death, the wife and children who were dependants on its date (exit D12)."""
    if not sortie.motif.deces:
        return []
    agent = Agent.objects.get(pk=sortie.agent_id)
    jour = sortie.date_sortie
    rows = []
    conjoint = agent.conjoint_a_charge(jour)
    if conjoint is not None:
        rows.append({"lien": "Épouse", "id": conjoint.pk, "date_naissance": conjoint.date_naissance,
                     "nom": " ".join(p for p in (conjoint.nom, conjoint.postnom, conjoint.prenom)
                                     if p)})  # fmt: skip
    for enfant in agent.enfants_a_charge(jour):
        rows.append({"lien": "Fille" if enfant.sexe == "F" else "Fils", "id": enfant.pk,
                     "date_naissance": enfant.date_naissance,
                     "nom": " ".join(p for p in (enfant.nom, enfant.postnom, enfant.prenom)
                                     if p)})  # fmt: skip
    return rows
