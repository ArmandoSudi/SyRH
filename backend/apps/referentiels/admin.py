from django import forms
from django.contrib import admin
from django.utils import timezone

from apps.core.admin import BaseModelAdmin
from apps.core.mixins import request_author

from .models import (
    Banque,
    Categorie,
    Echelon,
    Fonction,
    Grade,
    JourFerie,
    MajorationHeures,
    MotifSortie,
    Parametre,
    PieceRequise,
    Site,
    TypeAbsence,
    TypeAlerte,
    TypeContrat,
    TypeDistinction,
    TypeDocument,
    TypeSanction,
    TypeStage,
    TypeSuspension,
    UniteOrganisationnelle,
)


class OuvertFilter(admin.SimpleListFilter):
    """Open today or closed, by the first-closed-day rule (D7)."""

    title = "statut"
    parameter_name = "statut"

    def lookups(self, request, model_admin):
        return [("ouvert", "Ouvert aujourd'hui"), ("ferme", "Fermé")]

    def queryset(self, request, queryset):
        if self.value() not in ("ouvert", "ferme"):
            return queryset
        today = timezone.localdate()
        if queryset.model is Site:
            opened = queryset.ouverts(today)
        else:
            opened = queryset.ouvertes(today)
        if self.value() == "ouvert":
            return opened
        return queryset.exclude(pk__in=opened.values("pk"))


@admin.register(Site)
class SiteAdmin(BaseModelAdmin, admin.ModelAdmin):
    list_display = ["code", "nom", "ville", "siege", "date_fermeture"]
    list_filter = ["siege", OuvertFilter]
    search_fields = ["code", "nom", "ville"]
    fields = ["code", "nom", "ville", "siege", "date_fermeture"]


@admin.register(UniteOrganisationnelle)
class UniteOrganisationnelleAdmin(BaseModelAdmin, admin.ModelAdmin):
    list_display = ["code", "nom", "type", "parent", "site", "date_ouverture", "date_fermeture"]
    list_filter = ["type", "site", OuvertFilter]
    search_fields = ["code", "nom"]
    autocomplete_fields = ["parent", "site"]
    list_select_related = ["parent", "site"]
    fields = ["type", "code", "nom", "parent", "site", "date_ouverture", "date_fermeture"]

    def get_readonly_fields(self, request, obj=None):
        readonly = super().get_readonly_fields(request, obj)
        if obj is None:
            return readonly
        # A restructuring closes the unit and opens a new one (D8).
        return (*UniteOrganisationnelle.FIXED, *readonly)


class ClassificationAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Rows with ClassificationRules: the classification, document types and required
    documents. The parent and the FIXED fields are read-only once saved. No inlines:
    BaseModelAdmin stamps the author on the main row only (classification D22)."""

    def get_readonly_fields(self, request, obj=None):
        readonly = super().get_readonly_fields(request, obj)
        fixed = ((self.model.PARENT,) if self.model.PARENT else ()) + self.model.FIXED
        if obj is None or not fixed:
            return readonly
        # A reform closes the row and opens a new one (D11).
        return (*fixed, *readonly)


@admin.register(Categorie)
class CategorieAdmin(ClassificationAdmin):
    list_display = ["code", "nom", "rang", "date_ouverture", "date_fermeture"]
    list_filter = [OuvertFilter]
    search_fields = ["code", "nom"]
    fields = ["code", "nom", "rang", "date_ouverture", "date_fermeture"]


@admin.register(Grade)
class GradeAdmin(ClassificationAdmin):
    list_display = ["code", "nom", "categorie", "rang", "date_ouverture", "date_fermeture"]
    list_filter = ["categorie", OuvertFilter]
    search_fields = ["code", "nom"]
    autocomplete_fields = ["categorie"]
    list_select_related = ["categorie"]
    fields = ["categorie", "code", "nom", "rang", "date_ouverture", "date_fermeture"]


@admin.register(Echelon)
class EchelonAdmin(ClassificationAdmin):
    list_display = ["grade", "numero", "date_ouverture", "date_fermeture"]
    list_filter = [("grade__categorie", admin.RelatedOnlyFieldListFilter), OuvertFilter]
    search_fields = ["grade__code", "grade__nom"]
    autocomplete_fields = ["grade"]
    list_select_related = ["grade", "grade__categorie"]
    fields = ["grade", "numero", "date_ouverture", "date_fermeture"]


@admin.register(Fonction)
class FonctionAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Job functions (fonctions D13). A rename closes the row and opens a successor."""

    list_display = [
        "code", "nom", "nature", "niveau_hierarchique", "date_ouverture", "date_fermeture"
    ]  # fmt: skip
    list_filter = ["nature", "niveau_hierarchique", OuvertFilter]
    search_fields = ["code", "nom"]
    fields = ["code", "nom", "nature", "niveau_hierarchique", "date_ouverture", "date_fermeture"]


