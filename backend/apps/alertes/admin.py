from django.contrib import admin

from .models import Alerte, EnvoiResume, ExecutionAlertes, Vue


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
    readonly_fields = ["erreurs_envoi"]


@admin.register(Alerte)
class AlerteAdmin(LectureSeule, admin.ModelAdmin):
    list_display = ["type", "agent", "stagiaire", "echeance", "delai_jours", "etat", "ouverte_le",
                    "fermee_le"]  # fmt: skip
    list_filter = ["type", "etat"]
    list_select_related = ["type", "agent", "stagiaire"]
    search_fields = ["agent__matricule", "agent__nom", "stagiaire__nom"]


@admin.register(Vue)
class VueAdmin(LectureSeule, admin.ModelAdmin):
    list_display = ["alerte", "utilisateur", "vue_le"]
    list_select_related = ["alerte__type", "utilisateur"]


@admin.register(EnvoiResume)
class EnvoiResumeAdmin(LectureSeule, admin.ModelAdmin):
    list_display = ["execution", "utilisateur", "envoye_le"]
    list_select_related = ["execution", "utilisateur"]
