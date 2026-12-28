from django import forms
from django.contrib import admin

from apps.core.admin import BaseModelAdmin
from apps.core.mixins import request_author

from .models import (
    Absence,
    Affectation,
    AffiliationCNSS,
    Agent,
    Classement,
    CompteBancaire,
    Conjoint,
    Contrat,
    Coordonnees,
    Distinction,
    Document,
    Enfant,
    FinDependance,
    HeuresSup,
    ImportDossiers,
    Interim,
    PieceJointe,
    Reprise,
    Sanction,
    SoldeConge,
    Sortie,
    Suspension,
)
from .validation import ajuster_type, ouvrir_operation


class CoordonneesInline(admin.StackedInline):
    """An agent's contact details, on the agent page (contact details D16).

    One row at most, never deleted (D13). Its author is stamped by
    AgentAdmin.save_formset, so the audit log names the editor.
    """

    model = Coordonnees
    max_num = 1
    can_delete = False
    fieldsets = [
        ("Adresse", {"fields": ["adresse", "commune", "ville"]}),
        ("Téléphones et courriel", {"fields": ["telephone", "telephone_secondaire", "courriel"]}),
        (
            "Personne à contacter en cas d'urgence",
            {"fields": ["urgence_nom", "urgence_lien", "urgence_telephone"]},
        ),
    ]


class FinColumn:
    """The end of the dependant's status, read-only (end of dependant status D1)."""

    @admin.display(description="fin de qualité")
    def fin(self, row):
        fin = getattr(row, "fin", None) if row.pk else None
        if fin is None:
            return "—"
        return f"{fin.get_motif_display()} le {fin.date_fin:%d/%m/%Y}"


class ValidationColumn:
    """The status of the row's operation, read-only (validation workflow D12, D16)."""

    @admin.display(description="validation")
    def validation(self, row):
        if row.pk is None:
            return "—"
        if row.operation_id is None:
            return "Validée (avant le circuit)"
        return row.operation.get_statut_display()


class ConjointInline(FinColumn, ValidationColumn, admin.StackedInline):
    """An agent's wife, on the agent page (wife D1). Never deleted; a new wife opens
    her Mariage operation (wife D7)."""

    model = Conjoint
    extra = 0
    can_delete = False
    fields = ["nom", "postnom", "prenom", "date_naissance", "lieu_naissance", "date_mariage",
              "validation", "fin"]  # fmt: skip
    readonly_fields = ["validation", "fin"]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("agent", "operation", "fin")


class EnfantInline(FinColumn, ValidationColumn, admin.TabularInline):
    """An agent's children, on the agent page (children D1). Never deleted; a new
    child opens its Naissance operation (children D8)."""

    model = Enfant
    extra = 0
    can_delete = False
    fields = ["nom", "postnom", "prenom", "sexe", "date_naissance", "lieu_naissance",
              "validation", "fin"]  # fmt: skip
    readonly_fields = ["validation", "fin"]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("agent", "operation", "fin")


class ContratInline(ValidationColumn, admin.TabularInline):
    """An agent's successive contracts, in date order, on the agent page (contract D17).

    Never deleted (D14); one empty row to add the next contract. Authors are
    stamped by AgentAdmin.save_formset.
    """

    model = Contrat
    extra = 1
    can_delete = False
    fields = [*["type_contrat", "date_debut", "date_fin", "fin_periode_essai"], "validation"]
    readonly_fields = ["validation"]
    ordering = ["date_debut"]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("type_contrat", "agent", "operation")


