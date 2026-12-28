from django.contrib import admin

from apps.core.admin import BaseModelAdmin
from apps.referentiels.admin import OuvertFilter

from .models import (
    Bareme,
    CloturePaie,
    MontantGrade,
    PeriodePaie,
    RubriquePaie,
    TrancheIPR,
    VersementScolarite,
)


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


class MontantGradeInline(admin.TabularInline):
    model = MontantGrade
    fields = ["grade", "montant"]
    readonly_fields = fields
    extra = 0
    can_delete = False


class TrancheIPRInline(admin.TabularInline):
    model = TrancheIPR
    fields = ["plafond", "taux"]
    readonly_fields = fields
    extra = 0
    can_delete = False


class LectureSeule:
    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Bareme)
class BaremeAdmin(LectureSeule, BaseModelAdmin, admin.ModelAdmin):
    """Pay scale versions, read here: they are entered in SyRH, « Paie › Barèmes », so that a
    version and its lines are checked and saved together (pay scales D10)."""

    list_display = ["rubrique", "date_effet", "taux", "montant_enfant", "montant_epouse"]
    list_filter = ["rubrique"]
    fields = ["rubrique", "date_effet", "taux", "montant_enfant", "montant_epouse"]
    readonly_fields = fields
    inlines = [MontantGradeInline, TrancheIPRInline]


class CloturePaieInline(LectureSeule, admin.TabularInline):
    model = CloturePaie
    fields = ["operation", "remplace"]
    readonly_fields = fields
    extra = 0


class VersementScolariteInline(LectureSeule, admin.TabularInline):
    model = VersementScolarite
    fields = ["annee", "cree_par", "date_creation"]
    readonly_fields = fields
    extra = 0


@admin.register(PeriodePaie)
class PeriodePaieAdmin(LectureSeule, BaseModelAdmin, admin.ModelAdmin):
    """The months of pay, read here: « Paie › Périodes » opens and starts them, and the circuit
    closes them (pay period D10)."""

    list_display = ["mois", "etat", "demarree_le"]
    fields = ["mois", "etat", "demarree_le"]
    readonly_fields = fields
    inlines = [CloturePaieInline, VersementScolariteInline]