@admin.register(TypeContrat)
class TypeContratAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Contract types (contract types D14). Changing a rule closes the type and opens a
    successor, so old contracts keep the rules they were signed under."""

    list_display = [
        "code", "nom", "duree_determinee", "periode_essai", "date_ouverture", "date_fermeture"
    ]  # fmt: skip
    list_filter = ["duree_determinee", "periode_essai", OuvertFilter]
    search_fields = ["code", "nom"]
    fields = [
        "code",
        "nom",
        "duree_determinee",
        "periode_essai",
        "date_ouverture",
        "date_fermeture",
    ]


class TypeDocumentForm(forms.ModelForm):
    """Checks that a confidential type names a group (document storage D13)."""

    class Meta:
        model = TypeDocument
        fields = [
            "code", "nom", "confidentiel", "groupes_autorises", "date_ouverture", "date_fermeture"
        ]  # fmt: skip

    def clean(self):
        cleaned = super().clean()
        errors = TypeDocument.check_groupes(
            cleaned.get("confidentiel", False), cleaned.get("groupes_autorises") or []
        )
        for field, messages in errors.items():
            for message in messages:
                self.add_error(field, message)
        return cleaned


@admin.register(TypeDocument)
class TypeDocumentAdmin(ClassificationAdmin):
    """Kinds of supporting document (document types D16), confidential or not
    (document storage D13)."""

    form = TypeDocumentForm
    list_display = ["code", "nom", "confidentiel", "date_ouverture", "date_fermeture"]
    list_filter = ["confidentiel", OuvertFilter]
    search_fields = ["code", "nom"]  # also used by the requirement's autocomplete
    fields = [
        "code", "nom", "confidentiel", "groupes_autorises", "date_ouverture", "date_fermeture"
    ]  # fmt: skip
    filter_horizontal = ["groupes_autorises"]

    def save_related(self, request, form, formsets, change):
        """The groups are saved after the row: audit what changed (document storage D16)."""
        from apps.audit import service

        obj = form.instance
        before = service.m2m_snapshot(obj, ["groupes_autorises"]) if change else {
            "groupes_autorises": set()
        }  # fmt: skip
        super().save_related(request, form, formsets, change)
        after = service.m2m_snapshot(obj, ["groupes_autorises"])
        service.record(
            obj,
            service.Action.MODIFICATION,
            service.m2m_changes(TypeDocument, before, after),
            module=obj.module,
            auteur=request_author(request),
        )


@admin.register(PieceRequise)
class PieceRequiseAdmin(ClassificationAdmin):
    """The documents each event kind requires (document types D16). The event and the
    type are read-only once saved: a new rule closes the row and opens another (D9)."""

    list_display = ["evenement", "type_document", "obligatoire", "date_ouverture",
                    "date_fermeture"]  # fmt: skip
    list_filter = ["evenement", "obligatoire", OuvertFilter]
    search_fields = ["type_document__code", "type_document__nom"]
    autocomplete_fields = ["type_document"]
    list_select_related = ["type_document"]
    fields = ["evenement", "type_document", "obligatoire", "date_ouverture", "date_fermeture"]


@admin.register(MotifSortie)
class MotifSortieAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Exit reasons (exit reasons D16). Changing a rule closes the reason and opens a
    successor, so an old exit keeps the reason it was recorded under (D8); the population
    flags are corrected in place (exit reasons 3.9, D3)."""

    list_display = ["code", "nom", "type_document", "retraite", "deces", "agents", "stagiaires",
                    "consultants", "date_ouverture", "date_fermeture"]  # fmt: skip
    list_filter = ["retraite", "deces", "agents", "stagiaires", "consultants", OuvertFilter]
    search_fields = ["code", "nom"]
    autocomplete_fields = ["type_document"]
    list_select_related = ["type_document"]
    fields = ["code", "nom", "type_document", "retraite", "deces", "agents", "stagiaires",
              "consultants", "date_ouverture", "date_fermeture"]  # fmt: skip


@admin.register(TypeSuspension)
class TypeSuspensionAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Suspension types (exit reasons D16)."""

    list_display = ["code", "nom", "evenement", "type_document", "compte_anciennete",
                    "duree_max_mois",
                    "renouvellements_max", "date_ouverture", "date_fermeture"]  # fmt: skip
    list_filter = ["evenement", "compte_anciennete", OuvertFilter]
    search_fields = ["code", "nom"]
    autocomplete_fields = ["type_document"]
    list_select_related = ["type_document"]
    fields = ["code", "nom", "evenement", "type_document", "compte_anciennete",
              "duree_max_mois", "renouvellements_max", "date_ouverture",
              "date_fermeture"]  # fmt: skip


@admin.register(TypeAbsence)
class TypeAbsenceAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Absence types (absence types D1 to D6)."""

    list_display = ["code", "nom", "nature", "effet_paie", "type_document", "duree_max",
                    "unite_duree", "compte_conge", "avec_validation", "compte_absenteisme",
                    "date_ouverture", "date_fermeture"]  # fmt: skip
    list_filter = ["nature", "effet_paie", "compte_conge", "avec_validation",
                   "compte_absenteisme", OuvertFilter]  # fmt: skip
    search_fields = ["code", "nom"]
    autocomplete_fields = ["type_document"]
    list_select_related = ["type_document"]
    fields = ["code", "nom", "nature", "effet_paie", "type_document", "duree_max", "unite_duree",
              "compte_conge", "avec_validation", "compte_absenteisme", "date_ouverture",
              "date_fermeture"]  # fmt: skip