class AffectationForm(forms.ModelForm):
    """A new assignment entered here goes through the workflow, so a transfer follows
    its rules (transfers D2 to D9)."""

    class Meta:
        model = Affectation
        fields = ["date_effet", "unite", "fonction", "reference_decision", "date_decision"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk is None:
            self.instance.circuit = True


class AffectationInline(ValidationColumn, admin.TabularInline):
    """An agent's assignments, in date order, on the agent page (position history D18).

    Never deleted (D15); one empty row to add the next one. Authors are stamped
    by AgentAdmin.save_formset. The decision of a transfer is entered with it
    (transfers D1).
    """

    model = Affectation
    form = AffectationForm
    extra = 1
    can_delete = False
    fields = ["date_effet", "unite", "fonction", "reference_decision", "date_decision",
              "validation"]  # fmt: skip
    readonly_fields = ["validation"]
    ordering = ["date_effet"]

    def get_queryset(self, request):
        return (
            super().get_queryset(request).select_related("unite", "fonction", "agent", "operation")
        )


class ClassementForm(forms.ModelForm):
    """A new classification entered here goes through the workflow, so a promotion or
    an advancement follows its rules (promotions D3 to D7)."""

    class Meta:
        model = Classement
        fields = ["date_effet", "echelon", "reference_decision", "date_decision"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk is None:
            self.instance.circuit = True


class ClassementInline(ValidationColumn, admin.TabularInline):
    """An agent's classifications, in date order, on the agent page (position history
    D18). The échelon names its grade; never deleted (D15). The decision of a
    promotion or an advancement is entered with it (promotions D1)."""

    model = Classement
    form = ClassementForm
    extra = 1
    can_delete = False
    fields = ["date_effet", "echelon", "reference_decision", "date_decision", "validation"]
    readonly_fields = ["validation"]
    ordering = ["date_effet"]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("echelon__grade", "agent", "operation")

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "echelon":
            kwargs["queryset"] = db_field.remote_field.model.objects.select_related("grade")
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class InterimForm(forms.ModelForm):
    """A new interim entered here goes through the workflow, so its decision is
    required (interims D7)."""

    class Meta:
        model = Interim
        fields = ["unite", "fonction", "date_debut", "date_fin", "reference_decision",
                  "date_decision"]  # fmt: skip

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk is None:
            self.instance.circuit = True


class InterimInline(ValidationColumn, admin.TabularInline):
    """The interims an agent holds, on the agent page (interims D1). The replaced
    holder is computed (D3); never deleted; a new one opens its Intérim operation."""

    model = Interim
    fk_name = "agent"
    form = InterimForm
    extra = 0
    can_delete = False
    fields = ["unite", "fonction", "date_debut", "date_fin", "titulaire_remplace",
              "reference_decision", "date_decision", "validation"]  # fmt: skip
    readonly_fields = ["titulaire_remplace", "validation"]
    ordering = ["date_debut"]

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related("unite", "fonction", "agent", "titulaire_remplace", "operation")
        )


class SuspensionForm(forms.ModelForm):
    """A new suspension entered here goes through the workflow (suspensions D5)."""

    class Meta:
        model = Suspension
        fields = ["type_suspension", "date_debut", "date_fin", "renouvelle",
                  "reference_decision", "date_decision"]  # fmt: skip

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk is None:
            self.instance.circuit = True


class SuspensionInline(ValidationColumn, admin.TabularInline):
    """An agent's suspensions and renewals, on the agent page (suspensions D1). Never
    deleted; a new one opens the operation of its type's kind."""

    model = Suspension
    fk_name = "agent"
    form = SuspensionForm
    extra = 0
    can_delete = False
    fields = ["type_suspension", "date_debut", "date_fin", "renouvelle", "reference_decision",
              "date_decision", "validation"]  # fmt: skip
    readonly_fields = ["validation"]
    ordering = ["date_debut"]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("type_suspension", "agent", "operation")


class RepriseForm(forms.ModelForm):
    class Meta:
        model = Reprise
        fields = ["suspension", "date_reprise", "reference_decision", "date_decision"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk is None:
            self.instance.circuit = True


class RepriseInline(ValidationColumn, admin.TabularInline):
    """An agent's reprises de service (suspensions D1, D8)."""

    model = Reprise
    fk_name = "agent"
    form = RepriseForm
    extra = 0
    can_delete = False
    fields = ["suspension", "date_reprise", "reference_decision", "date_decision", "validation"]
    readonly_fields = ["validation"]
    ordering = ["date_reprise"]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("suspension", "agent", "operation")


class SortieForm(forms.ModelForm):
    class Meta:
        model = Sortie
        fields = ["motif", "date_sortie", "reference_decision", "date_decision"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk is None:
            self.instance.circuit = True


class SortieInline(ValidationColumn, admin.StackedInline):
    """The agent's exit (exit D1): one at most, never deleted; a new one opens its operation."""

    model = Sortie
    form = SortieForm
    max_num = 1
    extra = 0
    can_delete = False
    fields = ["motif", "date_sortie", "reference_decision", "date_decision", "validation"]
    readonly_fields = ["validation"]


class SanctionForm(forms.ModelForm):
    class Meta:
        model = Sanction
        fields = ["type", "date_effet", "motif", "taux_retenue", "mois_retenue", "date_fin",
                  "reference_decision", "date_decision"]  # fmt: skip

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk is None:
            self.instance.circuit = True


class SanctionInline(ValidationColumn, admin.StackedInline):
    """The agent's sanctions (sanctions and distinctions D4): never deleted; a new one opens
    its operation."""

    model = Sanction
    form = SanctionForm
    extra = 0
    can_delete = False
    fields = [*SanctionForm.Meta.fields, "validation"]
    readonly_fields = ["validation"]


class DistinctionForm(forms.ModelForm):
    class Meta:
        model = Distinction
        fields = ["type", "date_effet", "motif", "montant", "reference_decision", "date_decision"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk is None:
            self.instance.circuit = True


class DistinctionInline(ValidationColumn, admin.StackedInline):
    """The agent's distinctions (D5): never deleted; a new one opens its operation."""

    model = Distinction
    form = DistinctionForm
    extra = 0
    can_delete = False
    fields = [*DistinctionForm.Meta.fields, "validation"]
    readonly_fields = ["validation"]


@admin.register(Agent)
class AgentAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Agents in Django admin until the creation form of phase 2.9 (agent identity D16).

    The matricule is read-only once saved (D9); an agent is never deleted (D10),
    not even by a superuser. Contact details, contracts, assignments and
    classifications are edited inline (contact details D16, contract D17,
    position history D18).
    """

    inlines = [
        CoordonneesInline, ContratInline, AffectationInline, ClassementInline, InterimInline,
        SuspensionInline, RepriseInline, SortieInline, SanctionInline, DistinctionInline,
        ConjointInline, EnfantInline,
    ]  # fmt: skip
    list_display = ["matricule", "nom", "postnom", "prenom", "sexe", "date_naissance"]
    list_filter = ["sexe"]
    search_fields = ["matricule", "nom", "postnom", "prenom"]
    fields = [
        "matricule",
        "nom",
        "postnom",
        "prenom",
        "sexe",
        "date_naissance",
        "lieu_naissance",
        "nationalite",
    ]

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        return [*fields, "matricule"] if obj is not None else fields

    def has_delete_permission(self, request, obj=None):
        return False

    def save_formset(self, request, form, formset, change):
        author = request_author(request)
        for row in formset.save(commit=False):
            nouveau = row.pk is None
            if nouveau:
                row.cree_par = author
            row.modifie_par = author
            row.save()
            # Validation workflow D13: a new event opens its operation, in brouillon.
            if nouveau and isinstance(
                row,
                (
                    Contrat,
                    Affectation,
                    Classement,
                    Conjoint,
                    Enfant,
                    Interim,
                    Suspension,
                    Reprise,
                    Sortie,
                    Sanction,
                    Distinction,
                ),
            ):
                ouvrir_operation(row, author)
            elif isinstance(row, Classement):
                ajuster_type(row, author)  # promotions D8
        formset.save_m2m()


@admin.register(Coordonnees)
class CoordonneesAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Contact details on their own page, for the Direction RH, the only profile that
    reads and corrects them (stakeholders, 2026-11-26, Q35).

    The Direction RH cannot change agents, so it does not edit the agent page's
    inline; Gestion de carrière still enters them there, or at hiring, without reading
    them back. The agent is picked by autocomplete and fixed once saved; never deleted
    (contact details D13).
    """

    list_display = ["matricule", "agent", "ville", "telephone", "courriel"]
    list_select_related = ["agent"]
    search_fields = ["agent__matricule", "agent__nom", "agent__postnom", "agent__prenom"]
    autocomplete_fields = ["agent"]
    fieldsets = [
        (None, {"fields": ["agent"]}),
        *CoordonneesInline.fieldsets,
    ]
    ordering = ["agent__matricule"]

    @admin.display(description="matricule", ordering="agent__matricule")
    def matricule(self, obj):
        return obj.agent.matricule

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        return ["agent", *fields] if obj is not None else fields

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(CompteBancaire)
class CompteBancaireAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Bank accounts, to read only: they are entered in « Paie › Comptes bancaires », through the
    circuit (bank account D17, bank transfer D6)."""

    list_display = ["matricule", "agent", "banque", "numero", "date_effet", "statut"]
    list_filter = ["banque"]
    list_select_related = ["agent", "banque", "operation"]
    search_fields = ["agent__matricule", "agent__nom", "agent__postnom", "agent__prenom", "numero"]
    fields = ["agent", "banque", "numero", "date_effet"]
    ordering = ["agent__matricule", "date_effet"]

    @admin.display(description="matricule", ordering="agent__matricule")
    def matricule(self, obj):
        return obj.agent.matricule

    @admin.display(description="statut")
    def statut(self, obj):
        if obj.retire:
            return "Retiré"
        return obj.operation.get_statut_display() if obj.operation_id else "Validée"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AffiliationCNSS)
class AffiliationCNSSAdmin(BaseModelAdmin, admin.ModelAdmin):
    """CNSS numbers, for Rémunération, on their own page as the bank accounts (deductions D2).
    The agent is fixed once saved; a number is never deleted."""

    list_display = ["matricule", "agent", "numero", "date_affiliation"]
    list_select_related = ["agent"]
    search_fields = ["agent__matricule", "agent__nom", "agent__postnom", "agent__prenom", "numero"]
    autocomplete_fields = ["agent"]
    fields = ["agent", "numero", "date_affiliation"]
    ordering = ["agent__matricule"]

    @admin.display(description="matricule", ordering="agent__matricule")
    def matricule(self, obj):
        return obj.agent.matricule

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        return ["agent", *fields] if obj is not None else fields

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Document)
class DocumentAdmin(BaseModelAdmin, admin.ModelAdmin):
    """The scanned documents, read-only (document storage D15).

    Uploads go through the API, where every check runs (format, size,
    duplicates); the admin only lists them. Confidential documents are hidden
    from those outside their type's groups (D14). Nothing is deleted (D17).
    """

    list_display = ["matricule", "agent", "type_document", "nom_original", "date_creation",
                    "retire"]  # fmt: skip
    list_filter = ["retire", "type_document"]
    list_select_related = ["agent", "type_document"]
    search_fields = [
        "agent__matricule", "agent__nom", "agent__postnom", "agent__prenom", "nom_original"
    ]  # fmt: skip
    fields = [
        "agent", "type_document", "nom_original", "type_mime", "taille", "date_document",
        "retire", "motif_retrait", "date_retrait", "retire_par",
    ]  # fmt: skip
    ordering = ["agent__matricule", "-date_creation"]

    @admin.display(description="matricule", ordering="agent__matricule")
    def matricule(self, obj):
        return obj.agent.matricule

    def get_queryset(self, request):
        return super().get_queryset(request).lisibles_par(request.user)

    def get_readonly_fields(self, request, obj=None):
        return [*self.fields, *super().get_readonly_fields(request, obj)]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PieceJointe)
class PieceJointeAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Documents attached to events, read-only (documents on events D20).

    Links are made and removed through the API, where every rule runs. Links to a
    confidential document are hidden from those outside its type's groups (D18).
    """

    list_display = ["matricule", "document", "evenement", "date_creation", "date_retrait"]
    list_filter = [("date_retrait", admin.EmptyFieldListFilter), "content_type"]
    list_select_related = ["document__agent", "document__type_document", "content_type"]
    search_fields = ["document__agent__matricule", "document__agent__nom",
                     "document__nom_original"]  # fmt: skip
    fields = ["document", "content_type", "objet_id", "date_retrait", "retire_par"]
    ordering = ["-date_creation"]

    @admin.display(description="matricule", ordering="document__agent__matricule")
    def matricule(self, obj):
        return obj.document.agent.matricule

    @admin.display(description="événement")
    def evenement(self, obj):
        return obj.evenement_objet

    def get_queryset(self, request):
        lisibles = Document.objects.lisibles_par(request.user).values("pk")
        return super().get_queryset(request).filter(document__in=lisibles)

    def get_readonly_fields(self, request, obj=None):
        return [*self.fields, *super().get_readonly_fields(request, obj)]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(HeuresSup)
class HeuresSupAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Overtime, read-only: entered, corrected and cancelled in the app (overtime D10)."""

    list_display = ["agent", "date", "heure_debut", "heure_fin", "autorise_par"]
    list_select_related = ["agent"]
    search_fields = ["agent__matricule", "agent__nom", "agent__postnom", "agent__prenom"]
    fields = ["agent", "date", "heure_debut", "heure_fin", "travail", "date_autorisation",
              "autorise_par", "document", "operation", "date_annulation", "motif_annulation",
              "annule_par"]  # fmt: skip

    def get_readonly_fields(self, request, obj=None):
        return [*self.fields, *super().get_readonly_fields(request, obj)]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Absence)
class AbsenceAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Absences, read-only (absences D1): entered, submitted, cancelled and shortened in the
    app, where every rule runs."""

    list_display = ["agent", "type", "date_debut", "date_fin", "date_fin_reelle", "statut"]
    list_filter = ["type"]
    list_select_related = ["agent", "type", "operation"]
    search_fields = ["agent__matricule", "agent__nom", "agent__postnom", "agent__prenom"]
    fields = ["agent", "type", "date_debut", "date_fin", "motif", "operation", "date_fin_reelle",
              "date_annulation", "motif_annulation", "annule_par"]  # fmt: skip
    ordering = ["-date_debut", "-pk"]

    @admin.display(description="statut")
    def statut(self, obj):
        from .models import StatutAbsence

        return StatutAbsence(obj.statut).label

    def get_readonly_fields(self, request, obj=None):
        return [*self.fields, *super().get_readonly_fields(request, obj)]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Conjoint)
class ConjointAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Wives (wife D1): read and corrected here; added on the agent page or in the app."""

    list_display = ["nom", "postnom", "prenom", "agent", "date_mariage"]
    search_fields = ["nom", "postnom", "prenom", "agent__matricule", "agent__nom"]
    list_select_related = ["agent"]
    autocomplete_fields = ["agent"]
    fields = ["agent", "nom", "postnom", "prenom", "date_naissance", "lieu_naissance",
              "date_mariage"]  # fmt: skip

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        return [*fields, "agent"] if obj is not None else fields

    def has_add_permission(self, request):
        return False  # added on the agent page, which opens its operation

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Enfant)
class EnfantAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Children (children D1): read and corrected here; added on the agent page or in
    the app, which open their operation."""

    list_display = ["nom", "postnom", "prenom", "sexe", "date_naissance", "agent"]
    search_fields = ["nom", "postnom", "prenom", "agent__matricule", "agent__nom"]
    list_select_related = ["agent"]
    autocomplete_fields = ["agent"]
    fields = ["agent", "nom", "postnom", "prenom", "sexe", "date_naissance", "lieu_naissance"]

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        return [*fields, "agent"] if obj is not None else fields

    def has_add_permission(self, request):
        return False  # added on the agent page, which opens its operation

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(FinDependance)
class FinDependanceAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Ends of dependant status (end of dependant status D1): read and corrected here;
    recorded in the app, which opens their operation."""

    list_display = ["__str__", "agent", "motif", "date_fin"]
    search_fields = ["agent__matricule", "agent__nom", "conjoint__nom", "enfant__nom"]
    list_select_related = ["agent", "conjoint__agent", "enfant__agent"]
    fields = ["agent", "conjoint", "enfant", "motif", "date_fin"]
    readonly_fields = ["agent", "conjoint", "enfant"]

    def has_add_permission(self, request):
        return False  # recorded in the app, which opens its operation

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ImportDossiers)
class ImportDossiersAdmin(BaseModelAdmin, admin.ModelAdmin):
    """The imports of existing files (data import D14): read only."""

    list_display = ["nom_fichier", "cree_par", "date_creation", "comptes"]
    list_select_related = ["cree_par"]
    readonly_fields = ["nom_fichier", "empreinte", "comptes", "cree_par", "date_creation"]
    fields = readonly_fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SoldeConge)
class SoldeCongeAdmin(BaseModelAdmin, admin.ModelAdmin):
    """Opening leave balances, read-only (annual leave D10): recorded and submitted in the
    app, where every rule runs."""

    list_display = ["agent", "annee", "jours", "operation"]
    list_select_related = ["agent", "operation"]
    search_fields = ["agent__matricule", "agent__nom", "agent__postnom", "agent__prenom"]
    fields = ["agent", "annee", "jours", "motif", "operation"]

    def get_readonly_fields(self, request, obj=None):
        return [*self.fields, *super().get_readonly_fields(request, obj)]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
