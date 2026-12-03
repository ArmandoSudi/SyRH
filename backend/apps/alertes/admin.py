from django.contrib import admin

from .models import Alerte, ExecutionAlertes


class LectureSeule:
    """Written by the engine only: read in Django admin, never changed nor deleted."""

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ExecutionAlertes)
class ExecutionAlertesAdmin(LectureSeule, admin.ModelAdmin):
    list_display = ["jour", "debut", "fin", "etat"]
    list_filter = ["etat"]


@admin.register(Alerte)
class AlerteAdmin(LectureSeule, admin.ModelAdmin):
    list_display = ["type", "agent", "echeance", "delai_jours", "etat", "ouverte_le", "fermee_le"]
    list_filter = ["type", "etat"]
    list_select_related = ["type", "agent"]
    search_fields = ["agent__matricule", "agent__nom"]
