"""What changes from one version of a price list to the next, act by act (tariff grid D14, D16)."""

from collections.abc import Iterable
from decimal import Decimal


def comparer(avant: Iterable[dict], apres: Iterable[dict]) -> dict:
    """The acts are matched by code. One whose price and label both change is in both lists."""
    anciens = {acte["code"]: acte for acte in avant}
    nouveaux = {acte["code"]: acte for acte in apres}
    prix, textes, inchanges = [], [], 0
    for code in sorted(nouveaux.keys() & anciens.keys()):
        ancien, nouveau = anciens[code], nouveaux[code]
        prix_change = (ancien["prix"], ancien["devise"]) != (nouveau["prix"], nouveau["devise"])
        texte_change = any(ancien[c] != nouveau[c] for c in ("libelle", "categorie"))
        if prix_change:
            prix.append(_prix(ancien, nouveau))
        if texte_change:
            textes.append({
                "code": code, "libelle": nouveau["libelle"], "categorie": nouveau["categorie"],
                "libelle_avant": ancien["libelle"], "categorie_avant": ancien["categorie"],
            })  # fmt: skip
        inchanges += not (prix_change or texte_change)
    # The changes of currency first, then the largest percentages.
    prix.sort(
        key=lambda p: (p["ecart"] is not None, -abs(Decimal(p["pourcentage"] or 0)), p["code"])
    )
    return {
        "ajoutes": [_acte(nouveaux[c]) for c in sorted(nouveaux.keys() - anciens.keys())],
        "retires": [_acte(anciens[c]) for c in sorted(anciens.keys() - nouveaux.keys())],
        "prix": prix,
        "textes": textes,
        "inchanges": inchanges,
    }


def _acte(acte: dict) -> dict:
    return {**{c: acte[c] for c in ("code", "libelle", "categorie", "devise")},
            "prix": f"{acte['prix']:.2f}"}  # fmt: skip


def _prix(ancien: dict, nouveau: dict) -> dict:
    ligne = {
        **_acte(nouveau), "prix_avant": f"{ancien['prix']:.2f}", "devise_avant": ancien["devise"],
        "ecart": None, "pourcentage": None,
    }  # fmt: skip
    if ancien["devise"] == nouveau["devise"]:
        ecart = nouveau["prix"] - ancien["prix"]
        ligne["ecart"] = f"{ecart:.2f}"
        ligne["pourcentage"] = f"{ecart * 100 / ancien['prix']:.1f}"
    return ligne
