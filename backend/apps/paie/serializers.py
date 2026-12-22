from django.utils import timezone
from rest_framework import serializers

from apps.core.models import BASE_FIELDS
from apps.core.serializers import BaseModelSerializer
from apps.referentiels.edition import ModelRulesSerializerMixin
from apps.validations.models import StatutOperation
from apps.validations.serializers import DecisionSerializer, nom_utilisateur

from .baremes import correction_refusee, version_au
from .models import Bareme, EtatPeriode, MontantGrade, PeriodePaie, RubriquePaie, TrancheIPR
from .periodes import blocage, blocage_demarrage, sans_releve


class MontantGradeSerializer(serializers.ModelSerializer):
    grade_code = serializers.CharField(source="grade.code", read_only=True)
    grade_nom = serializers.CharField(source="grade.nom", read_only=True)

    class Meta:
        model = MontantGrade
        fields = ["grade", "grade_code", "grade_nom", "montant"]


class TrancheIPRSerializer(serializers.ModelSerializer):
    class Meta:
        model = TrancheIPR
        fields = ["plafond", "taux"]


class BaremeSerializer(BaseModelSerializer):
    """A scale version with its lines (pay scales D10); the values its kind does not use are
    null or empty. `correction_refusee` says why it is no longer corrected, "" when it is; the
    view gives the last saved month (`paye`), without which it is not told."""

    rubrique_code = serializers.CharField(source="rubrique.code", read_only=True)
    montants = MontantGradeSerializer(many=True, read_only=True)
    tranches = TrancheIPRSerializer(many=True, read_only=True)
    correction_refusee = serializers.SerializerMethodField()

    class Meta:
        model = Bareme
        fields = [
            "id", "rubrique", "rubrique_code", "date_effet", "taux", "montant_enfant",
            "montant_epouse", "montants", "tranches", "correction_refusee", *BASE_FIELDS,
        ]  # fmt: skip

    def get_correction_refusee(self, bareme) -> str:
        return correction_refusee(bareme, self.context.get("paye"))


class RubriquePaieSerializer(ModelRulesSerializerMixin, BaseModelSerializer):
    """A pay item (pay items D10); role and base are "" when the mode needs none. It tells the
    kind of scale it takes and its version in force today (pay scales D2, D10)."""

    genre_bareme = serializers.CharField(read_only=True)
    bareme_en_vigueur = serializers.SerializerMethodField()

    class Meta:
        model = RubriquePaie
        fields = [
            "id", "code", "libelle", "libelle_en", "nature", "mode_calcul", "role", "base",
            "imposable", "cotisable", "ordre", "organisme", "date_ouverture", "date_fermeture",
            "genre_bareme", "bareme_en_vigueur", *BASE_FIELDS,
        ]  # fmt: skip

    def get_bareme_en_vigueur(self, rubrique):
        if not rubrique.pk or not rubrique.genre_bareme:
            return None
        version = version_au(rubrique, timezone.localdate())
        return BaremeSerializer(version).data if version else None


class PeriodePaieSerializer(BaseModelSerializer):
    """A month of pay, its state and its closing (pay period D2, D10). `blocage_demarrage` and
    `blocage_cloture` say why it cannot start or be submitted now, "" when it can; the view puts
    the month before each one and the months whose statement is validated in the context
    (`precedentes`, `transmis`). `chiffres` are the totals saved with the closing, None
    while there are none that count (payroll run D23)."""

    mois = serializers.SerializerMethodField()
    etat = serializers.CharField(read_only=True)
    etat_libelle = serializers.SerializerMethodField()
    demarree_par = serializers.SerializerMethodField()
    cloture = serializers.SerializerMethodField()
    cloturee_le = serializers.SerializerMethodField()
    blocage_demarrage = serializers.SerializerMethodField()
    blocage_cloture = serializers.SerializerMethodField()
    releve_manquant = serializers.SerializerMethodField()
    prime_scolarite = serializers.SerializerMethodField()
    chiffres = serializers.SerializerMethodField()
    en_double = serializers.SerializerMethodField()
    officiel_manquant = serializers.SerializerMethodField()

    class Meta:
        model = PeriodePaie
        fields = [
            "id", "mois", "etat", "etat_libelle", "demarree_le", "demarree_par", "cloture",
            "cloturee_le", "blocage_demarrage", "blocage_cloture", "releve_manquant",
            "prime_scolarite", "chiffres", "en_double", "officiel_manquant", *BASE_FIELDS,
        ]  # fmt: skip
        read_only_fields = fields

    def get_mois(self, periode) -> str:
        return periode.mois.strftime("%Y-%m")

    def get_etat_libelle(self, periode) -> str:
        return EtatPeriode(periode.etat).label

    def get_demarree_par(self, periode) -> str | None:
        # Starting is the only change a period takes, so its last author started it.
        return nom_utilisateur(periode.modifie_par) if periode.demarree_le else None

    def get_cloture(self, periode) -> dict | None:
        cloture = periode.cloture
        if cloture is None:
            return None
        operation = cloture.operation
        return {
            "statut": operation.statut,
            "statut_libelle": operation.get_statut_display(),
            "auteur": nom_utilisateur(operation.auteur),
            "date_soumission": operation.date_soumission,
        }

    def get_cloturee_le(self, periode):
        """The day of the decision that closed the month."""
        cloture = periode.cloture
        if cloture is None or cloture.operation.statut != StatutOperation.VALIDEE:
            return None
        return max(d.date_creation for d in cloture.operation.decisions.all())

    def get_blocage_demarrage(self, periode) -> str:
        return blocage_demarrage(periode, self.context["precedentes"].get(periode.pk))

    def get_blocage_cloture(self, periode) -> str:
        return blocage(periode) or sans_releve(periode, self.context["transmis"])

    def get_releve_manquant(self, periode) -> bool:
        """Whether the closing waits for the month's statement only (variable items D26)."""
        return not blocage(periode) and bool(sans_releve(periode, self.context["transmis"]))

    def get_prime_scolarite(self, periode) -> bool:
        """Whether the year's school bonus is paid with the month (family D13)."""
        return hasattr(periode, "scolarite")

    def get_en_double(self, periode) -> bool:
        """Whether the official payroll pays the month (parallel run D4)."""
        plage = self.context["double"]
        return plage is not None and periode.mois in plage

    def get_officiel_manquant(self, periode) -> bool:
        return self.get_en_double(periode) and periode.pk not in self.context["officielles"]

    def get_chiffres(self, periode) -> dict | None:
        cloture = periode.cloture
        if cloture is None or not cloture.fait_foi:
            return None
        return {
            "agents": cloture.nombre_agents,
            "total_brut": str(cloture.total_brut),
            "total_retenues": str(cloture.total_retenues),
            "net": str(cloture.net),
        }


class PeriodePaieDetailSerializer(PeriodePaieSerializer):
    """With every decision of the circuit, the rejected submissions' included (D6, D10)."""

    decisions = serializers.SerializerMethodField()

    class Meta(PeriodePaieSerializer.Meta):
        fields = [*PeriodePaieSerializer.Meta.fields, "decisions"]
        read_only_fields = fields

    def get_decisions(self, periode) -> list[dict]:
        decisions = [d for c in periode.clotures.all() for d in c.operation.decisions.all()]
        decisions.sort(key=lambda d: (d.date_creation, d.pk))
        return DecisionSerializer(decisions, many=True).data