@admin.register(TypeSanction)
class TypeSanctionAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Sanction types (sanctions and distinctions D1, D2)."""

    list_display = ["code", "nom", "type_document", "retenue", "datee", "date_ouverture",
                    "date_fermeture"]  # fmt: skip
    list_filter = ["retenue", "datee", OuvertFilter]
    search_fields = ["code", "nom"]
    autocomplete_fields = ["type_document"]
    list_select_related = ["type_document"]
    fields = ["code", "nom", "type_document", "retenue", "datee", "date_ouverture",
              "date_fermeture"]  # fmt: skip


@admin.register(TypeDistinction)
class TypeDistinctionAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Distinction types (sanctions and distinctions D1, D2)."""

    list_display = ["code", "nom", "type_document", "montant", "date_ouverture",
                    "date_fermeture"]  # fmt: skip
    list_filter = ["montant", OuvertFilter]
    search_fields = ["code", "nom"]
    autocomplete_fields = ["type_document"]
    list_select_related = ["type_document"]
    fields = ["code", "nom", "type_document", "montant", "date_ouverture", "date_fermeture"]


@admin.register(JourFerie)
class JourFerieAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Public holidays (annual leave D1), edited by the reference editors."""

    list_display = ["nom", "jour", "mois", "annee", "date_ouverture", "date_fermeture"]
    list_filter = [OuvertFilter]
    search_fields = ["nom"]
    fields = ["nom", "jour", "mois", "annee", "date_ouverture", "date_fermeture"]


@admin.register(MajorationHeures)
class MajorationHeuresAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Overtime rates (overtime D3), edited by the reference editors."""

    list_display = ["tranche", "taux", "date_ouverture", "date_fermeture"]
    list_filter = [OuvertFilter, "tranche"]
    fields = ["tranche", "taux", "date_ouverture", "date_fermeture"]


@admin.register(TypeStage)
class TypeStageAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Internship types (interns D3), edited by the reference editors."""

    list_display = ["code", "nom", "date_ouverture", "date_fermeture"]
    list_filter = [OuvertFilter]
    search_fields = ["code", "nom"]
    fields = ["code", "nom", "date_ouverture", "date_fermeture"]


@admin.register(Banque)
class BanqueAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Banks (banks D14), edited by Rémunération and the administrator. A renamed or
    merged bank is closed and a successor opened (D7)."""

    list_display = ["code", "nom", "swift", "date_ouverture", "date_fermeture"]
    list_filter = [OuvertFilter]
    search_fields = ["code", "nom", "swift"]
    fields = ["code", "nom", "swift", "date_ouverture", "date_fermeture"]


@admin.register(Parametre)
class ParametreAdmin(BaseModelAdmin, admin.ModelAdmin):
    """General parameters (general parameters D14). A new value closes the current row
    and opens another; the key is read-only once saved (D7)."""

    list_display = ["cle", "valeur", "unite", "date_ouverture", "date_fermeture"]
    list_filter = ["cle", OuvertFilter]
    fields = ["cle", "valeur", "date_ouverture", "date_fermeture"]

    @admin.display(description="unité")
    def unite(self, obj):
        return obj.unite

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        return [*fields, "cle"] if obj is not None else fields


@admin.register(TypeAlerte)
class TypeAlerteAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Alert types (alert engine D5): created by migrations, the code read-only."""

    list_display = ["nom", "code", "delais_jours", "actif"]
    list_filter = ["actif"]
    fields = ["code", "nom", "delais_jours", "actif", "groupes"]
    readonly_fields = ["code"]
    filter_horizontal = ["groupes"]

    def save_related(self, request, form, formsets, change):
        """The groups are saved after the row: audit what changed."""
        from apps.audit import service

        obj = form.instance
        before = service.m2m_snapshot(obj, ["groupes"])
        super().save_related(request, form, formsets, change)
        service.record(
            obj,
            service.Action.MODIFICATION,
            service.m2m_changes(TypeAlerte, before, service.m2m_snapshot(obj, ["groupes"])),
            module=obj.module,
            auteur=request_author(request),
        )
