from django.contrib import admin

from apps.core.admin import BaseModelAdmin
from apps.referentiels.admin import OuvertFilter

from .models import RubriquePaie


@admin.register(RubriquePaie)
class RubriquePaieAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Pay items (pay items D10), edited by Rémunération and its chef, never deleted. A
    changed rule closes the item and opens a successor."""

    list_display = [
        "code", "libelle", "nature", "mode_calcul", "role", "base", "imposable", "cotisable",
        "ordre", "date_ouverture", "date_fermeture",
    ]  # fmt: skip
    list_filter = ["nature", "mode_calcul", "imposable", "cotisable", OuvertFilter]
    search_fields = ["code", "libelle", "libelle_en"]
    fields = [
        "code", "libelle", "libelle_en", "nature", "mode_calcul", "role", "base", "imposable",
        "cotisable", "ordre", "date_ouverture", "date_fermeture",
    ]  # fmt: skip
