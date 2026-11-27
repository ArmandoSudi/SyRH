from django.contrib import admin

from apps.core.admin import BaseModelAdmin

from .models import Decision, Operation, RegleApprobation


class DecisionInline(admin.TabularInline):
    model = Decision
    extra = 0
    can_delete = False
    fields = ["date_creation", "etape", "resultat", "motif", "approbation_incluse", "cree_par"]
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Operation)
class OperationAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Operations are read here; they move only through the Validations screen (D7)."""

    list_display = ["type_operation", "agent", "statut", "auteur", "date_soumission"]
    list_filter = ["statut", "type_operation"]
    search_fields = ["agent__matricule", "agent__nom"]
    list_select_related = ["agent", "auteur"]
    inlines = [DecisionInline]
    readonly_fields = [
        "type_operation", "agent", "statut", "auteur", "approbation_requise", "date_soumission"
    ]  # fmt: skip
    fields = readonly_fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(RegleApprobation)
class RegleApprobationAdmin(BaseModelAdmin, admin.ModelAdmin):
    list_display = ["type_operation", "approbation_direction_rh"]
    list_editable = ["approbation_direction_rh"]
    fields = ["type_operation", "approbation_direction_rh"]
    readonly_fields = ["type_operation"]

    def has_add_permission(self, request):
        return False
