"""The agent record (roadmap milestone 2).

Agent identity: specs/2026-11-21-agent-identity.
Contact details: specs/2026-11-21-contact-details.
Contracts: specs/2026-11-21-contract.
Assignments and classifications: specs/2026-11-21-position-history.
Bank accounts: specs/2026-11-21-bank-account.
Documents: specs/2026-11-22-document-storage.
Documents on events: specs/2026-11-22-documents-on-events.

Rules that only read the row itself are database constraints; rules that read
other rows or today's date live in check_rules(), called by clean() and save().
The matricule is fixed and an agent is never deleted: two PostgreSQL triggers
(migration 0002) refuse it even outside Django.
"""

import re
import uuid
from datetime import date, datetime, timedelta

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey, GenericRelation
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import RangeOperators
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Case, Exists, F, Min, OuterRef, Q, Subquery, Value, When
from django.db.models.functions import Upper
from django.utils import timezone

from apps.audit.models import COORDONNEES
from apps.core.models import NO_DELETE, BaseModel, BaseQuerySet
from apps.core.storage import get_document_storage
from apps.referentiels.models import DateRange, fr
from apps.validations.models import EN_COURS, MODIFIABLES, Operation, StatutOperation

MATRICULE_PATTERN = r"^[A-Z0-9/.-]{1,20}$"
MATRICULE_HELP = "Lettres, chiffres, « / », « - » et « . », 20 caractères au plus."
MATRICULE_TAKEN = "Ce matricule est déjà attribué à un autre agent."
MATRICULE_FIXED = "Le matricule ne peut pas être modifié."
NEVER_DELETED = "Un agent n'est jamais supprimé : son matricule ne doit pas être réutilisé."
BIRTH_FUTURE = "La date de naissance ne peut pas être dans le futur."
EARLIEST_BIRTH = date(1900, 1, 1)


class StatutAgent(models.TextChoices):
    """An agent's status at a date, computed from their contracts, never stored (agent
    list D1, D2). Milestone 3 adds Détaché, En disponibilité and Sorti, which take
    precedence over En activité. The frontend mirrors this list."""

    ACTIF = "actif", "En activité"
    A_VENIR = "a_venir", "À venir"
    INACTIF = "inactif", "Sans contrat en cours"
    # Validation workflow D15: contracts entered, none validated yet.
    EN_VALIDATION = "en_validation", "Engagement à valider"
    SANS_CONTRAT = "sans_contrat", "Sans contrat"
    # Suspensions D14: a validated suspension in progress takes precedence.
    DETACHE = "detache", "Détaché"
    EN_DISPONIBILITE = "en_disponibilite", "En disponibilité"
    # Exit D8: from the day after a validated exit, ahead of every other status.
    SORTI = "sorti", "Sorti"


# Suspensions D14: the status of each kind of suspension.
STATUT_SUSPENSION = {"disponibilite": "en_disponibilite", "detachement": "detache"}


# Validation workflow D12, D14: a contract, assignment or classification is in force
# only once its operation is validated; rows saved before the workflow have none.
VALIDEE = Q(operation__isnull=True) | Q(operation__statut=StatutOperation.VALIDEE)
EN_VALIDATION_MSG = "Cette saisie est en cours de validation : elle ne peut pas être modifiée."


def validee(row) -> bool:
    """Whether a row counts (D14); reads its operation, select it with the row."""
    return row.operation_id is None or row.operation.statut == StatutOperation.VALIDEE


def fin_de(dependant) -> "FinDependance | None":
    """A dependant's end, recorded whatever its status, or None (select `fin`)."""
    try:
        return dependant.fin
    except models.ObjectDoesNotExist:
        return None


def fin_au(dependant, jour: date) -> bool:
    """Whether a dependant has a validated end on or before a day (end of status D8)."""
    fin = fin_de(dependant)
    return fin is not None and validee(fin) and fin.date_fin <= jour


APRES_SORTIE = (
    "L'agent quitte le service le {jour} ({motif}) : rien ne peut être saisi après cette date."
)


def check_apres_sortie(row, jour, champ: str, errors: dict[str, list[str]]) -> None:
    """Nothing is entered after the agent's exit, validated or pending, not rejected
    (exit D7)."""
    if not (jour and getattr(row, "agent_id", None)):
        return
    sortie = (
        Sortie.objects.filter(agent_id=row.agent_id)
        .exclude(operation__statut=StatutOperation.REJETEE)
        .select_related("motif")
        .first()
    )
    if sortie is not None and jour > sortie.date_sortie:
        errors.setdefault(champ, []).append(
            APRES_SORTIE.format(jour=fr(sortie.date_sortie), motif=sortie.motif.nom.lower())
        )


def check_operation_libre(row, errors: dict[str, list[str]]) -> None:
    """The rows of a submitted operation are frozen, in the admin too (D16)."""
    if row.pk is None:
        return
    old = type(row)._base_manager.filter(pk=row.pk).select_related("operation").first()
    if old is not None and old.operation_id and old.operation.statut in EN_COURS:
        errors.setdefault("__all__", []).append(EN_VALIDATION_MSG)


class AgentQuerySet(BaseQuerySet):
    def with_suspension(self, jour: date) -> "AgentQuerySet":
        """Annotate `genre_suspension`, the kind of the suspension the agent is in on a day,
        or None: the latest validated period started on or before it, unless a validated
        reprise of it falls on or before it (suspensions D13). Agent.suspension_au() reads
        the same rule."""
        derniere = Suspension.objects.filter(VALIDEE, agent=OuterRef("pk"), date_debut__lte=jour)
        reprise = Reprise.objects.filter(VALIDEE, suspension=OuterRef("pk"), date_reprise__lte=jour)
        genre = (
            derniere.annotate(finie=Exists(reprise))
            .annotate(
                genre=Case(
                    When(finie=True, then=Value(None)),
                    default=F("type_suspension__evenement"),
                    output_field=models.CharField(),
                )
            )
            .order_by("-date_debut")
            .values("genre")[:1]
        )
        return self.annotate(genre_suspension=Subquery(genre, output_field=models.CharField()))

    def suspendus(self, jour: date) -> "AgentQuerySet":
        """The agents suspended on a day (suspensions D15, D16)."""
        return self.with_suspension(jour).filter(genre_suspension__isnull=False)

    def sortis(self, jour: date) -> "AgentQuerySet":
        """The agents out of service on a day: a validated exit before it (exit D8)."""
        return self.filter(
            Exists(Sortie.objects.filter(VALIDEE, agent=OuterRef("pk"), date_sortie__lt=jour))
        )

    def hors_service(self, jour: date) -> "AgentQuerySet":
        """Suspended or exited on a day: neither validates nor holds a post (suspensions
        D15, D16; exit D9)."""
        return self.filter(
            Q(pk__in=self.model.objects.suspendus(jour).values("pk"))
            | Q(pk__in=self.model.objects.sortis(jour).values("pk"))
        )

    def with_statut(self, jour: date) -> "AgentQuerySet":
        """Annotate `statut` on a day, in SQL, so the list can filter on it (agent list D3).

        Agent.statut_au() gives the same answer from prefetched contracts. Only
        validated contracts count (validation D14, D15).
        """
        tous = Contrat.objects.filter(agent=OuterRef("pk"))
        contrats = tous.filter(VALIDEE)
        en_cours = contrats.filter(date_debut__lte=jour).filter(
            Q(date_fin__isnull=True) | Q(date_fin__gte=jour)
        )
        sortie = Sortie.objects.filter(VALIDEE, agent=OuterRef("pk"), date_sortie__lt=jour)
        return self.with_suspension(jour).annotate(
            statut=Case(
                When(Exists(sortie), then=Value(StatutAgent.SORTI)),
                When(genre_suspension="disponibilite", then=Value(StatutAgent.EN_DISPONIBILITE)),
                When(genre_suspension="detachement", then=Value(StatutAgent.DETACHE)),
                When(Exists(en_cours), then=Value(StatutAgent.ACTIF)),
                When(
                    Exists(contrats.filter(date_debut__lte=jour)), then=Value(StatutAgent.INACTIF)
                ),
                When(Exists(contrats.filter(date_debut__gt=jour)), then=Value(StatutAgent.A_VENIR)),
                When(Exists(tous), then=Value(StatutAgent.EN_VALIDATION)),
                default=Value(StatutAgent.SANS_CONTRAT),
                output_field=models.CharField(),
            )
        )


class Agent(BaseModel):
    """One ARPTC agent, identified by a matricule unique and never reused
    (agent identity D2, D7 to D10, SOC-01).

    The matricule is typed by HR, stored trimmed and in capitals, and cannot
    change; an agent is never deleted, so a matricule is never freed.
    """

    module = "agents"

    class Sexe(models.TextChoices):
        MASCULIN = "M", "Masculin"
        FEMININ = "F", "Féminin"

    matricule = models.CharField("matricule", max_length=20, help_text=MATRICULE_HELP)
    nom = models.CharField("nom", max_length=100)
    postnom = models.CharField("postnom", max_length=100, blank=True)
    prenom = models.CharField("prénom", max_length=100, blank=True)
    sexe = models.CharField("sexe", max_length=1, choices=Sexe.choices)
    date_naissance = models.DateField("date de naissance")
    lieu_naissance = models.CharField("lieu de naissance", max_length=150)
    nationalite = models.CharField("nationalité", max_length=100, default="Congolaise")

    objects = AgentQuerySet.as_manager()

    class Meta:
        verbose_name = "agent"
        verbose_name_plural = "agents"
        ordering = ["nom", "postnom", "prenom", "matricule"]  # D6
        default_permissions = NO_DELETE
        constraints = [
            models.UniqueConstraint(
                Upper("matricule"),
                name="agent_matricule_unique",
                violation_error_message=MATRICULE_TAKEN,
            ),
            models.CheckConstraint(
                condition=Q(matricule__regex=MATRICULE_PATTERN),
                name="agent_matricule_valide",
                violation_error_message=MATRICULE_HELP,
            ),
            models.CheckConstraint(
                condition=Q(nom__regex=r"\S"),
                name="agent_nom_renseigne",
                violation_error_message="Le nom est obligatoire.",
            ),
            models.CheckConstraint(
                condition=Q(sexe__in=["M", "F"]),
                name="agent_sexe_valide",
                violation_error_message="Sexe inconnu.",
            ),
            models.CheckConstraint(
                condition=Q(date_naissance__gte=EARLIEST_BIRTH),
                name="agent_naissance_apres_1900",
                violation_error_message="La date de naissance doit être après 1900.",
            ),
        ]

    def __str__(self):
        noms = " ".join(part for part in (self.nom, self.postnom, self.prenom) if part)
        return f"{self.matricule} — {noms}"

    def _prefetched(self, name: str):
        """The rows of a relation prefetched with the agent, or None when not prefetched."""
        return getattr(self, "_prefetched_objects_cache", {}).get(name)

    def validees(self, name: str) -> list:
        """The validated rows of a relation (validation D14): from the prefetched rows
        when present (prefetch them with their operation), else from the database."""
        if self.pk is None:
            return []
        prefetched = self._prefetched(name)
        if prefetched is not None:
            return [row for row in prefetched if validee(row)]
        return list(getattr(self, name).filter(VALIDEE))

    @property
    def date_engagement(self) -> date | None:
        """The start of the agent's first validated contract, never stored (contract D10,
        validation D14)."""
        if self.pk is None:
            return None
        if self._prefetched("contrats") is not None:
            return min((c.date_debut for c in self.validees("contrats")), default=None)
        return self.contrats.filter(VALIDEE).aggregate(debut=Min("date_debut"))["debut"]

    def contrat_au(self, jour: date) -> "Contrat | None":
        """The validated contract in force on a day, or None (contract D11)."""
        if self.pk is None:
            return None
        if self._prefetched("contrats") is not None:
            return next((c for c in self.validees("contrats") if c.en_vigueur(jour)), None)
        return (
            self.contrats.filter(VALIDEE)
            .filter(date_debut__lte=jour)
            .filter(Q(date_fin__isnull=True) | Q(date_fin__gte=jour))
            .first()
        )

    def _au(self, name: str, jour: date, validees: bool = True):
        """The row of a start-dated history in force on a day: the latest one dated on
        or before it (position history D2, D12), among validated rows unless
        `validees` is False (validation D14)."""
        if self.pk is None:
            return None
        if self._prefetched(name) is not None:
            rows = self.validees(name) if validees else self._prefetched(name)
            dated = [row for row in rows if row.date_effet <= jour]
            return max(dated, key=lambda row: row.date_effet, default=None)
        rows = getattr(self, name).all()
        if validees:
            rows = rows.filter(VALIDEE)
        return rows.filter(date_effet__lte=jour).order_by("-date_effet").first()

    def statut_au(self, jour: date) -> str:
        """The agent's status on a day (agent list D1, validation D15), from prefetched
        contracts when present; the same rule as AgentQuerySet.with_statut()."""
        prefetched = self._prefetched("contrats")
        if prefetched is not None:
            tous = list(prefetched)
        else:
            tous = list(self.contrats.select_related("operation"))
        contrats = [c for c in tous if validee(c)]
        if self.sortie_au(jour) is not None:
            return StatutAgent.SORTI
        suspension = self.suspension_au(jour)
        if suspension is not None and contrats:
            return STATUT_SUSPENSION[suspension.type_suspension.evenement]
        if any(c.en_vigueur(jour) for c in contrats):
            return StatutAgent.ACTIF
        if any(c.date_debut <= jour for c in contrats):
            return StatutAgent.INACTIF
        if contrats:
            return StatutAgent.A_VENIR
        if tous:
            return StatutAgent.EN_VALIDATION
        return StatutAgent.SANS_CONTRAT

    def conjoint_a_charge(self, jour: date) -> "Conjoint | None":
        """The wife who is a dependant on a day: validated, without a validated end on
        or before it, married on or before it (end of dependant status D8; wife D7)."""
        return next(
            (
                c
                for c in self.validees("conjoints")
                if c.date_mariage <= jour and not fin_au(c, jour)
            ),
            None,
        )

    def enfants_a_charge(self, jour: date, lire_limite=None) -> list["Enfant"]:
        """The children who are dependants on a day, oldest first: validated, without a
        validated end on or before it, born on or before it, under the age limit read on
        that day (D8, D9). lire_limite: gives the limit of a day to a caller with many
        agents, who reads it once."""
        from .durees import age_au, limite_enfant

        rows = [
            e for e in self.validees("enfants") if e.date_naissance <= jour and not fin_au(e, jour)
        ]
        if rows:
            limite = (lire_limite or limite_enfant)(jour)
            if limite is not None:
                rows = [e for e in rows if age_au(e.date_naissance, jour) < limite]
        return sorted(rows, key=lambda e: (e.date_naissance, e.pk))

    def suspension_au(self, jour: date) -> "Suspension | None":
        """The latest validated period of the suspension the agent is in on a day: the chain
        started on or before it, without a validated reprise on or before it, past its
        planned end included (suspensions D8, D9, D13). None when not suspended."""
        if self.pk is None:
            return None
        cache = self.__dict__.setdefault("_suspensions_au", {})
        if jour not in cache:
            cache[jour] = self._suspension_au(jour)
        return cache[jour]

    def _suspension_au(self, jour: date) -> "Suspension | None":
        prefetched = self._prefetched("suspensions")
        if prefetched is not None:
            passees = [s for s in prefetched if s.date_debut <= jour and validee(s)]
            row = max(passees, key=lambda s: s.date_debut, default=None)
        else:
            row = (
                Suspension.objects.filter(VALIDEE, agent_id=self.pk, date_debut__lte=jour)
                .select_related("type_suspension", "reprise__operation")
                .order_by("-date_debut")
                .first()
            )
        if row is None:
            return None
        reprise = getattr(row, "reprise", None) if hasattr(row, "reprise") else None
        if reprise is not None and validee(reprise) and reprise.date_reprise <= jour:
            return None
        return row

    def sortie_au(self, jour: date) -> "Sortie | None":
        """The agent's validated exit when they are out of service on a day: its last day
        is before it (exit D2, D8). Cached per instance, or read from the selected exit."""
        if self.pk is None:
            return None
        if "sortie" in self._state.fields_cache:
            # Selected with the agent (select_related("sortie__operation")): no query.
            row = self._state.fields_cache["sortie"]
            return row if row is not None and validee(row) and row.date_sortie < jour else None
        cache = self.__dict__.setdefault("_sorties_au", {})
        if jour not in cache:
            cache[jour] = (
                Sortie.objects.filter(VALIDEE, agent_id=self.pk, date_sortie__lt=jour)
                .select_related("motif")
                .first()
            )
        return cache[jour]

    def beneficie_au(self, jour: date) -> bool:
        """False while the agent is suspended or after their exit: no pay, benefit or care
        for the agent and their dependants (suspensions D17, Q4; exit D10). Milestones 6
        and 7 read it."""
        return self.suspension_au(jour) is None and self.sortie_au(jour) is None

    def affectation_au(self, jour: date) -> "Affectation | None":
        """The assignment in force on a day, or None (position history D12)."""
        return self._au("affectations", jour)

    def classement_au(self, jour: date) -> "Classement | None":
        """The classification in force on a day, or None (position history D12)."""
        return self._au("classements", jour)

    def compte_bancaire_au(self, jour: date) -> "CompteBancaire | None":
        """The validated bank account pay goes to on a day, or None (bank account D11, bank
        transfer D2)."""
        return self._au("comptes_bancaires", jour)

    def normalise(self) -> None:
        if self.matricule:
            self.matricule = self.matricule.strip().upper()
        for name in ("nom", "postnom", "prenom", "lieu_naissance", "nationalite"):
            value = getattr(self, name)
            if value:
                setattr(self, name, value.strip())

    def check_rules(self) -> None:
        errors: dict[str, list[str]] = {}
        if self.matricule:
            if not re.fullmatch(MATRICULE_PATTERN, self.matricule):
                errors["matricule"] = [MATRICULE_HELP]
            else:
                others = type(self)._base_manager.filter(matricule__iexact=self.matricule)
                if self.pk is not None:
                    others = others.exclude(pk=self.pk)
                if others.exists():
                    errors["matricule"] = [MATRICULE_TAKEN]
        if self.pk is not None:
            old = (
                type(self)
                ._base_manager.filter(pk=self.pk)
                .values_list("matricule", flat=True)
                .first()
            )
            if old is not None and old != self.matricule:
                errors["matricule"] = [MATRICULE_FIXED]
        if isinstance(self.date_naissance, date) and self.date_naissance > timezone.localdate():
            errors["date_naissance"] = [BIRTH_FUTURE]
        if errors:
            raise ValidationError(errors)

    def clean(self):
        super().clean()
        self.normalise()
        self.check_rules()

    def save(self, **kwargs):
        self.normalise()
        self.check_rules()
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(NEVER_DELETED)


# An optional leading +, then digits and single spaces, 8 to 20 characters
# (contact details D7). Python and PostgreSQL both read the lookahead.
PHONE_PATTERN = r"^(?=.{8,20}$)\+?[0-9]+( [0-9]+)*$"
PHONE_HELP = "Chiffres et espaces, avec un « + » au début si besoin, de 8 à 20 caractères."
URGENCE_PAIR = "Le nom et le téléphone de la personne à contacter vont ensemble."
AGENT_FIXED = "Les coordonnées ne peuvent pas passer à un autre agent."
COORDONNEES_NEVER_DELETED = "Les coordonnées d'un agent ne sont jamais supprimées : corrigez-les."
PHONES = ("telephone", "telephone_secondaire", "urgence_telephone")


def phone_ok(field: str) -> Q:
    return Q(**{f"{field}__regex": PHONE_PATTERN})


class Coordonnees(BaseModel):
    """An agent's address, phones, email and emergency contact (contact details D1 to D10).

    At most one row per agent; current values, corrected in place (D3). The
    audit log keeps the old ones, under their own scope: only those allowed to read
    contact details see them (stakeholders, 2026-11-26, Q35). Never deleted (D13).
    """

    module = "agents"
    audit_module = COORDONNEES

    agent = models.OneToOneField(
        Agent, verbose_name="agent", on_delete=models.PROTECT, related_name="coordonnees"
    )
    adresse = models.CharField("adresse", max_length=200, help_text="Avenue et numéro.")
    commune = models.CharField("commune", max_length=100, blank=True)
    ville = models.CharField("ville", max_length=100)
    telephone = models.CharField("téléphone", max_length=20, help_text=PHONE_HELP)
    telephone_secondaire = models.CharField(
        "second téléphone", max_length=20, blank=True, help_text=PHONE_HELP
    )
    courriel = models.EmailField("courriel", blank=True)
    urgence_nom = models.CharField(
        "personne à contacter en cas d'urgence", max_length=150, blank=True
    )
    urgence_lien = models.CharField(
        "lien avec l'agent", max_length=50, blank=True, help_text="Par exemple : Épouse, Frère."
    )
    urgence_telephone = models.CharField(
        "téléphone de la personne à contacter", max_length=20, blank=True, help_text=PHONE_HELP
    )

    class Meta:
        verbose_name = "coordonnées"
        verbose_name_plural = "coordonnées"
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(adresse__regex=r"\S") & Q(ville__regex=r"\S"),
                name="coordonnees_adresse_renseignee",
                violation_error_message="L'adresse et la ville sont obligatoires.",
            ),
            models.CheckConstraint(
                condition=phone_ok("telephone"),
                name="coordonnees_telephone_valide",
                violation_error_message=PHONE_HELP,
            ),
            models.CheckConstraint(
                condition=Q(telephone_secondaire="") | phone_ok("telephone_secondaire"),
                name="coordonnees_telephone_secondaire_valide",
                violation_error_message=PHONE_HELP,
            ),
            models.CheckConstraint(
                condition=Q(urgence_nom="", urgence_telephone="")
                | (Q(urgence_nom__regex=r"\S") & phone_ok("urgence_telephone")),
                name="coordonnees_urgence_complete",
                violation_error_message=URGENCE_PAIR,
            ),
        ]

    def __str__(self):
        agent = self.agent if self.agent_id else "?"
        return f"Coordonnées de {agent}"

    def normalise(self) -> None:
        for name in ("adresse", "commune", "ville", "urgence_nom", "urgence_lien"):
            setattr(self, name, (getattr(self, name) or "").strip())
        for name in PHONES:
            setattr(self, name, " ".join((getattr(self, name) or "").split()))
        self.courriel = (self.courriel or "").strip().lower()

    def check_rules(self) -> None:
        errors: dict[str, list[str]] = {}
        for name in PHONES:
            value = getattr(self, name)
            if value and not re.fullmatch(PHONE_PATTERN, value):
                errors[name] = [PHONE_HELP]
        if self.urgence_nom and not self.urgence_telephone:
            errors["urgence_telephone"] = [URGENCE_PAIR]
        elif self.urgence_telephone and not self.urgence_nom:
            errors["urgence_nom"] = [URGENCE_PAIR]
        if self.pk is not None:
            old = (
                type(self)
                ._base_manager.filter(pk=self.pk)
                .values_list("agent_id", flat=True)
                .first()
            )
            if old is not None and old != self.agent_id:
                errors["agent"] = [AGENT_FIXED]
        if errors:
            raise ValidationError(errors)

    def clean(self):
        super().clean()
        self.normalise()
        self.check_rules()

    def save(self, **kwargs):
        self.normalise()
        self.check_rules()
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(COORDONNEES_NEVER_DELETED)


CONTRAT_OVERLAP = "Cet agent a déjà un contrat sur une partie de cette période."
FIN_AVANT_DEBUT = "La date de fin ne peut pas précéder la date de début."
ESSAI_HORS_CONTRAT = "La fin de la période d'essai doit tomber pendant le contrat."
FIN_OBLIGATOIRE = "Obligatoire : ce type de contrat est à durée déterminée."
FIN_INTERDITE = "Ce type de contrat est à durée indéterminée : pas de date de fin."
ESSAI_INTERDIT = "Ce type de contrat ne comporte pas de période d'essai."
CONTRAT_AGENT_FIXED = "Un contrat ne peut pas passer à un autre agent."
CONTRAT_NEVER_DELETED = "Un contrat n'est jamais supprimé : corrigez-le."


def ferme_le(reference, jour: date) -> bool:
    """Whether a dated reference row is closed on a day: open from date_ouverture
    included to date_fermeture excluded."""
    return reference.date_ouverture > jour or (
        reference.date_fermeture is not None and reference.date_fermeture <= jour
    )


def agent_change(row) -> bool:
    """Whether a saved row is being moved to another agent."""
    if row.pk is None:
        return False
    old = type(row)._base_manager.filter(pk=row.pk).values_list("agent_id", flat=True).first()
    return old is not None and old != row.agent_id


class Contrat(BaseModel):
    """One of an agent's successive contracts (contract D1 to D9).

    date_fin and fin_periode_essai are last days, included, as printed on the
    signed contract (D3): unlike the reference tables, a successor starts the
    day after date_fin. One agent's contracts never overlap (D2).
    """

    module = "agents"

    agent = models.ForeignKey(
        Agent, verbose_name="agent", on_delete=models.PROTECT, related_name="contrats"
    )
    type_contrat = models.ForeignKey(
        "referentiels.TypeContrat",
        verbose_name="type de contrat",
        on_delete=models.PROTECT,
        related_name="+",
    )
    date_debut = models.DateField("date de début", help_text="Premier jour du contrat.")
    date_fin = models.DateField(
        "date de fin",
        null=True,
        blank=True,
        help_text="Dernier jour du contrat. Seulement pour un contrat à durée déterminée.",
    )
    fin_periode_essai = models.DateField(
        "fin de la période d'essai",
        null=True,
        blank=True,
        help_text="Dernier jour de la période d'essai, si le type en comporte une.",
    )
    operation = models.ForeignKey(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="contrats",
        help_text="Vide pour les lignes saisies avant le circuit de validation.",
    )  # validation workflow D12
    pieces_jointes = GenericRelation(
        "agents.PieceJointe", content_type_field="content_type", object_id_field="objet_id"
    )  # documents on events D6

    class Meta:
        verbose_name = "contrat"
        verbose_name_plural = "contrats"
        ordering = ["agent", "date_debut"]  # D5
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(date_fin__isnull=True) | Q(date_fin__gte=F("date_debut")),
                name="contrat_fin_apres_debut",
                violation_error_message=FIN_AVANT_DEBUT,
            ),
            models.CheckConstraint(
                condition=Q(fin_periode_essai__isnull=True)
                | (
                    Q(fin_periode_essai__gte=F("date_debut"))
                    & (Q(date_fin__isnull=True) | Q(fin_periode_essai__lte=F("date_fin")))
                ),
                name="contrat_essai_pendant_le_contrat",
                violation_error_message=ESSAI_HORS_CONTRAT,
            ),
            ExclusionConstraint(
                name="contrat_sans_chevauchement",
                expressions=[
                    ("agent", RangeOperators.EQUAL),
                    (
                        DateRange("date_debut", "date_fin", Value("[]")),
                        RangeOperators.OVERLAPS,
                    ),
                ],
                violation_error_message=CONTRAT_OVERLAP,
            ),
        ]

    def __str__(self):
        code = self.type_contrat.code if self.type_contrat_id else "?"
        matricule = self.agent.matricule if self.agent_id else "?"
        debut = fr(self.date_debut) if self.date_debut else "?"
        if self.date_fin:
            return f"{code} du {debut} au {fr(self.date_fin)} — {matricule}"
        return f"{code} depuis le {debut} — {matricule}"

    def en_vigueur(self, jour: date) -> bool:
        return self.date_debut <= jour and (self.date_fin is None or jour <= self.date_fin)

    @property
    def evenement(self) -> str | None:
        """The event kind of this row, from the agent's history (documents on events D7)."""
        from .evenements import evenement_de

        return evenement_de(self).evenement

    @property
    def date_evenement(self) -> date:
        return self.date_debut

    def check_rules(self) -> None:
        """Rules on the dates and from the type (D3, D4, D6 to D8, D13).

        Reversed dates are reported on their field before the exclusion
        constraint runs: a daterange whose end precedes its start is a
        PostgreSQL error, not a message.
        """
        errors: dict[str, list[str]] = {}
        debut, fin, essai = self.date_debut, self.date_fin, self.fin_periode_essai
        if debut and fin and fin < debut:
            errors["date_fin"] = [FIN_AVANT_DEBUT]
        if essai and debut and (essai < debut or (fin and essai > fin)):
            errors["fin_periode_essai"] = [ESSAI_HORS_CONTRAT]

        if self.type_contrat_id:
            type_contrat = self.type_contrat
            if debut and ferme_le(type_contrat, debut):
                errors["type_contrat"] = [
                    f"Le type « {type_contrat.code} » n'est pas ouvert le {fr(debut)}."
                ]
            if type_contrat.duree_determinee and not fin:
                errors.setdefault("date_fin", []).append(FIN_OBLIGATOIRE)
            elif not type_contrat.duree_determinee and fin:
                errors.setdefault("date_fin", []).append(FIN_INTERDITE)
            if essai and not type_contrat.periode_essai:
                errors.setdefault("fin_periode_essai", []).append(ESSAI_INTERDIT)

        if agent_change(self):
            errors["agent"] = [CONTRAT_AGENT_FIXED]
        check_operation_libre(self, errors)
        check_apres_sortie(self, self.date_debut, "date_debut", errors)  # exit D7
        if errors:
            raise ValidationError(errors)

    def clean(self):
        super().clean()
        self.check_rules()

    def save(self, **kwargs):
        self.check_rules()
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(CONTRAT_NEVER_DELETED)


HORS_CONTRAT = "L'agent n'est sous aucun contrat à cette date."
AFFECTATION_DATE_PRISE = "Cet agent a déjà une affectation à cette date."
AFFECTATION_AGENT_FIXED = "Une affectation ne peut pas passer à un autre agent."
AFFECTATION_NEVER_DELETED = "Une affectation n'est jamais supprimée : corrigez-la."
UNITE_FERMEE = "L'unité « {ref} » n'est pas ouverte le {jour}."
FONCTION_FERMEE = "La fonction « {ref} » n'est pas ouverte le {jour}."
# Transfers D2, D5, D6.
AFFECTATION_INCHANGEE = (
    "L'agent est déjà dans cette unité avec cette fonction : changez l'unité, la fonction ou "
    "les deux."
)
AFFECTATION_PAS_DERNIER = (
    "Une mutation se place après la dernière affectation de l'agent ({dernier})."
)
POSTE_OCCUPE = (
    "Ce poste est déjà occupé par {titulaire} le {jour} : enregistrez d'abord sa mutation."
)
AFFECTATION_EN_COURS = (
    "Une mutation de cet agent est déjà en cours ({encours}) : faites-la aboutir avant d'en "
    "saisir une autre."
)


def check_under_contract(row, errors: dict[str, list[str]]) -> None:
    """date_effet must fall inside one of the agent's contracts (position history D10).

    An agent not saved yet (the admin's add page) has no contract, so the row is
    refused on its field rather than failing on save.
    """
    agent = getattr(row, "agent", None)
    if agent is None or not row.date_effet:
        return
    # Any contract, validated or not: a pending hiring holds its own positions (validation D14).
    jour = row.date_effet
    if (
        agent.pk is None
        or not agent.contrats.filter(date_debut__lte=jour)
        .filter(Q(date_fin__isnull=True) | Q(date_fin__gte=jour))
        .exists()
    ):
        errors.setdefault("date_effet", []).append(HORS_CONTRAT)


def check_open(row, field: str, closed: str, label, errors: dict[str, list[str]]) -> None:
    """The reference in `field` must be open on date_effet (position history D9).
    `closed` is the message, with {ref} and {jour}; `label` names the reference."""
    if getattr(row, f"{field}_id") and row.date_effet:
        reference = getattr(row, field)
        if ferme_le(reference, row.date_effet):
            errors.setdefault(field, []).append(
                closed.format(ref=label(reference), jour=fr(row.date_effet))
            )


# Promotions D4, D5 and transfers D1, D3, D4: the decision behind a career change.
DECISION_REQUISE = "La {champ} de la décision est obligatoire pour une promotion."
DECISION_REQUISE_MUTATION = "La {champ} de la décision est obligatoire pour une mutation."
DECISION_INCOMPLETE = "Indiquez aussi la {champ} de la décision."
DECISION_FUTURE = "La date de décision ne peut pas être dans le futur."
DECISION_PAIRE = "La référence et la date de la décision vont ensemble."
DECISION_LIBELLES = {"reference_decision": "référence", "date_decision": "date"}


def decision_complete(prefix: str) -> models.CheckConstraint:
    """A decision has both its reference and its date, or neither (promotions D4,
    transfers D1)."""
    return models.CheckConstraint(
        condition=Q(reference_decision="", date_decision__isnull=True)
        | (~Q(reference_decision="") & Q(date_decision__isnull=False)),
        name=f"{prefix}_decision_complete",
        violation_error_message=DECISION_PAIRE,
    )


class AvecDecision:
    """The decision behind a career event: reference and date, both or neither,
    decided no later than today, required when `decision_requise` says so. Shared
    by career changes (promotions D4, transfers D3) and interims (interims D7).

    A row is a workflow entry when it is new and marked `circuit` (the HR screen,
    the admin, the hiring form) or, once saved, when its operation is of one of
    `types_changement`.
    """

    circuit = False

    @property
    def types_changement(self) -> tuple[str, ...]:
        raise NotImplementedError

    def est_changement(self) -> bool:
        if self.operation_id:
            return self.operation.type_operation in self.types_changement
        return self.pk is None and self.circuit

    def decision_requise(self, changement: bool) -> str | None:
        """The message when the decision is required, or None when it is optional."""
        raise NotImplementedError

    def check_decision(self, changement: bool, errors: dict[str, list[str]]) -> None:
        """Required when decision_requise says so, both fields together, decided no
        later than today."""
        reference = (self.reference_decision or "").strip()
        self.reference_decision = reference
        message = self.decision_requise(changement)
        if message:
            missing = {"reference_decision": not reference, "date_decision": not self.date_decision}
        else:
            missing = {
                "reference_decision": bool(self.date_decision) and not reference,
                "date_decision": bool(reference) and not self.date_decision,
            }
            message = DECISION_INCOMPLETE
        for field, absent in missing.items():
            if absent:
                errors.setdefault(field, []).append(message.format(champ=DECISION_LIBELLES[field]))
        if self.date_decision and self.date_decision > timezone.localdate():
            errors.setdefault("date_decision", []).append(DECISION_FUTURE)


class ChangementCarriere(AvecDecision):
    """The rules of a career change entered through the workflow, shared by
    classifications (promotions D3 to D7) and assignments (transfers D2 to D7).

    A history is start-only: each row applies until the agent's next one. A change
    comes after the agent's latest row, one at a time, with its decision. The rules
    apply to a workflow entry (AvecDecision.est_changement).
    """

    related_name: str
    select_precedent: tuple[str, ...] = ()
    pas_dernier: str
    en_cours: str

    def autres(self):
        """The agent's other rows that take part in the history: validated or pending,
        not rejected."""
        rows = (
            type(self)
            .objects.filter(agent_id=self.agent_id)
            .exclude(operation__statut=StatutOperation.REJETEE)
        )
        return rows.exclude(pk=self.pk) if self.pk else rows

    def precedent(self):
        """The row this one follows."""
        if not (self.agent_id and self.date_effet):
            return None
        return (
            self.autres()
            .filter(date_effet__lt=self.date_effet)
            .select_related(*self.select_precedent)
            .order_by("-date_effet")
            .first()
        )

    def libelle_en_cours(self, row) -> str:
        raise NotImplementedError

    def check_suite(self, errors: dict[str, list[str]]) -> None:
        """After the agent's latest row; no other change in progress."""
        if not (self.agent_id and self.date_effet):
            return
        dernier = self.autres().order_by("-date_effet").first()
        # The same date is the unique constraint's message.
        if dernier is not None and dernier.date_effet > self.date_effet:
            errors.setdefault("date_effet", []).append(
                self.pas_dernier.format(dernier=fr(dernier.date_effet))
            )
        if self.pk is None:
            encours = (
                type(self)
                .objects.filter(
                    agent_id=self.agent_id,
                    operation__type_operation__in=self.types_changement,
                    operation__statut__in=[StatutOperation.BROUILLON, *EN_COURS],
                )
                .select_related(*self.select_precedent)
                .first()
            )
            if encours is not None:
                errors.setdefault("__all__", []).append(
                    self.en_cours.format(encours=self.libelle_en_cours(encours))
                )


def designation(agent) -> str:
    """An agent named in a message: names and matricule."""
    nom = " ".join(p for p in (agent.nom, agent.postnom, agent.prenom) if p)
    return f"{nom} ({agent.matricule})"


def titulaire_du_poste(unite_id, fonction, jour: date, sauf_agent_id=None) -> "Affectation | None":
    """The agent holding a post of the function's level in the unit on a day: their
    latest assignment on or before it, validated or pending, not rejected, while under
    contract (transfers D8, interims D3). None for functions below chef de bureau."""
    from apps.referentiels.models import NiveauHierarchique

    niveau = fonction.niveau_hierarchique
    if niveau is None or niveau < NiveauHierarchique.CHEF_BUREAU:
        return None
    non_rejetee = ~Q(operation__statut=StatutOperation.REJETEE)
    plus_recente = Affectation.objects.filter(non_rejetee).filter(
        agent=OuterRef("agent"), date_effet__gt=OuterRef("date_effet"), date_effet__lte=jour
    )
    sous_contrat = Contrat.objects.filter(agent=OuterRef("agent"), date_debut__lte=jour).filter(
        Q(date_fin__isnull=True) | Q(date_fin__gte=jour)
    )
    rows = Affectation.objects.filter(non_rejetee).filter(
        unite_id=unite_id, fonction__niveau_hierarchique=niveau, date_effet__lte=jour
    )
    # Suspensions D16, exit D9: a suspended or exited holder frees the post.
    rows = rows.exclude(agent__in=Agent.objects.hors_service(jour))
    if sauf_agent_id:
        rows = rows.exclude(agent_id=sauf_agent_id)
    return (
        rows.filter(~Exists(plus_recente), Exists(sous_contrat))
        .select_related("agent")
        .order_by("-date_effet")
        .first()
    )


class AffectationQuerySet(BaseQuerySet):
    def en_vigueur(self, jour: date) -> "AffectationQuerySet":
        """Each agent's assignment in force on a day, while they are under contract:
        the latest row dated on or before it (position history D2, D12). The
        validation circuit reads it to find who holds a post (validation D3)."""
        plus_recente = Affectation.objects.filter(VALIDEE).filter(
            agent=OuterRef("agent"), date_effet__gt=OuterRef("date_effet"), date_effet__lte=jour
        )
        sous_contrat = (
            Contrat.objects.filter(VALIDEE)
            .filter(agent=OuterRef("agent"), date_debut__lte=jour)
            .filter(Q(date_fin__isnull=True) | Q(date_fin__gte=jour))
        )
        return self.filter(VALIDEE, date_effet__lte=jour).filter(
            ~Exists(plus_recente), Exists(sous_contrat)
        )


class Affectation(ChangementCarriere, BaseModel):
    """Where an agent works and in which function, from a date (position history
    D1 to D3, D5, D6).

    Only the effective date is stored: a row applies until the agent's next row
    (D2). The entry date is date_creation (D8).
    """

    module = "agents"

    agent = models.ForeignKey(
        Agent, verbose_name="agent", on_delete=models.PROTECT, related_name="affectations"
    )
    unite = models.ForeignKey(
        "referentiels.UniteOrganisationnelle",
        verbose_name="unité",
        on_delete=models.PROTECT,
        related_name="+",
    )
    fonction = models.ForeignKey(
        "referentiels.Fonction",
        verbose_name="fonction",
        on_delete=models.PROTECT,
        related_name="+",
    )
    date_effet = models.DateField(
        "date d'effet",
        help_text="Premier jour où l'affectation s'applique ; elle court jusqu'à la suivante.",
    )
    # Transfers D1, D3: the decision behind a transfer or a function change.
    reference_decision = models.CharField(
        "référence de la décision",
        max_length=100,
        blank=True,
        help_text="Obligatoire pour une mutation ou un changement de fonction.",
    )
    date_decision = models.DateField("date de la décision", null=True, blank=True)
    operation = models.ForeignKey(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="affectations",
        help_text="Vide pour les lignes saisies avant le circuit de validation.",
    )  # validation workflow D12
    pieces_jointes = GenericRelation(
        "agents.PieceJointe", content_type_field="content_type", object_id_field="objet_id"
    )  # documents on events D6

    objects = AffectationQuerySet.as_manager()

    class Meta:
        verbose_name = "affectation"
        verbose_name_plural = "affectations"
        ordering = ["agent", "date_effet"]  # D7
        default_permissions = NO_DELETE
        constraints = [
            models.UniqueConstraint(
                fields=["agent", "date_effet"],
                name="affectation_une_par_date",
                violation_error_message=AFFECTATION_DATE_PRISE,
            ),
            decision_complete("affectation"),  # transfers D1
        ]

    def __str__(self):
        unite = self.unite.code if self.unite_id else "?"
        fonction = self.fonction.nom if self.fonction_id else "?"
        matricule = self.agent.matricule if self.agent_id else "?"
        debut = fr(self.date_effet) if self.date_effet else "?"
        return f"{unite} · {fonction} depuis le {debut} — {matricule}"

    @property
    def evenement(self) -> str | None:
        """The event kind of this row, from the agent's history (documents on events D7)."""
        from .evenements import evenement_de

        return evenement_de(self).evenement

    @property
    def date_evenement(self) -> date:
        return self.date_effet

    # Transfers D2 to D7, in ChangementCarriere.
    select_precedent = ("unite", "fonction")
    pas_dernier = AFFECTATION_PAS_DERNIER
    en_cours = AFFECTATION_EN_COURS

    @property
    def types_changement(self) -> tuple[str, ...]:
        from apps.validations.models import CHANGEMENTS_AFFECTATION

        return CHANGEMENTS_AFFECTATION

    def libelle_en_cours(self, row) -> str:
        return f"{row.unite.code} · {row.fonction.nom} au {fr(row.date_effet)}"

    def decision_requise(self, changement: bool) -> str | None:
        """Always required for a transfer or a function change (transfers D3); a first
        assignment has nothing to change from."""
        return DECISION_REQUISE_MUTATION if changement and self.precedent() else None

    def genre_libelle(self, precedent=None) -> str | None:
        """What changed, for display (transfers D2): None without a previous row."""
        precedent = precedent if precedent is not None else self.precedent()
        if precedent is None:
            return None
        unite = precedent.unite_id != self.unite_id
        fonction = precedent.fonction_id != self.fonction_id
        if unite and fonction:
            return "Mutation et changement de fonction"
        return "Changement de fonction" if fonction else "Mutation"

    def check_changement(self, errors: dict[str, list[str]]) -> None:
        """Transfers D2, D5, D6, for a transfer or a function change only."""
        if not (self.unite_id and self.fonction_id):
            return
        self.check_suite(errors)
        precedent = self.precedent()
        if (
            precedent is not None
            and precedent.unite_id == self.unite_id
            and precedent.fonction_id == self.fonction_id
        ):
            errors.setdefault("__all__", []).append(AFFECTATION_INCHANGEE)

    def titulaire(self) -> "Affectation | None":
        """Another agent holding a post of the same level in the same unit on the
        effective date (transfers D8). None for functions below chef de bureau."""
        if not (self.unite_id and self.fonction_id and self.date_effet):
            return None
        return titulaire_du_poste(self.unite_id, self.fonction, self.date_effet, self.agent_id)

    def check_titulaire(self, errors: dict[str, list[str]]) -> None:
        titulaire = self.titulaire()
        if titulaire is not None:
            errors.setdefault("fonction", []).append(
                POSTE_OCCUPE.format(
                    titulaire=designation(titulaire.agent), jour=fr(self.date_effet)
                )
            )

    def check_rules(self, rattachement: bool = False) -> None:
        """References open on the date, date under contract, agent fixed (D9, D10, D14);
        a transfer or a function change also follows transfers D2 to D7."""
        errors: dict[str, list[str]] = {}
        check_open(self, "unite", UNITE_FERMEE, lambda unite: unite.code, errors)
        check_open(self, "fonction", FONCTION_FERMEE, lambda fonction: fonction.code, errors)
        check_under_contract(self, errors)
        if agent_change(self):
            errors["agent"] = [AFFECTATION_AGENT_FIXED]
        check_operation_libre(self, errors)
        # Attaching a saved row to its operation changes nothing it records.
        changement = not rattachement and self.est_changement()
        if changement:
            self.check_changement(errors)
        # Transfers D9: every workflow entry, the hiring included, holds its post alone.
        if not rattachement and (self.operation_id or (self.pk is None and self.circuit)):
            self.check_titulaire(errors)
        self.check_decision(changement, errors)
        check_apres_sortie(self, self.date_effet, "date_effet", errors)  # exit D7
        if errors:
            raise ValidationError(errors)

    def clean(self):
        super().clean()
        self.check_rules()

    def save(self, **kwargs):
        self.check_rules(rattachement=list(kwargs.get("update_fields") or []) == ["operation"])
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(AFFECTATION_NEVER_DELETED)


# Interims D1 to D7 (specs/2026-12-01-interim-assignments).
INTERIM_FIN_AVANT_DEBUT = "La date de fin ne peut pas précéder la date de début."
INTERIM_NIVEAU = (
    "Un intérim ne porte que sur un poste de responsabilité : chef de bureau, chef de "
    "service ou directeur."
)
INTERIM_PROPRE_POSTE = (
    "L'agent occupe lui-même ce poste le {jour} : il ne peut pas en assurer l'intérim."
)
INTERIM_HORS_CONTRAT = "Toute la période de l'intérim doit tenir dans un contrat de l'agent."
INTERIM_POSTE_PRIS = "Ce poste est déjà tenu par intérim sur une partie de cette période."
INTERIM_POSTE_PRIS_PAR = "Ce poste est déjà tenu par intérim par {agent} du {debut} au {fin}."
INTERIM_AGENT_PRIS = "Cet agent assure déjà un intérim sur une partie de cette période."
INTERIM_AGENT_PRIS_PAR = "Cet agent assure déjà l'intérim de {poste} du {debut} au {fin}."
DECISION_REQUISE_INTERIM = "La {champ} de la décision est obligatoire pour un intérim."
INTERIM_AGENT_FIXED = "Un intérim ne peut pas passer à un autre agent."
INTERIM_NEVER_DELETED = "Un intérim n'est jamais supprimé : corrigez-le."


class InterimQuerySet(BaseQuerySet):
    def en_vigueur(self, jour: date) -> "InterimQuerySet":
        """The interims in force on a day: validated (or entered before the workflow),
        from their first day to their last day included (interims D10)."""
        return self.filter(VALIDEE, date_debut__lte=jour, date_fin__gte=jour)

    def actifs(self) -> "InterimQuerySet":
        """The interims that hold their period: validated or pending, not rejected."""
        return self.exclude(operation__statut=StatutOperation.REJETEE)


class Interim(AvecDecision, BaseModel):
    """An agent holding a post of responsibility by interim for a period, on a
    decision (interims D1 to D7, CAR-09).

    The agent keeps their own assignment: an interim is not an Affectation. The
    replaced holder is the post's holder on the first day, computed (D3); date_fin
    is the last day printed on the decision, included, as for contracts (D5).
    """

    module = "agents"

    agent = models.ForeignKey(
        Agent,
        verbose_name="agent assurant l'intérim",
        on_delete=models.PROTECT,
        related_name="interims",
    )
    unite = models.ForeignKey(
        "referentiels.UniteOrganisationnelle",
        verbose_name="unité",
        on_delete=models.PROTECT,
        related_name="+",
    )
    fonction = models.ForeignKey(
        "referentiels.Fonction",
        verbose_name="fonction",
        on_delete=models.PROTECT,
        related_name="+",
        help_text="Chef de bureau, chef de service ou directeur.",
    )
    titulaire_remplace = models.ForeignKey(
        Agent,
        verbose_name="titulaire remplacé",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="remplacements",
        help_text="Le titulaire du poste au premier jour ; vide si le poste est vacant.",
    )
    date_debut = models.DateField("date de début", help_text="Premier jour de l'intérim.")
    date_fin = models.DateField(
        "date de fin", help_text="Dernier jour de l'intérim, tel qu'écrit sur la décision."
    )
    reference_decision = models.CharField("référence de la décision", max_length=100, blank=True)
    date_decision = models.DateField("date de la décision", null=True, blank=True)
    operation = models.ForeignKey(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="interims",
        help_text="Vide pour les lignes saisies hors du circuit de validation.",
    )
    pieces_jointes = GenericRelation(
        "agents.PieceJointe", content_type_field="content_type", object_id_field="objet_id"
    )

    objects = InterimQuerySet.as_manager()

    class Meta:
        verbose_name = "intérim"
        verbose_name_plural = "intérims"
        ordering = ["agent", "date_debut"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(date_fin__gte=F("date_debut")),
                name="interim_fin_apres_debut",
                violation_error_message=INTERIM_FIN_AVANT_DEBUT,
            ),
            decision_complete("interim"),
            ExclusionConstraint(
                name="interim_un_par_poste",
                expressions=[
                    ("unite", RangeOperators.EQUAL),
                    ("fonction", RangeOperators.EQUAL),
                    (DateRange("date_debut", "date_fin", Value("[]")), RangeOperators.OVERLAPS),
                ],
                violation_error_message=INTERIM_POSTE_PRIS,
            ),
            ExclusionConstraint(
                name="interim_un_par_agent",
                expressions=[
                    ("agent", RangeOperators.EQUAL),
                    (DateRange("date_debut", "date_fin", Value("[]")), RangeOperators.OVERLAPS),
                ],
                violation_error_message=INTERIM_AGENT_PRIS,
            ),
        ]

    def __str__(self):
        return f"Intérim {self.poste} du {self.periode} — " + (
            self.agent.matricule if self.agent_id else "?"
        )

    @property
    def poste(self) -> str:
        fonction = self.fonction.nom if self.fonction_id else "?"
        unite = self.unite.code if self.unite_id else "?"
        return f"{fonction} · {unite}"

    @property
    def periode(self) -> str:
        debut = fr(self.date_debut) if self.date_debut else "?"
        fin = fr(self.date_fin) if self.date_fin else "?"
        return f"{debut} au {fin}"

    @property
    def evenement(self) -> str:
        from apps.referentiels.models import Evenement

        return Evenement.INTERIM

    @property
    def date_evenement(self) -> date:
        return self.date_debut

    @property
    def types_changement(self) -> tuple[str, ...]:
        from apps.validations.models import INTERIMS

        return INTERIMS

    def decision_requise(self, changement: bool) -> str | None:
        """Always required for an interim entered through the workflow (D7)."""
        return DECISION_REQUISE_INTERIM if changement else None

    def recalculable(self) -> bool:
        """The replaced holder is recomputed while the interim can change: new, draft or
        rejected, or outside the workflow; never once validated (D3)."""
        if self.operation_id is None:
            return True
        return self.operation.statut in MODIFIABLES

    def autres(self):
        rows = Interim.objects.all()
        return rows.exclude(pk=self.pk) if self.pk else rows

    def chevauchant(self, **filtre):
        return (
            self.autres()
            .filter(date_debut__lte=self.date_fin, date_fin__gte=self.date_debut, **filtre)
            .select_related("agent", "unite", "fonction")
            .order_by("date_debut")
            .first()
        )

    def check_poste(self, errors: dict[str, list[str]]) -> None:
        """A post of responsibility, open on the first day (D2); not the agent's own
        post, the replaced holder computed (D3, D4)."""
        from apps.referentiels.models import NiveauHierarchique

        if not (self.unite_id and self.fonction_id and self.date_debut):
            return
        jour = self.date_debut
        unite, fonction = self.unite, self.fonction
        if ferme_le(unite, jour):
            errors.setdefault("unite", []).append(
                UNITE_FERMEE.format(ref=unite.code, jour=fr(jour))
            )
        if ferme_le(fonction, jour):
            errors.setdefault("fonction", []).append(
                FONCTION_FERMEE.format(ref=fonction.code, jour=fr(jour))
            )
        niveau = fonction.niveau_hierarchique
        if niveau is None or niveau < NiveauHierarchique.CHEF_BUREAU:
            errors.setdefault("fonction", []).append(INTERIM_NIVEAU)
            return
        titulaire = titulaire_du_poste(self.unite_id, fonction, jour)
        if titulaire is not None and self.agent_id and titulaire.agent_id == self.agent_id:
            errors.setdefault("agent", []).append(INTERIM_PROPRE_POSTE.format(jour=fr(jour)))
        elif self.recalculable():
            self.titulaire_remplace = titulaire.agent if titulaire else None

    def check_periode(self, errors: dict[str, list[str]]) -> None:
        """End on or after start, the whole period in one contract (D5); no other
        interim on the post or for the agent over it (D6)."""
        debut, fin = self.date_debut, self.date_fin
        if not (debut and fin):
            return
        if fin < debut:
            errors.setdefault("date_fin", []).append(INTERIM_FIN_AVANT_DEBUT)
            return
        agent = getattr(self, "agent", None) if self.agent_id else None
        if agent is not None and not (
            agent.contrats.filter(date_debut__lte=debut)
            .filter(Q(date_fin__isnull=True) | Q(date_fin__gte=fin))
            .exists()
        ):
            errors.setdefault("date_debut", []).append(INTERIM_HORS_CONTRAT)
        if self.unite_id and self.fonction_id:
            autre = self.chevauchant(unite_id=self.unite_id, fonction_id=self.fonction_id)
            if autre is not None:
                errors.setdefault("fonction", []).append(
                    INTERIM_POSTE_PRIS_PAR.format(
                        agent=designation(autre.agent),
                        debut=fr(autre.date_debut),
                        fin=fr(autre.date_fin),
                    )
                )
        if self.agent_id:
            autre = self.chevauchant(agent_id=self.agent_id)
            if autre is not None:
                errors.setdefault("date_debut", []).append(
                    INTERIM_AGENT_PRIS_PAR.format(
                        poste=autre.poste, debut=fr(autre.date_debut), fin=fr(autre.date_fin)
                    )
                )

    def check_rules(self, rattachement: bool = False) -> None:
        errors: dict[str, list[str]] = {}
        if agent_change(self):
            errors["agent"] = [INTERIM_AGENT_FIXED]
        check_operation_libre(self, errors)
        if not rattachement:
            self.check_poste(errors)
            self.check_periode(errors)
            self.check_decision(self.est_changement(), errors)
        check_apres_sortie(self, self.date_fin, "date_fin", errors)  # exit D7
        if errors:
            raise ValidationError(errors)

    def clean(self):
        super().clean()
        self.check_rules()

    def save(self, **kwargs):
        # Attaching a saved row to its operation changes nothing it records.
        self.check_rules(rattachement=list(kwargs.get("update_fields") or []) == ["operation"])
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(INTERIM_NEVER_DELETED)


# Suspensions D1 to D10 (specs/2026-12-01-suspensions).
TYPE_SUSPENSION_FERME = "Le type « {ref} » n'est pas ouvert le {jour}."
SUSPENSION_FIN_AVANT_DEBUT = "La date de fin ne peut pas précéder la date de début."
SUSPENSION_TROP_LONGUE = (
    "Une période de {type} dure au plus {mois} mois : dernier jour le {limite} au plus tard."
)
SUSPENSION_HORS_CONTRAT = "L'agent n'est sous aucun contrat au premier jour de la suspension."
SUSPENSION_CHEVAUCHE = "Cet agent a déjà une suspension sur une partie de cette période."
SUSPENSION_CHEVAUCHE_PAR = "Cet agent est déjà en {type} du {debut} au {fin}."
SUSPENSION_EN_COURS = (
    "L'agent est en {type} depuis le {debut} : enregistrez sa reprise de service ou "
    "renouvelez cette période avant une nouvelle suspension."
)
RENOUVELLEMENT_AUTRE_AGENT = "Cette période appartient à un autre agent."
RENOUVELLEMENT_AUTRE_TYPE = "Un renouvellement garde le type de la période renouvelée ({type})."
RENOUVELLEMENT_SUITE = (
    "Un renouvellement commence le lendemain de la période renouvelée, le {jour}."
)
RENOUVELLEMENT_NON_VALIDE = "La période renouvelée doit d'abord être validée."
RENOUVELLEMENT_APRES_REPRISE = "La reprise de service est enregistrée : la suspension est close."
RENOUVELLEMENT_LIMITE = "{type} se renouvelle {n} fois au plus : la limite est atteinte."
RENOUVELLEMENT_DEJA = "Cette période est déjà renouvelée."
DECISION_REQUISE_SUSPENSION = "La {champ} de la décision est obligatoire pour une suspension."
SUSPENSION_AGENT_FIXED = "Une suspension ne peut pas passer à un autre agent."
SUSPENSION_NEVER_DELETED = "Une suspension n'est jamais supprimée : corrigez-la."
REPRISE_AUTRE_AGENT = "Cette suspension appartient à un autre agent."
REPRISE_NON_VALIDEE = "La suspension doit d'abord être validée."
REPRISE_PAS_DERNIERE = (
    "Cette période est renouvelée : la reprise se rattache à la dernière période ({periode})."
)
REPRISE_TROP_TOT = "La reprise de service suit le premier jour de la suspension ({jour})."
REPRISE_DEJA = "La reprise de service de cette suspension est déjà enregistrée."
DECISION_REQUISE_REPRISE = "La {champ} de la décision est obligatoire pour une reprise de service."
REPRISE_AGENT_FIXED = "Une reprise de service ne peut pas passer à un autre agent."
REPRISE_NEVER_DELETED = "Une reprise de service n'est jamais supprimée : corrigez-la."


def non_rejetee(rows):
    return rows.exclude(operation__statut=StatutOperation.REJETEE)


class SuspensionQuerySet(BaseQuerySet):
    def actives(self) -> "SuspensionQuerySet":
        """The periods that take part in the history: validated or pending, not rejected."""
        return non_rejetee(self)


class Suspension(AvecDecision, BaseModel):
    """A period of mise en disponibilité or détachement, on a decision (suspensions D1 to D7,
    CAR-08). A renewal is a new period that names the one it renews; the chain lasts until
    its reprise de service (D8). date_fin is the planned last day, included (D3)."""

    module = "agents"

    agent = models.ForeignKey(
        Agent, verbose_name="agent", on_delete=models.PROTECT, related_name="suspensions"
    )
    type_suspension = models.ForeignKey(
        "referentiels.TypeSuspension",
        verbose_name="type de suspension",
        on_delete=models.PROTECT,
        related_name="suspensions",
    )
    date_debut = models.DateField("date de début", help_text="Premier jour de la période.")
    date_fin = models.DateField(
        "date de fin", help_text="Dernier jour prévu de la période, tel qu'écrit sur la décision."
    )
    renouvelle = models.OneToOneField(
        "self",
        verbose_name="période renouvelée",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="renouvellement",
        help_text="Vide pour une première période.",
    )
    reference_decision = models.CharField("référence de la décision", max_length=100, blank=True)
    date_decision = models.DateField("date de la décision", null=True, blank=True)
    operation = models.ForeignKey(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="suspensions",
        help_text="Vide pour les lignes saisies hors du circuit de validation.",
    )
    pieces_jointes = GenericRelation(
        "agents.PieceJointe", content_type_field="content_type", object_id_field="objet_id"
    )

    objects = SuspensionQuerySet.as_manager()

    class Meta:
        verbose_name = "suspension"
        verbose_name_plural = "suspensions"
        ordering = ["agent", "date_debut"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(date_fin__gte=F("date_debut")),
                name="suspension_fin_apres_debut",
                violation_error_message=SUSPENSION_FIN_AVANT_DEBUT,
            ),
            decision_complete("suspension"),
            ExclusionConstraint(
                name="suspension_sans_chevauchement",
                expressions=[
                    ("agent", RangeOperators.EQUAL),
                    (DateRange("date_debut", "date_fin", Value("[]")), RangeOperators.OVERLAPS),
                ],
                violation_error_message=SUSPENSION_CHEVAUCHE,
            ),
        ]

    def __str__(self):
        genre = self.type_suspension.nom if self.type_suspension_id else "Suspension"
        debut = fr(self.date_debut) if self.date_debut else "?"
        fin = fr(self.date_fin) if self.date_fin else "?"
        matricule = self.agent.matricule if self.agent_id else "?"
        return f"{genre} du {debut} au {fin} — {matricule}"

    @property
    def evenement(self) -> str | None:
        return self.type_suspension.evenement if self.type_suspension_id else None

    @property
    def date_evenement(self) -> date:
        return self.date_debut

    @property
    def piece_exigee(self) -> str:
        """The type's document is the required piece (D11)."""
        return self.type_suspension.type_document.code if self.type_suspension_id else ""

    @property
    def types_changement(self) -> tuple[str, ...]:
        from apps.validations.models import SUSPENSIONS

        return SUSPENSIONS

    def decision_requise(self, changement: bool) -> str | None:
        return DECISION_REQUISE_SUSPENSION if changement else None

    def chaine(self) -> list["Suspension"]:
        """The periods from the chain's first to this one."""
        rows, row = [], self
        while row is not None:
            rows.append(row)
            row = row.renouvelle if row.renouvelle_id else None
        return list(reversed(rows))

    def reprise_active(self) -> "Reprise | None":
        """This period's reprise, validated or pending, not rejected."""
        if self.pk is None:
            return None
        return non_rejetee(Reprise.objects.filter(suspension_id=self.pk)).first()

    def check_type_et_dates(self, errors: dict[str, list[str]]) -> None:
        from .durees import ajoute_mois

        debut, fin = self.date_debut, self.date_fin
        type_suspension = self.type_suspension if self.type_suspension_id else None
        if type_suspension and debut and ferme_le(type_suspension, debut):
            errors.setdefault("type_suspension", []).append(
                TYPE_SUSPENSION_FERME.format(ref=type_suspension.code, jour=fr(debut))
            )
        if not (debut and fin):
            return
        if fin < debut:
            errors.setdefault("date_fin", []).append(SUSPENSION_FIN_AVANT_DEBUT)
            return
        if type_suspension and type_suspension.duree_max_mois:
            limite = ajoute_mois(debut, type_suspension.duree_max_mois) - timedelta(days=1)
            if fin > limite:
                errors.setdefault("date_fin", []).append(SUSPENSION_TROP_LONGUE.format(
                    type=type_suspension.nom.lower(), mois=type_suspension.duree_max_mois,
                    limite=fr(limite),
                ))  # fmt: skip
        agent = self.agent if self.agent_id else None
        if agent is not None and not (
            agent.contrats.filter(date_debut__lte=debut)
            .filter(Q(date_fin__isnull=True) | Q(date_fin__gte=debut))
            .exists()
        ):
            errors.setdefault("date_debut", []).append(SUSPENSION_HORS_CONTRAT)

    def autres(self):
        rows = non_rejetee(Suspension.objects.filter(agent_id=self.agent_id))
        return rows.exclude(pk=self.pk) if self.pk else rows

    def check_chevauchement(self, errors: dict[str, list[str]]) -> None:
        """No overlap (D4); no new chain while one has no reprise (D8, D10)."""
        if (
            not (self.agent_id and self.date_debut and self.date_fin)
            or self.date_fin < self.date_debut
        ):
            return
        autre = (
            Suspension.objects.filter(agent_id=self.agent_id)
            .exclude(pk=self.pk)
            .filter(date_debut__lte=self.date_fin, date_fin__gte=self.date_debut)
            .select_related("type_suspension")
            .first()
        )
        if autre is not None:
            errors.setdefault("date_debut", []).append(SUSPENSION_CHEVAUCHE_PAR.format(
                type=autre.type_suspension.nom.lower(), debut=fr(autre.date_debut),
                fin=fr(autre.date_fin),
            ))  # fmt: skip
            return
        dernier = (
            self.autres()
            .filter(date_debut__lt=self.date_debut)
            .select_related("type_suspension")
            .order_by("-date_debut")
            .first()
        )
        if (
            dernier is not None
            and dernier.pk != self.renouvelle_id
            and not dernier.reprise_active()
        ):
            premier = dernier.chaine()[0]
            errors.setdefault("__all__", []).append(SUSPENSION_EN_COURS.format(
                type=dernier.type_suspension.nom.lower(), debut=fr(premier.date_debut),
            ))  # fmt: skip

    def check_renouvellement(self, errors: dict[str, list[str]]) -> None:
        """Same agent and type, the next day, after a validated period without reprise,
        within the type's limit (D6, D7)."""
        if not self.renouvelle_id:
            return
        precedent = Suspension.objects.select_related("type_suspension", "operation").get(
            pk=self.renouvelle_id
        )
        message = None
        if precedent.agent_id != self.agent_id:
            message = RENOUVELLEMENT_AUTRE_AGENT
        elif self.type_suspension_id and (
            precedent.type_suspension.code != self.type_suspension.code
        ):
            message = RENOUVELLEMENT_AUTRE_TYPE.format(type=precedent.type_suspension.nom)
        elif not validee(precedent):
            message = RENOUVELLEMENT_NON_VALIDE
        elif precedent.reprise_active():
            message = RENOUVELLEMENT_APRES_REPRISE
        elif Suspension.objects.filter(renouvelle_id=precedent.pk).exclude(pk=self.pk).exists():
            message = RENOUVELLEMENT_DEJA
        else:
            limite = precedent.type_suspension.renouvellements_max
            if limite is not None and len(precedent.chaine()) > limite:
                message = RENOUVELLEMENT_LIMITE.format(type=precedent.type_suspension.nom, n=limite)
        if message:
            errors.setdefault("renouvelle", []).append(message)
            return
        suite = precedent.date_fin + timedelta(days=1)
        if self.date_debut and self.date_debut != suite:
            errors.setdefault("date_debut", []).append(RENOUVELLEMENT_SUITE.format(jour=fr(suite)))

    def check_rules(self, rattachement: bool = False) -> None:
        errors: dict[str, list[str]] = {}
        if agent_change(self):
            errors["agent"] = [SUSPENSION_AGENT_FIXED]
        check_operation_libre(self, errors)
        if not rattachement:
            self.check_type_et_dates(errors)
            self.check_renouvellement(errors)
            if "renouvelle" not in errors:
                self.check_chevauchement(errors)
            self.check_decision(self.est_changement(), errors)
        check_apres_sortie(self, self.date_debut, "date_debut", errors)  # exit D7
        if errors:
            raise ValidationError(errors)

    def clean(self):
        super().clean()
        self.check_rules()

    def save(self, **kwargs):
        self.check_rules(rattachement=list(kwargs.get("update_fields") or []) == ["operation"])
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(SUSPENSION_NEVER_DELETED)


class Reprise(AvecDecision, BaseModel):
    """The return to service that ends a suspension (suspensions D8 to D10): it names the
    latest period of the chain; the agent is suspended until the day before."""

    module = "agents"

    agent = models.ForeignKey(
        Agent, verbose_name="agent", on_delete=models.PROTECT, related_name="reprises"
    )
    suspension = models.OneToOneField(
        Suspension,
        verbose_name="suspension",
        on_delete=models.PROTECT,
        related_name="reprise",
        help_text="La dernière période de la suspension qui prend fin.",
    )
    date_reprise = models.DateField(
        "date de reprise", help_text="Premier jour où l'agent reprend le service."
    )
    reference_decision = models.CharField("référence de la décision", max_length=100, blank=True)
    date_decision = models.DateField("date de la décision", null=True, blank=True)
    operation = models.ForeignKey(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="reprises",
        help_text="Vide pour les lignes saisies hors du circuit de validation.",
    )
    pieces_jointes = GenericRelation(
        "agents.PieceJointe", content_type_field="content_type", object_id_field="objet_id"
    )

    class Meta:
        verbose_name = "reprise de service"
        verbose_name_plural = "reprises de service"
        ordering = ["agent", "date_reprise"]
        default_permissions = NO_DELETE
        constraints = [decision_complete("reprise")]

    def __str__(self):
        jour = fr(self.date_reprise) if self.date_reprise else "?"
        matricule = self.agent.matricule if self.agent_id else "?"
        return f"Reprise de service le {jour} — {matricule}"

    @property
    def evenement(self) -> str:
        from apps.referentiels.models import Evenement

        return Evenement.REPRISE

    @property
    def date_evenement(self) -> date:
        return self.date_reprise

    @property
    def types_changement(self) -> tuple[str, ...]:
        from apps.validations.models import REPRISES

        return REPRISES

    def decision_requise(self, changement: bool) -> str | None:
        return DECISION_REQUISE_REPRISE if changement else None

    def check_suspension(self, errors: dict[str, list[str]]) -> None:
        if not self.suspension_id:
            return
        suspension = Suspension.objects.select_related("operation").get(pk=self.suspension_id)
        message = None
        if self.agent_id and suspension.agent_id != self.agent_id:
            message = REPRISE_AUTRE_AGENT
        elif not validee(suspension):
            message = REPRISE_NON_VALIDEE
        else:
            suite = non_rejetee(Suspension.objects.filter(renouvelle_id=suspension.pk)).first()
            if suite is not None:
                message = REPRISE_PAS_DERNIERE.format(periode=f"du {fr(suite.date_debut)}")
            elif (
                non_rejetee(Reprise.objects.filter(suspension_id=suspension.pk))
                .exclude(pk=self.pk)
                .exists()
            ):
                message = REPRISE_DEJA
        if message:
            errors.setdefault("suspension", []).append(message)
        elif self.date_reprise and self.date_reprise <= suspension.date_debut:
            errors.setdefault("date_reprise", []).append(
                REPRISE_TROP_TOT.format(jour=fr(suspension.date_debut))
            )

    def check_rules(self, rattachement: bool = False) -> None:
        errors: dict[str, list[str]] = {}
        if agent_change(self):
            errors["agent"] = [REPRISE_AGENT_FIXED]
        check_operation_libre(self, errors)
        if not rattachement:
            self.check_suspension(errors)
            self.check_decision(self.est_changement(), errors)
        check_apres_sortie(self, self.date_reprise, "date_reprise", errors)  # exit D7
        if errors:
            raise ValidationError(errors)

    def clean(self):
        super().clean()
        self.check_rules()

    def save(self, **kwargs):
        self.check_rules(rattachement=list(kwargs.get("update_fields") or []) == ["operation"])
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(REPRISE_NEVER_DELETED)


# Exit D1 to D5 (specs/2026-12-02-exit).
MOTIF_SORTIE_FERME = "Le motif « {ref} » n'est pas ouvert le {jour}."
# Exit reasons D5 (specs/2026-12-14-exit-reasons).
MOTIF_SORTIE_AUTRE_POPULATION = "Le motif « {ref} » ne s'applique pas aux agents."
SORTIE_HORS_CONTRAT = "L'agent n'est sous aucun contrat à cette date."
SORTIE_AVANT_DERNIER = (
    "La sortie ne peut pas précéder la dernière saisie du dossier ({libelle} du {jour})."
)
SORTIE_DEJA = "La sortie de cet agent est déjà enregistrée."
DECISION_REQUISE_SORTIE = "La {champ} de la décision est obligatoire pour une sortie."
SORTIE_AGENT_FIXED = "Une sortie ne peut pas passer à un autre agent."
SORTIE_NEVER_DELETED = "Une sortie n'est jamais supprimée : corrigez-la."


class Sortie(AvecDecision, BaseModel):
    """An agent's exit, on a decision (exit D1 to D5, CAR-16): the reason and the last day
    in service, included; the agent is out of service from the next day. One per agent;
    the agent's record is kept, never deleted (CAR-19)."""

    module = "agents"

    agent = models.OneToOneField(
        Agent, verbose_name="agent", on_delete=models.PROTECT, related_name="sortie"
    )
    motif = models.ForeignKey(
        "referentiels.MotifSortie",
        verbose_name="motif",
        on_delete=models.PROTECT,
        related_name="sorties",
    )
    date_sortie = models.DateField(
        "dernier jour de service", help_text="Dernier jour où l'agent est en service, inclus."
    )
    reference_decision = models.CharField("référence de la décision", max_length=100, blank=True)
    date_decision = models.DateField("date de la décision", null=True, blank=True)
    operation = models.ForeignKey(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="sorties",
        help_text="Vide pour les lignes saisies hors du circuit de validation.",
    )
    pieces_jointes = GenericRelation(
        "agents.PieceJointe", content_type_field="content_type", object_id_field="objet_id"
    )

    class Meta:
        verbose_name = "sortie"
        verbose_name_plural = "sorties"
        ordering = ["date_sortie"]
        default_permissions = NO_DELETE
        constraints = [decision_complete("sortie")]

    def __str__(self):
        motif = self.motif.nom if self.motif_id else "Sortie"
        jour = fr(self.date_sortie) if self.date_sortie else "?"
        matricule = self.agent.matricule if self.agent_id else "?"
        return f"{motif} le {jour} — {matricule}"

    @property
    def evenement(self) -> str:
        from apps.referentiels.models import Evenement

        return Evenement.SORTIE

    @property
    def date_evenement(self) -> date:
        return self.date_sortie

    @property
    def piece_exigee(self) -> str:
        """The reason's document is the required piece (D5)."""
        return self.motif.type_document.code if self.motif_id else ""

    @property
    def types_changement(self) -> tuple[str, ...]:
        from apps.validations.models import SORTIES

        return SORTIES

    def decision_requise(self, changement: bool) -> str | None:
        return DECISION_REQUISE_SORTIE if changement else None

    def derniere_saisie(self) -> tuple[date, str] | None:
        """The agent's latest dated entry that takes part in the record (D3): validated
        or pending, not rejected."""
        if not self.agent_id:
            return None
        candidats = []
        for rows, champ, libelle in (
            (Contrat.objects.filter(agent_id=self.agent_id), "date_debut", "contrat"),
            (Affectation.objects.filter(agent_id=self.agent_id), "date_effet", "affectation"),
            (Classement.objects.filter(agent_id=self.agent_id), "date_effet", "classement"),
            (Interim.objects.filter(agent_id=self.agent_id), "date_debut", "intérim"),
            (Suspension.objects.filter(agent_id=self.agent_id), "date_debut", "suspension"),
            (Reprise.objects.filter(agent_id=self.agent_id), "date_reprise", "reprise de service"),
        ):
            jour = non_rejetee(rows).aggregate(m=models.Max(champ))["m"]
            if jour:
                candidats.append((jour, libelle))
        return max(candidats) if candidats else None

    def check_dates(self, errors: dict[str, list[str]]) -> None:
        jour = self.date_sortie
        if not jour:
            return
        if self.motif_id and ferme_le(self.motif, jour):
            errors.setdefault("motif", []).append(
                MOTIF_SORTIE_FERME.format(ref=self.motif.code, jour=fr(jour))
            )
        if self.motif_id and not self.motif.agents:
            errors.setdefault("motif", []).append(
                MOTIF_SORTIE_AUTRE_POPULATION.format(ref=self.motif.code)
            )
        if self.agent_id and not (
            Contrat.objects.filter(agent_id=self.agent_id, date_debut__lte=jour)
            .filter(Q(date_fin__isnull=True) | Q(date_fin__gte=jour))
            .exists()
        ):
            errors.setdefault("date_sortie", []).append(SORTIE_HORS_CONTRAT)
        dernier = self.derniere_saisie()
        if dernier is not None and dernier[0] > jour:
            errors.setdefault("date_sortie", []).append(
                SORTIE_AVANT_DERNIER.format(libelle=dernier[1], jour=fr(dernier[0]))
            )

    def check_rules(self, rattachement: bool = False) -> None:
        errors: dict[str, list[str]] = {}
        if agent_change(self):
            errors["agent"] = [SORTIE_AGENT_FIXED]
        check_operation_libre(self, errors)
        if not rattachement:
            if (
                self.agent_id
                and Sortie.objects.filter(agent_id=self.agent_id).exclude(pk=self.pk).exists()
            ):
                errors.setdefault("agent", []).append(SORTIE_DEJA)
            self.check_dates(errors)
            self.check_decision(self.est_changement(), errors)
        if errors:
            raise ValidationError(errors)

    def clean(self):
        super().clean()
        self.check_rules()

    def validate_unique(self, exclude=None):
        # The one-per-agent rule is check_rules' message (SORTIE_DEJA).
        super().validate_unique(exclude={*(exclude or ()), "agent"})

    def save(self, **kwargs):
        self.check_rules(rattachement=list(kwargs.get("update_fields") or []) == ["operation"])
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(SORTIE_NEVER_DELETED)


# Sanctions and distinctions (D4 to D11).
TYPE_FERME = "Le type « {ref} » n'est pas ouvert le {jour}."
HORS_CONTRAT = "L'agent n'est sous aucun contrat à cette date."
DECISION_APRES_EFFET = "La décision ne peut pas être postérieure à la date d'effet."
CHAMP_REQUIS = "Obligatoire pour ce type."
CHAMP_REFUSE = "Ce type ne prévoit pas ce champ : laissez-le vide."
TAUX_HORS_BORNES = "Le taux de retenue va de 1 à 100 %."
MOIS_HORS_BORNES = "La retenue dure de 1 à 12 mois."
FIN_AVANT_EFFET = "La fin ne peut pas précéder la date d'effet."
MONTANT_NUL = "Le montant doit être positif."
DECISION_REQUISE_SANCTION = "La {champ} de la décision est obligatoire pour une sanction."
DECISION_REQUISE_DISTINCTION = "La {champ} de la décision est obligatoire pour une distinction."
SANCTION_AGENT_FIXED = "Une sanction ne peut pas passer à un autre agent."
DISTINCTION_AGENT_FIXED = "Une distinction ne peut pas passer à un autre agent."
SANCTION_NEVER_DELETED = "Une sanction n'est jamais supprimée : corrigez-la."
DISTINCTION_NEVER_DELETED = "Une distinction n'est jamais supprimée : corrigez-la."


class DecisionAgent(AvecDecision, BaseModel):
    """A decision about an agent on a date of effect, of a dated type that names its piece
    (sanctions and distinctions D4 to D9): the type is open that day, the agent under
    contract and not yet out, the decision no later than the date of effect. Subclasses
    check the fields their type asks for in check_champs()."""

    agent_fixe: str
    jamais_supprime: str
    requise: str

    class Meta:
        abstract = True

    @property
    def date_evenement(self) -> date:
        return self.date_effet

    @property
    def piece_exigee(self) -> str:
        """The type's document is the required piece (D9)."""
        return self.type.type_document.code if self.type_id else ""

    def decision_requise(self, changement: bool) -> str | None:
        return self.requise if changement else None

    def check_champs(self, errors: dict[str, list[str]]) -> None:
        raise NotImplementedError

    def check_dates(self, errors: dict[str, list[str]]) -> None:
        jour = self.date_effet
        if not jour:
            return
        if self.type_id and ferme_le(self.type, jour):
            errors.setdefault("type", []).append(TYPE_FERME.format(ref=self.type.code,
                                                                   jour=fr(jour)))  # fmt: skip
        if self.agent_id and not (
            Contrat.objects.filter(agent_id=self.agent_id, date_debut__lte=jour)
            .filter(Q(date_fin__isnull=True) | Q(date_fin__gte=jour))
            .exists()
        ):
            errors.setdefault("date_effet", []).append(HORS_CONTRAT)
        check_apres_sortie(self, jour, "date_effet", errors)
        if self.date_decision and self.date_decision > jour:
            errors.setdefault("date_decision", []).append(DECISION_APRES_EFFET)

    def check_rules(self, rattachement: bool = False) -> None:
        errors: dict[str, list[str]] = {}
        if agent_change(self):
            errors["agent"] = [self.agent_fixe]
        check_operation_libre(self, errors)
        if not rattachement:
            if self.type_id:
                self.check_champs(errors)
            self.check_dates(errors)
            self.check_decision(self.est_changement(), errors)
        if errors:
            raise ValidationError(errors)

    def clean(self):
        super().clean()
        self.check_rules()

    def save(self, **kwargs):
        self.check_rules(rattachement=list(kwargs.get("update_fields") or []) == ["operation"])
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(self.jamais_supprime)


def champ(row, name: str, attendu: bool, errors: dict[str, list[str]]) -> bool:
    """A field the type asks for is required, one it does not ask for is refused (D6).
    True when the field is present and expected, for its own checks."""
    present = getattr(row, name) not in (None, "")
    if attendu and not present:
        errors.setdefault(name, []).append(CHAMP_REQUIS)
    elif present and not attendu:
        errors.setdefault(name, []).append(CHAMP_REFUSE)
    return present and attendu


class Sanction(DecisionAgent):
    """A disciplinary sanction, on a decision (sanctions and distinctions D4, CAR-11): its
    type, date of effect and reason; a deduction (rate and months) when the type carries
    one, an end date for a mise à pied, which changes no status (D10). Milestone 6 reads
    retenue_au() (D11). Never deleted."""

    module = "agents"
    agent_fixe = SANCTION_AGENT_FIXED
    jamais_supprime = SANCTION_NEVER_DELETED
    requise = DECISION_REQUISE_SANCTION

    agent = models.ForeignKey(
        Agent, verbose_name="agent", on_delete=models.PROTECT, related_name="sanctions"
    )
    type = models.ForeignKey(
        "referentiels.TypeSanction",
        verbose_name="type de sanction",
        on_delete=models.PROTECT,
        related_name="sanctions",
    )
    date_effet = models.DateField("date d'effet")
    motif = models.TextField("motif", blank=True)
    taux_retenue = models.PositiveSmallIntegerField(
        "taux de retenue (%)", null=True, blank=True, help_text="Part du salaire retenue."
    )
    mois_retenue = models.PositiveSmallIntegerField(
        "durée de la retenue (mois)", null=True, blank=True
    )
    date_fin = models.DateField(
        "date de fin", null=True, blank=True, help_text="Dernier jour de la mise à pied, inclus."
    )
    reference_decision = models.CharField("référence de la décision", max_length=100, blank=True)
    date_decision = models.DateField("date de la décision", null=True, blank=True)
    operation = models.ForeignKey(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="sanctions",
        help_text="Vide pour les lignes saisies hors du circuit de validation.",
    )
    pieces_jointes = GenericRelation(
        "agents.PieceJointe", content_type_field="content_type", object_id_field="objet_id"
    )

    class Meta:
        verbose_name = "sanction"
        verbose_name_plural = "sanctions"
        ordering = ["-date_effet", "-pk"]
        default_permissions = NO_DELETE
        constraints = [
            decision_complete("sanction"),
            models.CheckConstraint(
                condition=Q(taux_retenue__isnull=True)
                | Q(taux_retenue__gte=1, taux_retenue__lte=100),
                name="sanction_taux_retenue_borne",
                violation_error_message=TAUX_HORS_BORNES,
            ),
            models.CheckConstraint(
                condition=Q(mois_retenue__isnull=True)
                | Q(mois_retenue__gte=1, mois_retenue__lte=12),
                name="sanction_mois_retenue_borne",
                violation_error_message=MOIS_HORS_BORNES,
            ),
            models.CheckConstraint(
                condition=Q(date_fin__isnull=True) | Q(date_fin__gte=models.F("date_effet")),
                name="sanction_fin_apres_effet",
                violation_error_message=FIN_AVANT_EFFET,
            ),
        ]

    def __str__(self):
        nom = self.type.nom if self.type_id else "Sanction"
        jour = fr(self.date_effet) if self.date_effet else "?"
        matricule = self.agent.matricule if self.agent_id else "?"
        return f"{nom} du {jour} — {matricule}"

    @property
    def evenement(self) -> str:
        from apps.referentiels.models import Evenement

        return Evenement.SANCTION

    @property
    def types_changement(self) -> tuple[str, ...]:
        from apps.validations.models import SANCTIONS

        return SANCTIONS

    def check_champs(self, errors: dict[str, list[str]]) -> None:
        if champ(self, "taux_retenue", self.type.retenue, errors) and not (
            1 <= self.taux_retenue <= 100
        ):
            errors.setdefault("taux_retenue", []).append(TAUX_HORS_BORNES)
        if champ(self, "mois_retenue", self.type.retenue, errors) and not (
            1 <= self.mois_retenue <= 12
        ):
            errors.setdefault("mois_retenue", []).append(MOIS_HORS_BORNES)
        if (
            champ(self, "date_fin", self.type.datee, errors)
            and self.date_effet
            and self.date_fin < self.date_effet
        ):
            errors.setdefault("date_fin", []).append(FIN_AVANT_EFFET)

    def fin_retenue(self) -> date | None:
        """The first day after the deduction, or None without one."""
        if not (self.taux_retenue and self.mois_retenue and self.date_effet):
            return None
        from .durees import ajoute_mois

        return ajoute_mois(self.date_effet, self.mois_retenue)

    def retenue_au(self, jour: date) -> int:
        """The rate withheld from the salary on a day: the sanction's rate from its date of
        effect for its number of months, once validated, else 0 (D11). Milestone 6 reads
        it."""
        fin = self.fin_retenue()
        if fin is None or not validee(self) or not (self.date_effet <= jour < fin):
            return 0
        return self.taux_retenue


class Distinction(DecisionAgent):
    """A distinction, on a decision (sanctions and distinctions D5, CAR-11): its type, date
    and reason; a one-off amount in Congolese francs when the type carries one, which
    Milestone 6 pays (D11). Never deleted."""

    module = "agents"
    agent_fixe = DISTINCTION_AGENT_FIXED
    jamais_supprime = DISTINCTION_NEVER_DELETED
    requise = DECISION_REQUISE_DISTINCTION

    agent = models.ForeignKey(
        Agent, verbose_name="agent", on_delete=models.PROTECT, related_name="distinctions"
    )
    type = models.ForeignKey(
        "referentiels.TypeDistinction",
        verbose_name="type de distinction",
        on_delete=models.PROTECT,
        related_name="distinctions",
    )
    date_effet = models.DateField("date")
    motif = models.TextField("motif", blank=True)
    montant = models.PositiveBigIntegerField("montant (FC)", null=True, blank=True)
    reference_decision = models.CharField("référence de la décision", max_length=100, blank=True)
    date_decision = models.DateField("date de la décision", null=True, blank=True)
    operation = models.ForeignKey(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="distinctions",
        help_text="Vide pour les lignes saisies hors du circuit de validation.",
    )
    pieces_jointes = GenericRelation(
        "agents.PieceJointe", content_type_field="content_type", object_id_field="objet_id"
    )

    class Meta:
        verbose_name = "distinction"
        verbose_name_plural = "distinctions"
        ordering = ["-date_effet", "-pk"]
        default_permissions = NO_DELETE
        constraints = [
            decision_complete("distinction"),
            models.CheckConstraint(
                condition=Q(montant__isnull=True) | Q(montant__gt=0),
                name="distinction_montant_positif",
                violation_error_message=MONTANT_NUL,
            ),
        ]

    def __str__(self):
        nom = self.type.nom if self.type_id else "Distinction"
        jour = fr(self.date_effet) if self.date_effet else "?"
        matricule = self.agent.matricule if self.agent_id else "?"
        return f"{nom} du {jour} — {matricule}"

    @property
    def evenement(self) -> str:
        from apps.referentiels.models import Evenement

        return Evenement.DISTINCTION

    @property
    def types_changement(self) -> tuple[str, ...]:
        from apps.validations.models import DISTINCTIONS

        return DISTINCTIONS

    def check_champs(self, errors: dict[str, list[str]]) -> None:
        if champ(self, "montant", self.type.montant, errors) and self.montant <= 0:
            errors.setdefault("montant", []).append(MONTANT_NUL)


# Absences (absences D1 to D7, D12 to D14).
ABSENCE_AGENT_FIXED = "Une absence ne peut pas passer à un autre agent."
ABSENCE_NEVER_DELETED = "Une absence n'est jamais supprimée : annulez-la."
ABSENCE_FIN_AVANT_DEBUT = "Le dernier jour ne peut pas précéder le premier."
ABSENCE_TROP_LONGUE = "Le type « {nom} » permet {n} {unite} au plus : l'absence en compte {duree}."
ABSENCE_CHEVAUCHE = (
    "L'agent est déjà absent sur une partie de ces jours : {type} du {debut} au {fin}."
)
ABSENCE_HORS_CONTRAT = "L'agent n'est pas sous contrat sur toute la période."
ABSENCE_SUSPENDU = "L'agent est en disponibilité ou détaché sur une partie de la période."
ABSENCE_HEURES_SUP = (
    "L'agent a des heures supplémentaires le {jour} : faites-les annuler ou rejeter d'abord."
)
ABSENCE_FORMATION = "L'agent est en formation du {debut} au {fin} : {formation}."
ABSENCE_VALIDEE = (
    "Cette absence est validée : elle ne se corrige plus ; annulez-la ou raccourcissez-la."
)
ABSENCE_ANNULEE = "Cette absence est annulée : elle ne change plus."
ABSENCE_ANNULATION_INCOMPLETE = "Une annulation porte sa date et son motif."
ABSENCE_FIN_REELLE_HORS = (
    "Le retour anticipé se place entre le premier jour et la veille du dernier jour prévu."
)
MATERNITE_FEMME = "Le congé de maternité concerne les agents de sexe féminin."
NAISSANCE_HORS_MATERNITE = "La date de naissance ne concerne que le congé de maternité."
NAISSANCE_ELOIGNEE = "La date se place à trois mois au plus du premier jour du congé."
NAISSANCE_FUTURE = "La date de naissance ne peut pas être dans le futur."
# The fields cancelling, shortening and recording the birth write; they skip the entry rules
# (D13, D14; maternity and sickness D5).
CHAMPS_SUITE = {"date_annulation", "motif_annulation", "annule_par", "date_fin_reelle", "naissance",
                "modifie_par", "date_modification"}  # fmt: skip


class StatutAbsence(models.TextChoices):
    """An absence's status (D12): the operation's, or its own once cancelled."""

    BROUILLON = "brouillon", "Brouillon"
    SOUMISE = "soumise", "Soumise"
    A_APPROUVER = "a_approuver", "À approuver"
    VALIDEE = "validee", "Validée"
    REJETEE = "rejetee", "Rejetée"
    ANNULEE = "annulee", "Annulée"


class AbsenceQuerySet(BaseQuerySet):
    def with_statut(self) -> "AbsenceQuerySet":
        """Annotate `statut` (D12) in SQL, so the list filters on it."""
        return self.annotate(
            statut=Case(
                When(date_annulation__isnull=False, then=Value(StatutAbsence.ANNULEE)),
                When(operation__isnull=True, then=Value(StatutAbsence.VALIDEE)),
                default=F("operation__statut"),
                output_field=models.CharField(),
            )
        )

    def comptees(self) -> "AbsenceQuerySet":
        """The absences that hold their days: not rejected, not cancelled (D6)."""
        return self.exclude(operation__statut=StatutOperation.REJETEE).filter(
            date_annulation__isnull=True
        )

    def with_fin_effective(self) -> "AbsenceQuerySet":
        """Annotate `fin_absence`, the actual last day: a shortened absence's early return
        (D14), else its planned last day."""
        from django.db.models.functions import Coalesce

        return self.annotate(fin_absence=Coalesce("date_fin_reelle", "date_fin"))


def couvert_par_contrats(agent_id: int, debut: date, fin: date) -> bool:
    """Whether the agent's contracts, not rejected, cover every day from debut to fin."""
    contrats = (
        Contrat.objects.filter(agent_id=agent_id, date_debut__lte=fin)
        .exclude(operation__statut=StatutOperation.REJETEE)
        .order_by("date_debut")
    )
    jour = debut
    for contrat in contrats:
        if contrat.date_debut > jour:
            break
        if contrat.date_fin is None or contrat.date_fin >= fin:
            return True
        jour = max(jour, contrat.date_fin + timedelta(days=1))
    return False


def dernier_jour_service(agent_id: int, debut: date) -> date | None:
    """The last day in service from debut on: the end of the contracts that follow each other
    without a gap, or a validated exit; None without an end, or when debut has no contract."""
    contrats = (
        Contrat.objects.filter(agent_id=agent_id)
        .exclude(operation__statut=StatutOperation.REJETEE)
        .order_by("date_debut")
    )
    fin = None
    for contrat in contrats:
        if contrat.date_debut > (fin + timedelta(days=1) if fin else debut):
            break
        if contrat.date_fin is None:
            fin = None
            break
        if contrat.date_fin >= debut:
            fin = max(fin or contrat.date_fin, contrat.date_fin)
    sortie = Sortie.objects.filter(VALIDEE, agent_id=agent_id, date_sortie__gte=debut).first()
    if sortie is not None:
        fin = min(fin or sortie.date_sortie, sortie.date_sortie)
    return fin


class Absence(BaseModel):
    """An agent's absence of a type, from a first to a last day, both included (absences
    D1 to D7, ADM-02): its reason, the pieces its type asks for, its operation in the
    circuit. A type without validation is stored validated, with no operation (D11). A
    validated absence is cancelled or shortened, never deleted (D13, D14)."""

    module = "agents"

    agent = models.ForeignKey(
        Agent, verbose_name="agent", on_delete=models.PROTECT, related_name="absences"
    )
    type = models.ForeignKey(
        "referentiels.TypeAbsence",
        verbose_name="type d'absence",
        on_delete=models.PROTECT,
        related_name="absences",
    )
    date_debut = models.DateField("premier jour")
    date_fin = models.DateField("dernier jour", help_text="Inclus.")
    motif = models.TextField("motif", blank=True)
    naissance_prevue = models.DateField(
        "naissance prévue", null=True, blank=True, help_text="Congé de maternité seulement."
    )
    naissance = models.DateField(
        "date de naissance", null=True, blank=True, help_text="Congé de maternité seulement."
    )
    operation = models.ForeignKey(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="absences",
        help_text="Vide pour un type sans validation : l'absence est validée dès sa saisie.",
    )
    date_fin_reelle = models.DateField(
        "dernier jour effectif",
        null=True,
        blank=True,
        editable=False,
        help_text="Retour anticipé : le dernier jour d'absence réel, inclus.",
    )
    date_annulation = models.DateTimeField(
        "date de l'annulation", null=True, blank=True, editable=False
    )
    motif_annulation = models.TextField("motif de l'annulation", blank=True, editable=False)
    annule_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="annulée par",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="+",
    )
    pieces_jointes = GenericRelation(
        "agents.PieceJointe", content_type_field="content_type", object_id_field="objet_id"
    )

    objects = AbsenceQuerySet.as_manager()

    class Meta:
        verbose_name = "absence"
        verbose_name_plural = "absences"
        ordering = ["-date_debut", "-pk"]
        default_permissions = NO_DELETE
        permissions = [
            # maternity and sickness D6
            ("view_naissance_absence", "Peut lire les dates de naissance des congés de maternité"),
            # maternity and sickness D13
            ("view_absences_paie", "Peut lire les absences pour la paie"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(date_fin__gte=F("date_debut")),
                name="absence_fin_apres_debut",
                violation_error_message=ABSENCE_FIN_AVANT_DEBUT,
            ),
            models.CheckConstraint(
                condition=Q(date_fin_reelle__isnull=True)
                | Q(date_fin_reelle__gte=F("date_debut"), date_fin_reelle__lt=F("date_fin")),
                name="absence_fin_reelle_dans_absence",
                violation_error_message=ABSENCE_FIN_REELLE_HORS,
            ),
            models.CheckConstraint(
                condition=Q(
                    date_annulation__isnull=True, motif_annulation="", annule_par__isnull=True
                )
                | (Q(date_annulation__isnull=False) & ~Q(motif_annulation="")),
                name="absence_annulation_complete",
                violation_error_message=ABSENCE_ANNULATION_INCOMPLETE,
            ),  # fmt: skip
        ]

    def __str__(self):
        nom = self.type.nom if self.type_id else "Absence"
        debut = fr(self.date_debut) if self.date_debut else "?"
        fin = fr(self.date_fin) if self.date_fin else "?"
        matricule = self.agent.matricule if self.agent_id else "?"
        return f"{nom} du {debut} au {fin} — {matricule}"

    @property
    def evenement(self) -> str:
        from apps.referentiels.models import Evenement

        return Evenement.ABSENCE

    @property
    def date_evenement(self) -> date:
        return self.date_debut

    @property
    def piece_exigee(self) -> str:
        """The type's document is the required piece (D4)."""
        if self.type_id and self.type.type_document_id:
            return self.type.type_document.code
        return ""

    @property
    def fin_effective(self) -> date | None:
        """The actual last day: the early return, else the planned one (D14)."""
        return self.date_fin_reelle or self.date_fin

    @property
    def duree(self) -> int | None:
        """The length in calendar days, both ends included, to the actual end (D2)."""
        fin = self.fin_effective
        return (fin - self.date_debut).days + 1 if fin and self.date_debut else None

    @property
    def statut(self) -> str:
        """D12: cancelled, else validated without an operation, else the operation's; the
        value with_statut() annotated when there is one."""
        if "_statut" in self.__dict__:
            return self.__dict__["_statut"]
        if self.date_annulation is not None:
            return StatutAbsence.ANNULEE
        if self.operation_id is None:
            return StatutAbsence.VALIDEE
        return self.operation.statut

    @statut.setter
    def statut(self, value: str) -> None:
        self.__dict__["_statut"] = value

    def est_validee(self) -> bool:
        return self.date_annulation is None and validee(self)

    @property
    def maternite(self) -> bool:
        from apps.referentiels.models import NatureAbsence

        return bool(self.type_id) and self.type.nature == NatureAbsence.MATERNITE

    def fixer_fin(self) -> None:
        """Maternity and sickness D4: the last day of a maternity leave follows from its first
        day and the type's duration, or is the last day in service when that comes sooner."""
        if not (self.maternite and self.date_debut and self.agent_id and self.type.duree_max):
            return
        if self.pk and self.est_validee():
            return
        from .maladies import fin_maternite

        self.date_fin = fin_maternite(self.agent_id, self.type, self.date_debut)

    def check_maternite(self, errors: dict[str, list[str]]) -> None:
        """Maternity and sickness D3, D5."""
        if self.maternite and self.agent_id and self.agent.sexe != Agent.Sexe.FEMININ:
            errors.setdefault("type", []).append(MATERNITE_FEMME)
        self.check_naissance(errors)

    def check_naissance(self, errors: dict[str, list[str]]) -> None:
        from .durees import ajoute_mois

        for champ_ in ("naissance_prevue", "naissance"):
            jour = getattr(self, champ_)
            if jour is None:
                continue
            if not self.maternite:
                errors.setdefault(champ_, []).append(NAISSANCE_HORS_MATERNITE)
            elif self.date_debut and not (
                ajoute_mois(self.date_debut, -3) <= jour <= ajoute_mois(self.date_debut, 3)
            ):
                errors.setdefault(champ_, []).append(NAISSANCE_ELOIGNEE)
        if self.naissance and self.naissance > timezone.localdate():
            errors.setdefault("naissance", []).append(NAISSANCE_FUTURE)

    def check_duree(self, errors: dict[str, list[str]]) -> None:
        """D5: no longer than the type's maximum, in days or in months."""
        type_absence = self.type
        if not type_absence.duree_max:
            return
        n = type_absence.duree_max
        if type_absence.unite_duree == "mois":
            from .durees import ajoute_mois

            trop = self.date_fin > ajoute_mois(self.date_debut, n) - timedelta(days=1)
            unite = "mois"
        else:
            trop = (self.date_fin - self.date_debut).days + 1 > n
            unite = "jour" if n == 1 else "jours"
        if trop:
            duree = (self.date_fin - self.date_debut).days + 1
            errors.setdefault("date_fin", []).append(ABSENCE_TROP_LONGUE.format(
                nom=type_absence.nom, n=n, unite=unite,
                duree=f"{duree} jour" if duree == 1 else f"{duree} jours",
            ))  # fmt: skip

    def check_chevauchement(self, errors: dict[str, list[str]]) -> None:
        """D6: no day shared with another absence of the agent that holds its days."""
        autres = (
            Absence.objects.filter(agent_id=self.agent_id)
            .comptees()
            .with_fin_effective()
            .filter(date_debut__lte=self.date_fin, fin_absence__gte=self.date_debut)
            .select_related("type")
        )
        if self.pk:
            autres = autres.exclude(pk=self.pk)
        autre = autres.order_by("date_debut").first()
        if autre is not None:
            errors.setdefault("date_debut", []).append(ABSENCE_CHEVAUCHE.format(
                type=autre.type.nom, debut=fr(autre.date_debut), fin=fr(autre.fin_absence)
            ))  # fmt: skip

    def check_service(self, errors: dict[str, list[str]]) -> None:
        """D7: under contract, not exited and not suspended on every day."""
        if not couvert_par_contrats(self.agent_id, self.date_debut, self.date_fin):
            errors.setdefault("date_debut", []).append(ABSENCE_HORS_CONTRAT)
        check_apres_sortie(self, self.date_fin, "date_fin", errors)
        if (
            self.agent.suspension_au(self.date_debut) is not None
            or Suspension.objects.filter(
                VALIDEE,
                agent_id=self.agent_id,
                date_debut__gt=self.date_debut,
                date_debut__lte=self.date_fin,
            ).exists()
        ):
            errors.setdefault("date_debut", []).append(ABSENCE_SUSPENDU)

    def check_heures_sup(self, errors: dict[str, list[str]]) -> None:
        """Overtime D8: no absence on the day an overtime entry starts."""
        heures = (
            HeuresSup.objects.filter(
                agent_id=self.agent_id, date__gte=self.date_debut, date__lte=self.fin_effective
            )
            .comptees()
            .order_by("date")
            .first()
        )
        if heures is not None:
            errors.setdefault("date_debut", []).append(
                ABSENCE_HEURES_SUP.format(jour=fr(heures.date))
            )

    def check_formation(self, errors: dict[str, list[str]]) -> None:
        """Training and absences D3: no unpaid absence nor annual leave on a day of training."""
        from .formations import incompatible, periodes

        if not incompatible(self.type):
            return
        suivies = periodes(self.date_debut, self.fin_effective, [self.agent_id])
        for formation in suivies.get(self.agent_id, [])[:1]:
            errors.setdefault("date_debut", []).append(ABSENCE_FORMATION.format(
                debut=fr(formation.debut), fin=fr(formation.fin), formation=formation.libelle
            ))  # fmt: skip

    def check_figee(self, errors: dict[str, list[str]]) -> None:
        """A validated or cancelled absence no longer changes but by D13, D14."""
        if self.pk is None:
            return
        old = Absence._base_manager.filter(pk=self.pk).select_related("operation").first()
        if old is None:
            return
        if old.date_annulation is not None:
            errors.setdefault("__all__", []).append(ABSENCE_ANNULEE)
        elif validee(old):
            errors.setdefault("__all__", []).append(ABSENCE_VALIDEE)

    def check_rules(self, update_fields=None) -> None:
        errors: dict[str, list[str]] = {}
        champs = set(update_fields or ())
        if champs and champs <= {"operation", "modifie_par", "date_modification"}:
            return  # attached to its operation (validation D13)
        if champs and champs <= CHAMPS_SUITE:
            return  # cancelled or shortened: annuler() and raccourcir() check (D13, D14)
        if agent_change(self):
            errors["agent"] = [ABSENCE_AGENT_FIXED]
        check_operation_libre(self, errors)
        self.check_figee(errors)
        self.check_maternite(errors)
        if self.date_debut and self.date_fin and self.date_fin < self.date_debut:
            errors.setdefault("date_fin", []).append(ABSENCE_FIN_AVANT_DEBUT)
        elif self.date_debut and self.date_fin and self.agent_id and not errors:
            if self.type_id:
                if ferme_le(self.type, self.date_debut):
                    errors.setdefault("type", []).append(
                        TYPE_FERME.format(ref=self.type.code, jour=fr(self.date_debut))
                    )
                self.check_duree(errors)
                self.check_formation(errors)
            self.check_chevauchement(errors)
            self.check_heures_sup(errors)
            self.check_service(errors)
        if errors:
            raise ValidationError(errors)

    def clean_fields(self, exclude=None):
        self.fixer_fin()  # before date_fin is checked as required
        super().clean_fields(exclude=exclude)

    def clean(self):
        super().clean()
        self.check_rules()

    def save(self, **kwargs):
        if not kwargs.get("update_fields"):
            self.fixer_fin()
        self.check_rules(kwargs.get("update_fields"))
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(ABSENCE_NEVER_DELETED)


HEURES_MAX = 12  # hours in one entry (overtime D7)
HEURES_PAS = 15  # minutes
HEURES_AGENT_FIXED = "Des heures supplémentaires ne peuvent pas passer à un autre agent."
HEURES_NEVER_DELETED = "Des heures supplémentaires ne sont jamais supprimées : annulez-les."
HEURES_PAR_QUART = "Indiquez une heure par quart d'heure : 18:00, 18:15, 18:30…"
HEURES_TROP_LONGUES = f"{HEURES_MAX} heures au plus par saisie."
HEURES_FUTURES = "Ce travail n'est pas terminé : il s'enregistre une fois fait."
HEURES_CHEVAUCHENT = (
    "L'agent a déjà des heures supplémentaires à ce moment : le {jour} de {debut} à {fin}."
)
HEURES_HORS_CONTRAT = "L'agent n'est pas sous contrat ce jour-là."
HEURES_SUSPENDU = "L'agent est en disponibilité ou détaché ce jour-là."
HEURES_ABSENT = "L'agent est absent ce jour-là : {type} du {debut} au {fin}."
HEURES_AUTORISATION_TARDIVE = "L'autorisation ne peut pas être postérieure au travail."
HEURES_PIECE_AUTRE_AGENT = "Cette pièce n'est pas dans le dossier de l'agent."
HEURES_VALIDEES = "Ces heures sont validées : elles ne se corrigent plus ; annulez-les."
HEURES_ANNULEES = "Ces heures sont annulées : elles ne changent plus."
HEURES_ANNULATION = {"date_annulation", "motif_annulation", "annule_par", "modifie_par",
                     "date_modification"}  # fmt: skip


class HeuresSupQuerySet(AbsenceQuerySet):
    """with_statut() and comptees() read as for absences (overtime D7, D10)."""


class HeuresSup(BaseModel):
    """An agent's overtime on one occasion (overtime D6 to D10, ADM-09): a day, a start and an
    end, the work done, and the authorisation given before it. An end at or before the start is
    on the next day. The bands are computed from the times, never stored (heures_sup.py). A
    validated entry is cancelled, never deleted."""

    module = "agents"

    agent = models.ForeignKey(
        Agent, verbose_name="agent", on_delete=models.PROTECT, related_name="heures_sup"
    )
    date = models.DateField("date", help_text="Le jour où le travail commence.")
    heure_debut = models.TimeField("heure de début")
    heure_fin = models.TimeField(
        "heure de fin", help_text="Le lendemain si elle ne suit pas l'heure de début."
    )
    travail = models.TextField("travail effectué")
    date_autorisation = models.DateField("date de l'autorisation", null=True, blank=True)
    autorise_par = models.CharField("autorisé par", max_length=150, blank=True)
    document = models.ForeignKey(
        "agents.Document",
        verbose_name="autorisation signée",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="heures_sup",
    )
    operation = models.OneToOneField(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        editable=False,
        related_name="heures_sup",
    )
    date_annulation = models.DateTimeField(
        "date de l'annulation", null=True, blank=True, editable=False
    )
    motif_annulation = models.TextField("motif de l'annulation", blank=True, editable=False)
    annule_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="annulées par",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="+",
    )

    objects = HeuresSupQuerySet.as_manager()

    class Meta:
        verbose_name = "heures supplémentaires"
        verbose_name_plural = "heures supplémentaires"
        ordering = ["-date", "-heure_debut", "-pk"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    date_annulation__isnull=True, motif_annulation="", annule_par__isnull=True
                )
                | (Q(date_annulation__isnull=False) & ~Q(motif_annulation="")),
                name="heuressup_annulation_complete",
                violation_error_message=ABSENCE_ANNULATION_INCOMPLETE,
            ),
        ]

    def __str__(self):
        matricule = self.agent.matricule if self.agent_id else "?"
        if not (self.date and self.heure_debut and self.heure_fin):
            return f"Heures supplémentaires — {matricule}"
        return (
            f"Heures supplémentaires du {fr(self.date)}, {self.heure_debut:%H:%M} à "
            f"{self.heure_fin:%H:%M} — {matricule}"
        )

    @property
    def debut(self) -> datetime:
        """The start, in local time without a zone: Kinshasa has no daylight saving."""
        return datetime.combine(self.date, self.heure_debut)

    @property
    def fin(self) -> datetime:
        jours = 1 if self.heure_fin <= self.heure_debut else 0
        return datetime.combine(self.date + timedelta(days=jours), self.heure_fin)

    @property
    def minutes(self) -> int:
        return int((self.fin - self.debut).total_seconds() // 60)

    @property
    def statut(self) -> str:
        """As for an absence: cancelled, else the operation's."""
        if "_statut" in self.__dict__:
            return self.__dict__["_statut"]
        if self.date_annulation is not None:
            return StatutAbsence.ANNULEE
        return self.operation.statut

    @statut.setter
    def statut(self, value: str) -> None:
        self.__dict__["_statut"] = value

    def check_saisie(self, errors: dict[str, list[str]]) -> None:
        """D7, D9: what does not depend on the agent."""
        if not (self.date and self.heure_debut and self.heure_fin):
            return
        for champ in ("heure_debut", "heure_fin"):
            heure = getattr(self, champ)
            if heure.minute % HEURES_PAS or heure.second or heure.microsecond:
                errors.setdefault(champ, []).append(HEURES_PAR_QUART)
        if self.minutes > HEURES_MAX * 60:
            errors.setdefault("heure_fin", []).append(HEURES_TROP_LONGUES)
        if self.fin > timezone.localtime().replace(tzinfo=None):
            errors.setdefault("date", []).append(HEURES_FUTURES)
        if self.date_autorisation and self.date_autorisation > self.date:
            errors.setdefault("date_autorisation", []).append(HEURES_AUTORISATION_TARDIVE)

    def check_agent(self, errors: dict[str, list[str]]) -> None:
        """D7, D8: no overlap, in service and not absent on the day the work starts."""
        un_jour = timedelta(days=1)
        autres = HeuresSup.objects.filter(
            agent_id=self.agent_id, date__gte=self.date - un_jour, date__lte=self.date + un_jour
        ).comptees()
        for autre in autres.exclude(pk=self.pk):
            if autre.debut < self.fin and self.debut < autre.fin:
                errors.setdefault("heure_debut", []).append(HEURES_CHEVAUCHENT.format(
                    jour=fr(autre.date), debut=f"{autre.heure_debut:%H:%M}",
                    fin=f"{autre.heure_fin:%H:%M}"))  # fmt: skip
                break
        if not couvert_par_contrats(self.agent_id, self.date, self.date):
            errors.setdefault("date", []).append(HEURES_HORS_CONTRAT)
        check_apres_sortie(self, self.date, "date", errors)
        if self.agent.suspension_au(self.date) is not None:
            errors.setdefault("date", []).append(HEURES_SUSPENDU)
        absence = (
            Absence.objects.filter(agent_id=self.agent_id, date_debut__lte=self.date)
            .comptees()
            .with_fin_effective()
            .filter(fin_absence__gte=self.date)
            .select_related("type")
            .first()
        )
        if absence is not None:
            errors.setdefault("date", []).append(HEURES_ABSENT.format(
                type=absence.type.nom, debut=fr(absence.date_debut),
                fin=fr(absence.fin_absence)))  # fmt: skip

    def check_rules(self, update_fields=None) -> None:
        champs = set(update_fields or ())
        if champs and champs <= HEURES_ANNULATION:
            return  # heures_sup.annuler() checks
        errors: dict[str, list[str]] = {}
        if agent_change(self):
            errors["agent"] = [HEURES_AGENT_FIXED]
        if self.document_id and self.agent_id and self.document.agent_id != self.agent_id:
            errors["document"] = [HEURES_PIECE_AUTRE_AGENT]
        if self.pk is not None:
            check_operation_libre(self, errors)
            old = HeuresSup._base_manager.filter(pk=self.pk).select_related("operation").first()
            if old is not None and old.date_annulation is not None:
                errors.setdefault("__all__", []).append(HEURES_ANNULEES)
            elif old is not None and validee(old):
                errors.setdefault("__all__", []).append(HEURES_VALIDEES)
        self.check_saisie(errors)
        if not errors and self.agent_id and self.date and self.heure_debut and self.heure_fin:
            self.check_agent(errors)
        if errors:
            raise ValidationError(errors)

    def clean(self):
        super().clean()
        self.travail = (self.travail or "").strip()
        self.autorise_par = (self.autorise_par or "").strip()
        self.check_rules()

    def save(self, **kwargs):
        self.check_rules(kwargs.get("update_fields"))
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(HEURES_NEVER_DELETED)


SOLDE_ANNEE_HORS = "Une année de 2000 à {max}."
SOLDE_JOURS_HORS = "De -99,5 à 999,5 jours, par demi-journée."
SOLDE_MOTIF_REQUIS = "Indiquez d'où vient ce solde (reprise du registre, décision…)."
SOLDE_VALIDE = "Ce solde initial est validé : il ne change plus."
SOLDE_AGENT_FIXED = "Un solde initial ne peut pas passer à un autre agent."
SOLDE_NEVER_DELETED = (
    "Un solde initial n'est jamais supprimé : corrigez-le tant qu'il n'est pas validé."
)
SOLDE_UN_PAR_AGENT = "Cet agent a déjà un solde initial : corrigez-le."


class SoldeConge(BaseModel):
    """An agent's opening annual leave balance (annual leave D10): the days carried into a
    year, which replace what SyRH would compute for it; nothing before that year is
    computed. One per agent, through the validation circuit, never deleted."""

    module = "agents"

    agent = models.OneToOneField(
        Agent,
        verbose_name="agent",
        on_delete=models.PROTECT,
        related_name="solde_conge",
        error_messages={"unique": SOLDE_UN_PAR_AGENT},
    )
    annee = models.PositiveSmallIntegerField(
        "année", help_text="L'année dans laquelle ces jours sont reportés, au 1er janvier."
    )
    jours = models.DecimalField(
        "jours",
        max_digits=4,
        decimal_places=1,
        help_text="Jours restant au 1er janvier de l'année, par demi-journée ; négatif s'il "
        "a été pris d'avance.",
    )
    motif = models.TextField("motif")
    operation = models.ForeignKey(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="soldes_conge",
    )

    class Meta:
        verbose_name = "solde initial de congé"
        verbose_name_plural = "soldes initiaux de congé"
        ordering = ["agent__matricule"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(jours__gte=-99.5, jours__lte=999.5),
                name="soldeconge_jours_bornes",
                violation_error_message=SOLDE_JOURS_HORS,
            ),
            models.CheckConstraint(
                condition=Q(annee__gte=2000, annee__lte=2100),
                name="soldeconge_annee_bornes",
                violation_error_message=SOLDE_ANNEE_HORS.format(max=2100),
            ),
        ]

    def __str__(self):
        matricule = self.agent.matricule if self.agent_id else "?"
        return f"Solde initial {self.annee} : {self.jours} jours — {matricule}"

    def check_rules(self, update_fields=None) -> None:
        champs = set(update_fields or ())
        if champs and champs <= {"operation", "modifie_par", "date_modification"}:
            return  # attached to its operation (validation D13)
        errors: dict[str, list[str]] = {}
        if agent_change(self):
            errors["agent"] = [SOLDE_AGENT_FIXED]
        check_operation_libre(self, errors)
        if self.pk is not None:
            old = SoldeConge._base_manager.filter(pk=self.pk).select_related("operation").first()
            if old is not None and old.operation_id and validee(old):
                errors.setdefault("__all__", []).append(SOLDE_VALIDE)
        maximum = timezone.localdate().year + 1
        if self.annee is not None and not (2000 <= self.annee <= maximum):
            errors["annee"] = [SOLDE_ANNEE_HORS.format(max=maximum)]
        if self.jours is not None and (
            not (-99.5 <= self.jours <= 999.5) or (self.jours * 2) % 1 != 0
        ):
            errors["jours"] = [SOLDE_JOURS_HORS]
        if not (self.motif or "").strip():
            errors["motif"] = [SOLDE_MOTIF_REQUIS]
        if errors:
            raise ValidationError(errors)

    def clean(self):
        super().clean()
        self.motif = (self.motif or "").strip()
        self.check_rules()

    def save(self, **kwargs):
        self.check_rules(kwargs.get("update_fields"))
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(SOLDE_NEVER_DELETED)


RELEVE_PREMIER_JOUR = "Un relevé porte sur un mois : indiquez son premier jour."
RELEVE_EN_DOUBLE = "Ce mois a déjà un relevé."
RELEVE_FIGE = "Un relevé du mois ne se modifie pas et n'est jamais supprimé."


class ReleveAbsences(BaseModel):
    """One submission of a month's days of absence to pay (days of absence for pay D7 to D10),
    with its overtime since phase 5.6 (overtime D15).
    Its lines are frozen. A rejected statement is kept and marked `remplace` when its month is
    submitted again: one statement per month is not replaced."""

    module = "agents"

    mois = models.DateField("mois", help_text="Premier jour du mois.")
    operation = models.OneToOneField(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        related_name="releve_absences",
    )
    remplace = models.BooleanField("remplacé", default=False, editable=False)

    class Meta:
        verbose_name = "relevé du mois"
        verbose_name_plural = "relevés du mois"
        ordering = ["-mois", "-pk"]
        default_permissions = ("view",)
        permissions = [("soumettre_releve_absences", "Peut soumettre le relevé des absences")]
        constraints = [
            models.CheckConstraint(
                condition=Q(mois__day=1),
                name="releveabsences_premier_jour",
                violation_error_message=RELEVE_PREMIER_JOUR,
            ),
            models.UniqueConstraint(
                fields=["mois"],
                condition=Q(remplace=False),
                name="releveabsences_un_par_mois",
                violation_error_message=RELEVE_EN_DOUBLE,
            ),
        ]

    def __str__(self):
        return f"Relevé du mois {self.mois:%m/%Y}"

    def save(self, **kwargs):
        if not self._state.adding and set(kwargs.get("update_fields") or ()) != {"remplace"}:
            raise PermissionError(RELEVE_FIGE)
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(RELEVE_FIGE)


class LigneReleve(BaseModel):
    """An agent's days of one effect on pay for one month, as submitted (D7). A line whose month
    comes before its statement's is a correction, plus or minus days (D12)."""

    module = "agents"

    releve = models.ForeignKey(
        ReleveAbsences, verbose_name="relevé", on_delete=models.PROTECT, related_name="lignes"
    )
    agent = models.ForeignKey(
        Agent, verbose_name="agent", on_delete=models.PROTECT, related_name="lignes_releve"
    )
    mois = models.DateField("mois concerné")
    effet_paie = models.CharField("effet sur la paie", max_length=20)
    jours = models.SmallIntegerField("jours")
    calendaires = models.SmallIntegerField("jours calendaires")
    unite = models.ForeignKey(
        "referentiels.UniteOrganisationnelle",
        verbose_name="unité",
        on_delete=models.PROTECT,
        null=True,
        related_name="+",
    )
    absences = models.JSONField("absences", default=list, help_text="Type, premier et dernier jour")

    class Meta:
        verbose_name = "absences d'un relevé"
        verbose_name_plural = "absences des relevés"
        ordering = ["mois", "pk"]
        default_permissions = ("view",)
        constraints = [
            models.UniqueConstraint(
                fields=["releve", "agent", "mois", "effet_paie"], name="lignereleve_unique"
            ),
        ]

    def __str__(self):
        matricule = self.agent.matricule if self.agent_id else "?"
        return f"{matricule} {self.mois:%m/%Y} : {self.jours} jours"

    def save(self, **kwargs):
        if not self._state.adding:
            raise PermissionError(RELEVE_FIGE)
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(RELEVE_FIGE)


class LigneHeures(BaseModel):
    """An agent's overtime of one band for one month, in minutes, as submitted (overtime D15);
    signed when it corrects an earlier month (D16). Neither the work nor its document (D18)."""

    module = "agents"

    releve = models.ForeignKey(
        ReleveAbsences, verbose_name="relevé", on_delete=models.PROTECT, related_name="heures"
    )
    agent = models.ForeignKey(
        Agent, verbose_name="agent", on_delete=models.PROTECT, related_name="lignes_heures"
    )
    mois = models.DateField("mois concerné")
    tranche = models.CharField("tranche", max_length=10)
    minutes = models.IntegerField("minutes")
    unite = models.ForeignKey(
        "referentiels.UniteOrganisationnelle",
        verbose_name="unité",
        on_delete=models.PROTECT,
        null=True,
        related_name="+",
    )

    class Meta:
        verbose_name = "heures supplémentaires d'un relevé"
        verbose_name_plural = "heures supplémentaires des relevés"
        ordering = ["mois", "pk"]
        default_permissions = ("view",)
        constraints = [
            models.UniqueConstraint(
                fields=["releve", "agent", "mois", "tranche"], name="ligneheures_unique"
            ),
        ]

    def __str__(self):
        matricule = self.agent.matricule if self.agent_id else "?"
        return f"{matricule} {self.mois:%m/%Y} : {self.minutes} minutes"

    def save(self, **kwargs):
        if not self._state.adding:
            raise PermissionError(RELEVE_FIGE)
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(RELEVE_FIGE)


CLASSEMENT_DATE_PRISE = "Cet agent a déjà un classement à cette date."
CLASSEMENT_AGENT_FIXED = "Un classement ne peut pas passer à un autre agent."
CLASSEMENT_NEVER_DELETED = "Un classement n'est jamais supprimé : corrigez-le."
ECHELON_FERME = "L'échelon « {ref} » n'est pas ouvert le {jour}."
# Promotions D3 to D7.
CLASSEMENT_PAS_SUPERIEUR = (
    "Le nouveau classement doit être supérieur au précédent ({precedent}) : une catégorie, "
    "un grade ou un échelon plus élevé."
)
CLASSEMENT_PAS_DERNIER = (
    "Un changement de classement se place après le dernier classement de l'agent ({dernier})."
)
CLASSEMENT_EN_COURS = (
    "Un changement de classement de cet agent est déjà en cours ({encours}) : "
    "faites-le aboutir avant d'en saisir un autre."
)


def meme_grade(a, b) -> bool:
    """Whether two échelons belong to the same grade (promotions D2). A grade replaced at
    a date keeps its code, unique at any date (classification D3): moving to the new grid
    of the same grade is an advancement, not a promotion."""
    return a.grade.code == b.grade.code


def rang_echelon(echelon) -> tuple[int, int, int]:
    """Where an échelon stands in the grid: catégorie rank, grade rank, échelon number
    (promotions D3). A higher tuple is a higher classification."""
    grade = echelon.grade
    return (grade.categorie.rang, grade.rang, echelon.numero)


class Classement(ChangementCarriere, BaseModel):
    """An agent's grade and échelon, from a date (position history D1, D2, D4, D6).

    Only the échelon is stored; its grade and catégorie are read through it, so
    an échelon of another grade cannot be recorded (D4). A row applies until the
    agent's next row (D2).
    """

    module = "agents"

    agent = models.ForeignKey(
        Agent, verbose_name="agent", on_delete=models.PROTECT, related_name="classements"
    )
    echelon = models.ForeignKey(
        "referentiels.Echelon",
        verbose_name="échelon",
        on_delete=models.PROTECT,
        related_name="+",
        help_text="Le grade est celui de l'échelon.",
    )
    date_effet = models.DateField(
        "date d'effet",
        help_text="Premier jour où le classement s'applique ; il court jusqu'au suivant.",
    )
    # Promotions D1, D4: the decision behind a promotion or an advancement.
    reference_decision = models.CharField(
        "référence de la décision",
        max_length=100,
        blank=True,
        help_text="Obligatoire pour une promotion, facultative pour un avancement d'échelon.",
    )
    date_decision = models.DateField("date de la décision", null=True, blank=True)
    operation = models.ForeignKey(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="classements",
        help_text="Vide pour les lignes saisies avant le circuit de validation.",
    )  # validation workflow D12
    pieces_jointes = GenericRelation(
        "agents.PieceJointe", content_type_field="content_type", object_id_field="objet_id"
    )  # documents on events D6

    class Meta:
        verbose_name = "classement"
        verbose_name_plural = "classements"
        ordering = ["agent", "date_effet"]  # D7
        default_permissions = NO_DELETE
        constraints = [
            models.UniqueConstraint(
                fields=["agent", "date_effet"],
                name="classement_un_par_date",
                violation_error_message=CLASSEMENT_DATE_PRISE,
            ),
            decision_complete("classement"),  # promotions D4
        ]

    def __str__(self):
        echelon = str(self.echelon) if self.echelon_id else "?"
        matricule = self.agent.matricule if self.agent_id else "?"
        debut = fr(self.date_effet) if self.date_effet else "?"
        return f"{echelon} depuis le {debut} — {matricule}"

    @property
    def grade(self):
        return self.echelon.grade

    @property
    def evenement(self) -> str | None:
        """The event kind of this row, from the agent's history (documents on events D7)."""
        from .evenements import evenement_de

        return evenement_de(self).evenement

    @property
    def date_evenement(self) -> date:
        return self.date_effet

    # Promotions D3 to D7, in ChangementCarriere.
    select_precedent = ("echelon__grade__categorie",)
    pas_dernier = CLASSEMENT_PAS_DERNIER
    en_cours = CLASSEMENT_EN_COURS

    @property
    def types_changement(self) -> tuple[str, ...]:
        from apps.validations.models import CHANGEMENTS_CLASSEMENT

        return CHANGEMENTS_CLASSEMENT

    def libelle_en_cours(self, row) -> str:
        return f"{row.echelon} au {fr(row.date_effet)}"

    def genre_changement(self) -> str | None:
        """Promotion when the grade differs from the previous row's, Avancement
        otherwise, None without a previous row (promotions D2, D8)."""
        from apps.validations.models import TypeOperation

        precedent = self.precedent()
        if precedent is None or not self.echelon_id:
            return None
        if not meme_grade(precedent.echelon, self.echelon):
            return TypeOperation.PROMOTION
        return TypeOperation.AVANCEMENT

    def decision_requise(self, changement: bool) -> str | None:
        from apps.validations.models import TypeOperation

        promotion = changement and self.genre_changement() == TypeOperation.PROMOTION
        return DECISION_REQUISE if promotion else None

    def check_changement(self, errors: dict[str, list[str]]) -> None:
        """Promotions D3, D6, D7, for a promotion or an advancement only."""
        if not self.echelon_id:
            return
        self.check_suite(errors)
        precedent = self.precedent()
        if precedent is not None and rang_echelon(self.echelon) <= rang_echelon(precedent.echelon):
            errors.setdefault("echelon", []).append(
                CLASSEMENT_PAS_SUPERIEUR.format(precedent=precedent.echelon)
            )

    def check_rules(self, rattachement: bool = False) -> None:
        """Échelon open on the date, date under contract, agent fixed (D9, D10, D14);
        a promotion or an advancement also follows promotions D3 to D7.

        An échelon opens and closes within its grade, so an open échelon has an
        open grade.
        """
        errors: dict[str, list[str]] = {}
        check_open(self, "echelon", ECHELON_FERME, str, errors)
        check_under_contract(self, errors)
        if agent_change(self):
            errors["agent"] = [CLASSEMENT_AGENT_FIXED]
        check_operation_libre(self, errors)
        # Attaching a saved row to its operation changes nothing it records.
        changement = not rattachement and self.est_changement()
        if changement:
            self.check_changement(errors)
        self.check_decision(changement, errors)
        check_apres_sortie(self, self.date_effet, "date_effet", errors)  # exit D7
        if errors:
            raise ValidationError(errors)

    def clean(self):
        super().clean()
        self.check_rules()

    def save(self, **kwargs):
        self.check_rules(rattachement=list(kwargs.get("update_fields") or []) == ["operation"])
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(CLASSEMENT_NEVER_DELETED)


# Capital letters, digits, spaces and dashes, 5 to 34 characters, starting and
# ending with a letter or digit (bank account D7, Q36). Python and PostgreSQL
# both read it.
NUMERO_PATTERN = r"^[A-Z0-9][A-Z0-9 -]{3,32}[A-Z0-9]$"
NUMERO_HELP = "Lettres, chiffres, espaces et tirets, de 5 à 34 caractères."
NUMERO_PRIS = "Ce numéro de compte appartient déjà à un autre agent dans cette banque."
COMPTE_DATE_PRISE = "Cet agent a déjà un compte bancaire à cette date."
COMPTE_AGENT_FIXED = "Un compte bancaire ne peut pas passer à un autre agent."
COMPTE_NEVER_DELETED = "Un compte bancaire n'est jamais supprimé : enregistrez le suivant."
COMPTE_FIGE = "Un compte bancaire validé ne change plus : enregistrez le nouveau compte, à sa date."
COMPTE_RETIRE = "Cette saisie a été retirée."
BANQUE_FERMEE = "La banque « {ref} » n'est pas ouverte le {jour}."


class CompteBancaire(BaseModel):
    """The bank account an agent is paid into, from a date (bank account D1 to D5).

    Only the effective date is stored: a row applies until the agent's next row
    (D2). A bank and number belong to one agent only (D8). Pay data: its audit
    entries are seen by the pay profiles only (D15).

    It counts once its operation is validated, and no longer changes then (bank transfer D1 to
    D4, specs/2026-12-16-bank-transfer). Written through apps.agents.comptes only.
    """

    module = "paie"

    agent = models.ForeignKey(
        Agent, verbose_name="agent", on_delete=models.PROTECT, related_name="comptes_bancaires"
    )
    banque = models.ForeignKey(
        "referentiels.Banque", verbose_name="banque", on_delete=models.PROTECT, related_name="+"
    )
    # Wider than the 34 allowed, so that the format rule alone reports a long number.
    numero = models.CharField("numéro de compte", max_length=40, help_text=NUMERO_HELP)
    date_effet = models.DateField(
        "date d'effet",
        help_text="Premier jour où la paie est versée sur ce compte ; il court jusqu'au suivant.",
    )
    # None: recorded before the accounts went through the circuit (bank transfer D2).
    operation = models.OneToOneField(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="compte_bancaire",
    )
    retire = models.BooleanField("retiré", default=False, editable=False)

    class Meta:
        verbose_name = "compte bancaire"
        verbose_name_plural = "comptes bancaires"
        ordering = ["agent", "date_effet"]  # D5
        default_permissions = NO_DELETE
        constraints = [
            models.UniqueConstraint(
                fields=["agent", "date_effet"],
                condition=Q(retire=False),
                name="compte_bancaire_un_par_date",
                violation_error_message=COMPTE_DATE_PRISE,
            ),
            models.CheckConstraint(
                condition=Q(numero__regex=NUMERO_PATTERN),
                name="compte_bancaire_numero_valide",
                violation_error_message=NUMERO_HELP,
            ),
            ExclusionConstraint(
                name="compte_bancaire_un_seul_agent",
                expressions=[
                    ("banque", RangeOperators.EQUAL),
                    ("numero", RangeOperators.EQUAL),
                    ("agent", RangeOperators.NOT_EQUAL),
                ],
                condition=Q(retire=False),
                violation_error_message=NUMERO_PRIS,
            ),
        ]

    def __str__(self):
        banque = self.banque.code if self.banque_id else "?"
        matricule = self.agent.matricule if self.agent_id else "?"
        debut = fr(self.date_effet) if self.date_effet else "?"
        return f"{banque} — {self.numero or '?'} depuis le {debut} — {matricule}"

    def normalise(self) -> None:
        if self.numero:
            self.numero = self.numero.strip().upper()

    def check_rules(self) -> None:
        """Number format and owner, bank open on the date, agent fixed (D7 to D9, D13)."""
        errors: dict[str, list[str]] = {}
        if self.retire:  # withdrawn: its values no longer matter
            self._verifier_fige(errors)
            if errors:
                raise ValidationError(errors)
            return
        if self.numero:
            if not re.fullmatch(NUMERO_PATTERN, self.numero):
                errors["numero"] = [NUMERO_HELP]
            elif self.banque_id and self.agent_id:
                held = type(self)._base_manager.filter(
                    banque_id=self.banque_id, numero=self.numero, retire=False
                )
                if held.exclude(agent_id=self.agent_id).exists():
                    errors["numero"] = [NUMERO_PRIS]
        check_open(self, "banque", BANQUE_FERMEE, lambda banque: banque.code, errors)
        if agent_change(self):
            errors["agent"] = [COMPTE_AGENT_FIXED]
        check_operation_libre(self, errors)
        self._verifier_fige(errors)
        if errors:
            raise ValidationError(errors)

    def _verifier_fige(self, errors: dict[str, list[str]]) -> None:
        """Bank transfer D3, D4: a validated or withdrawn account takes no change."""
        if self.pk is None:
            return
        old = type(self)._base_manager.filter(pk=self.pk).select_related("operation").first()
        if old is None:
            return
        if old.retire:
            errors.setdefault("__all__", []).append(COMPTE_RETIRE)
        elif validee(old) and any(
            getattr(old, champ) != getattr(self, champ)
            for champ in ("banque_id", "numero", "date_effet", "operation_id", "retire")
        ):
            errors.setdefault("__all__", []).append(COMPTE_FIGE)

    def clean(self):
        super().clean()
        self.normalise()
        self.check_rules()

    def save(self, **kwargs):
        self.normalise()
        self.check_rules()
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(COMPTE_NEVER_DELETED)


CNSS_PATTERN = r"^(?=.*[0-9])[A-Z0-9][A-Z0-9 ./-]{1,28}[A-Z0-9]$"
CNSS_HELP = (
    "Lettres, chiffres, espaces, points, barres et tirets, de 3 à 30 caractères, dont un chiffre."
)
CNSS_PRIS = "Ce numéro CNSS appartient déjà à un autre agent."
CNSS_UNIQUE = "Cet agent a déjà un numéro CNSS : corrigez-le."
CNSS_AGENT_FIXED = "Un numéro CNSS ne peut pas passer à un autre agent."
CNSS_FUTURE = "La date d'affiliation ne peut pas être dans le futur."
CNSS_NEVER_DELETED = "Un numéro CNSS n'est jamais supprimé : corrigez-le."


class AffiliationCNSS(BaseModel):
    """An agent's affiliation to the social security (deductions D1 to D3,
    specs/2026-12-15-deductions). Without one, the affiliation is pending and the agent's
    share is zero. Pay data, as the bank accounts."""

    module = "paie"

    agent = models.OneToOneField(
        Agent, verbose_name="agent", on_delete=models.PROTECT, related_name="affiliation_cnss",
        error_messages={"unique": CNSS_UNIQUE},
    )  # fmt: skip
    # Wider than the 30 allowed, so that the format rule alone reports a long number.
    numero = models.CharField(
        "numéro CNSS", max_length=40, unique=True, help_text=CNSS_HELP,
        error_messages={"unique": CNSS_PRIS},
    )  # fmt: skip
    date_affiliation = models.DateField(
        "date d'affiliation",
        help_text=(
            "Affilié le 1er du mois ou dès son entrée en service, l'agent cotise ce mois-là ; "
            "sinon, dès le mois suivant."
        ),
    )

    class Meta:
        verbose_name = "affiliation à la CNSS"
        verbose_name_plural = "affiliations à la CNSS"
        ordering = ["agent__matricule"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(numero__regex=CNSS_PATTERN),
                name="affiliation_cnss_numero_valide",
                violation_error_message=CNSS_HELP,
            ),
        ]

    def __str__(self):
        matricule = self.agent.matricule if self.agent_id else "?"
        debut = fr(self.date_affiliation) if self.date_affiliation else "?"
        return f"CNSS {self.numero or '?'} depuis le {debut} — {matricule}"

    def normalise(self) -> None:
        self.numero = " ".join((self.numero or "").split()).upper()

    def check_rules(self) -> None:
        errors: dict[str, list[str]] = {}
        autres = type(self)._base_manager.exclude(pk=self.pk)
        if self.numero:
            if not re.fullmatch(CNSS_PATTERN, self.numero):
                errors["numero"] = [CNSS_HELP]
            elif autres.filter(numero=self.numero).exists():
                errors["numero"] = [CNSS_PRIS]
        if self.agent_id and autres.filter(agent_id=self.agent_id).exists():
            errors["agent"] = [CNSS_UNIQUE]
        elif agent_change(self):
            errors["agent"] = [CNSS_AGENT_FIXED]
        if isinstance(self.date_affiliation, date) and self.date_affiliation > timezone.localdate():
            errors["date_affiliation"] = [CNSS_FUTURE]
        check_apres_sortie(self, self.date_affiliation, "date_affiliation", errors)
        if errors:
            raise ValidationError(errors)

    def clean(self):
        super().clean()
        self.normalise()
        self.check_rules()

    def save(self, **kwargs):
        self.normalise()
        self.check_rules()
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(CNSS_NEVER_DELETED)


# Scanned supporting documents (document storage D1 to D6, D11, D17).
DOCUMENT_TYPES_MIME = (
    ("application/pdf", "PDF"),
    ("image/jpeg", "JPEG"),
    ("image/png", "PNG"),
)
TYPE_DOCUMENT_FERME = "Le type de pièce « {ref} » n'est pas ouvert le {jour}."
DOCUMENT_FIXE = "Une pièce déposée ne peut pas être modifiée : retirez-la et déposez-la à nouveau."
DOCUMENT_DOUBLON = "Ce fichier est déjà déposé pour cet agent avec ce type de pièce."
DOCUMENT_NEVER_DELETED = "Une pièce n'est jamais supprimée : retirez-la."
DEJA_RETIRE = "Cette pièce est déjà retirée."
MOTIF_COURT = "Indiquez le motif du retrait, en 10 caractères au moins."
RETRAIT_INCOHERENT = "Une pièce retirée a un motif et une date de retrait ; une autre n'en a pas."
MOTIF_MIN = 10
# Fields set at upload, never changed afterwards (D2).
DOCUMENT_FIXED_FIELDS = (
    "agent_id", "type_document_id", "fichier", "nom_original", "type_mime", "taille",
    "empreinte", "date_document",
)  # fmt: skip


EPOUX_EXCLU = "L'époux d'une agente n'est pas pris en compte comme dépendant."
CONJOINT_UNIQUE = (
    "Cet agent a déjà une épouse à charge : enregistrez d'abord la fin de sa qualité de dépendante."
)
MARIAGE_AVANT_FIN = "Le mariage ne peut pas précéder la fin de la précédente union ({jour})."
CONJOINT_AGENT_FIXED = "Une épouse ne peut pas passer à un autre agent."
CONJOINT_NEVER_DELETED = "Une épouse n'est jamais supprimée : corrigez-la."
MARIAGE_FUTUR = "La date du mariage ne peut pas être dans le futur."
MARIAGE_AVANT_NAISSANCE = "Le mariage ne peut pas précéder la naissance de {qui}."

ENFANT_DOUBLON = "Cet enfant est déjà enregistré pour l'agent {matricule}."
ENFANT_AGE_LIMITE = "Un enfant de {n} ans révolus n'est plus à charge."
ENFANT_AVANT_AGENT = "La naissance de l'enfant ne peut pas précéder celle de l'agent."
ENFANT_AGENT_FIXED = "Un enfant ne peut pas passer à un autre agent."
ENFANT_NEVER_DELETED = "Un enfant n'est jamais supprimé : corrigez-le."

FIN_UN_DEPENDANT = "Indiquez l'épouse ou l'enfant dont la qualité de dépendant prend fin."
FIN_MOTIF_EPOUSE = "Le mariage d'un enfant ne concerne pas une épouse."
FIN_MOTIF_ENFANT = "Un divorce ne concerne pas un enfant."
FIN_AUTRE_AGENT = "Ce dépendant n'appartient pas à cet agent."
FIN_NON_VALIDE = "Ce dépendant n'est pas encore validé : corrigez ou laissez sa saisie."
FIN_DEJA = "La fin de la qualité de dépendant est déjà enregistrée pour ce dépendant."
FIN_FUTURE = "La date de fin ne peut pas être dans le futur."
FIN_AVANT_DEBUT = "La date de fin ne peut pas précéder {debut} ({jour})."
FIN_FIXE = "Une fin de qualité de dépendant ne change ni d'agent ni de dépendant."
FIN_NEVER_DELETED = "Une fin de qualité de dépendant n'est jamais supprimée : corrigez-la."


class Conjoint(BaseModel):
    """An agent's wife, recorded on a marriage certificate (wife D1 to D4, ADM-12).

    Refused for a female agent: her husband is never a dependant. One wife per
    agent until phase 2.14 records the end of the status. A dependant only once
    her Mariage operation is validated (validation workflow D14). Never deleted.
    """

    module = "agents"

    agent = models.ForeignKey(
        Agent, verbose_name="agent", on_delete=models.PROTECT, related_name="conjoints"
    )
    nom = models.CharField("nom", max_length=100)
    postnom = models.CharField("postnom", max_length=100, blank=True)
    prenom = models.CharField("prénom", max_length=100, blank=True)
    date_naissance = models.DateField("date de naissance")
    lieu_naissance = models.CharField("lieu de naissance", max_length=150)
    date_mariage = models.DateField(
        "date du mariage", help_text="Telle qu'elle figure sur l'acte de mariage."
    )
    operation = models.ForeignKey(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="conjoints",
    )  # validation workflow D12
    pieces_jointes = GenericRelation(
        "agents.PieceJointe", content_type_field="content_type", object_id_field="objet_id"
    )  # documents on events D6

    class Meta:
        verbose_name = "épouse"
        verbose_name_plural = "épouses"
        ordering = ["agent", "date_mariage"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(nom__regex=r"\S") & Q(lieu_naissance__regex=r"\S"),
                name="conjoint_nom_renseigne",
                violation_error_message="Le nom et le lieu de naissance sont obligatoires.",
            ),
            models.CheckConstraint(
                condition=Q(date_mariage__gte=F("date_naissance")),
                name="conjoint_mariage_apres_naissance",
                violation_error_message=MARIAGE_AVANT_NAISSANCE.format(qui="l'épouse"),
            ),
            models.CheckConstraint(
                condition=Q(date_naissance__gte=EARLIEST_BIRTH),
                name="conjoint_naissance_apres_1900",
                violation_error_message="La date de naissance doit être après 1900.",
            ),
        ]  # fmt: skip

    def __str__(self):
        noms = " ".join(part for part in (self.nom, self.postnom, self.prenom) if part)
        matricule = self.agent.matricule if self.agent_id else "?"
        return f"{noms}, épouse de {matricule}"

    @property
    def evenement(self) -> str | None:
        """Always a Mariage (wife D5)."""
        from apps.referentiels.models import Evenement

        return Evenement.MARIAGE

    @property
    def date_evenement(self) -> date:
        return self.date_mariage

    def normalise(self) -> None:
        for name in ("nom", "postnom", "prenom", "lieu_naissance"):
            setattr(self, name, " ".join((getattr(self, name) or "").split()))

    def check_rules(self) -> None:
        """A female agent's husband, a second wife, the dates, the agent fixed, frozen
        while submitted (D2 to D4, validation D16)."""
        errors: dict[str, list[str]] = {}
        agent = self.agent if self.agent_id else None
        today = timezone.localdate()
        if agent is not None and agent.sexe == Agent.Sexe.FEMININ:
            errors["agent"] = [EPOUX_EXCLU]
        elif agent is not None:
            # End of dependant status D10: a new wife once every earlier one has ended.
            others = type(self)._base_manager.filter(agent_id=self.agent_id)
            if self.pk is not None:
                others = others.exclude(pk=self.pk)
            fins = FinDependance._base_manager.filter(conjoint__in=others).filter(VALIDEE)
            if others.exclude(fin__in=fins).exists():
                errors["agent"] = [CONJOINT_UNIQUE]
            else:
                derniere = max((f.date_fin for f in fins), default=None)
                if (derniere and isinstance(self.date_mariage, date)
                        and self.date_mariage < derniere):  # fmt: skip
                    errors.setdefault("date_mariage", []).append(
                        MARIAGE_AVANT_FIN.format(jour=fr(derniere))
                    )
        naissance, mariage = self.date_naissance, self.date_mariage
        if isinstance(naissance, date) and naissance > today:
            errors["date_naissance"] = [BIRTH_FUTURE]
        if isinstance(mariage, date):
            if mariage > today:
                errors.setdefault("date_mariage", []).append(MARIAGE_FUTUR)
            elif isinstance(naissance, date) and mariage < naissance:
                errors.setdefault("date_mariage", []).append(
                    MARIAGE_AVANT_NAISSANCE.format(qui="l'épouse")
                )
            elif agent is not None and mariage < agent.date_naissance:
                errors.setdefault("date_mariage", []).append(
                    MARIAGE_AVANT_NAISSANCE.format(qui="l'agent")
                )
        if agent_change(self):
            errors["agent"] = [CONJOINT_AGENT_FIXED]
        check_operation_libre(self, errors)
        check_apres_sortie(self, self.date_mariage, "date_mariage", errors)  # exit D7
        if errors:
            raise ValidationError(errors)

    def clean(self):
        super().clean()
        self.normalise()
        self.check_rules()

    def save(self, **kwargs):
        self.normalise()
        self.check_rules()
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(CONJOINT_NEVER_DELETED)


class Enfant(BaseModel):
    """A child of an agent, male or female, recorded on a birth certificate (children
    D1 to D5, ADM-13).

    No maximum number (ADM-17, Q34); a child is recorded once, under one parent
    (D2). A dependant only once its Naissance operation is validated (validation
    workflow D14). Never deleted.
    """

    module = "agents"

    Sexe = Agent.Sexe

    agent = models.ForeignKey(
        Agent, verbose_name="agent", on_delete=models.PROTECT, related_name="enfants"
    )
    nom = models.CharField("nom", max_length=100)
    postnom = models.CharField("postnom", max_length=100, blank=True)
    prenom = models.CharField("prénom", max_length=100, blank=True)
    sexe = models.CharField("sexe", max_length=1, choices=Agent.Sexe.choices)
    date_naissance = models.DateField(
        "date de naissance", help_text="Telle qu'elle figure sur l'acte de naissance."
    )
    lieu_naissance = models.CharField("lieu de naissance", max_length=150)
    operation = models.ForeignKey(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="enfants",
    )  # validation workflow D12
    pieces_jointes = GenericRelation(
        "agents.PieceJointe", content_type_field="content_type", object_id_field="objet_id"
    )  # documents on events D6

    class Meta:
        verbose_name = "enfant"
        verbose_name_plural = "enfants"
        ordering = ["agent", "date_naissance", "id"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(nom__regex=r"\S") & Q(lieu_naissance__regex=r"\S"),
                name="enfant_nom_renseigne",
                violation_error_message="Le nom et le lieu de naissance sont obligatoires.",
            ),
            models.CheckConstraint(
                condition=Q(date_naissance__gte=EARLIEST_BIRTH),
                name="enfant_naissance_apres_1900",
                violation_error_message="La date de naissance doit être après 1900.",
            ),
            models.CheckConstraint(
                condition=Q(sexe__in=["M", "F"]),
                name="enfant_sexe_valide",
                violation_error_message="Le sexe est masculin ou féminin.",
            ),
        ]  # fmt: skip

    def __str__(self):
        noms = " ".join(part for part in (self.nom, self.postnom, self.prenom) if part)
        matricule = self.agent.matricule if self.agent_id else "?"
        return f"{noms}, enfant de {matricule}"

    @property
    def evenement(self) -> str | None:
        """Always a Naissance (children D6)."""
        from apps.referentiels.models import Evenement

        return Evenement.NAISSANCE

    @property
    def date_evenement(self) -> date:
        return self.date_naissance

    def normalise(self) -> None:
        for name in ("nom", "postnom", "prenom", "lieu_naissance"):
            setattr(self, name, " ".join((getattr(self, name) or "").split()))

    def doublon(self) -> "Enfant | None":
        """The same child already recorded under any agent (D2): same names and
        birth date, ignoring case; spaces are collapsed by normalise()."""
        if not (self.nom and isinstance(self.date_naissance, date)):
            return None
        rows = type(self)._base_manager.filter(
            nom__iexact=self.nom, postnom__iexact=self.postnom or "",
            prenom__iexact=self.prenom or "", date_naissance=self.date_naissance,
        ).select_related("agent")  # fmt: skip
        if self.pk is not None:
            rows = rows.exclude(pk=self.pk)
        return rows.first()

    def check_rules(self) -> None:
        """Recorded once, the dates, the age limit, the agent fixed, frozen while
        submitted (D2 to D5, validation D16)."""
        from apps.referentiels.models import Cle, Parametre, ParametreManquant

        from .durees import age_au

        errors: dict[str, list[str]] = {}
        agent = self.agent if self.agent_id else None
        today = timezone.localdate()
        naissance = self.date_naissance
        if isinstance(naissance, date):
            if naissance > today:
                errors["date_naissance"] = [BIRTH_FUTURE]
            elif agent is not None and naissance < agent.date_naissance:
                errors["date_naissance"] = [ENFANT_AVANT_AGENT]
            elif self._state.adding:
                try:
                    limite = Parametre.valeur_au(Cle.AGE_LIMITE_ENFANT, today)
                except ParametreManquant:
                    limite = None
                if limite is not None and age_au(naissance, today) >= limite:
                    errors["date_naissance"] = [ENFANT_AGE_LIMITE.format(n=limite)]
        autre = self.doublon()
        if autre is not None:
            message = ENFANT_DOUBLON.format(matricule=autre.agent.matricule)
            errors.setdefault("nom", []).append(message)
        if agent_change(self):
            errors["agent"] = [ENFANT_AGENT_FIXED]
        check_operation_libre(self, errors)
        check_apres_sortie(self, self.date_naissance, "date_naissance", errors)  # exit D7
        if errors:
            raise ValidationError(errors)

    def clean(self):
        super().clean()
        self.normalise()
        self.check_rules()

    def save(self, **kwargs):
        self.normalise()
        self.check_rules()
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(ENFANT_NEVER_DELETED)


class FinDependance(BaseModel):
    """The end of a wife's or a child's dependant status: death, divorce, a child's
    marriage (end of dependant status D1 to D5, ADM-15).

    One per dependant, once it is validated; under the validation workflow like
    every event. A child reaching the age limit needs no entry (D9). Never deleted.
    """

    module = "agents"

    class Motif(models.TextChoices):
        DECES = "deces", "Décès"
        DIVORCE = "divorce", "Divorce"
        MARIAGE_ENFANT = "mariage_enfant", "Mariage de l'enfant"

    # D5: the piece each cause requires, fixed in code.
    PIECE_DU_MOTIF = {Motif.DECES: "ADC", Motif.DIVORCE: "JDV", Motif.MARIAGE_ENFANT: "AMA"}

    agent = models.ForeignKey(
        Agent, verbose_name="agent", on_delete=models.PROTECT, related_name="fins_dependance"
    )
    conjoint = models.OneToOneField(
        Conjoint, verbose_name="épouse", on_delete=models.PROTECT, null=True, blank=True,
        related_name="fin",
    )  # fmt: skip
    enfant = models.OneToOneField(
        Enfant, verbose_name="enfant", on_delete=models.PROTECT, null=True, blank=True,
        related_name="fin",
    )  # fmt: skip
    motif = models.CharField("motif", max_length=20, choices=Motif.choices)
    date_fin = models.DateField(
        "date de fin", help_text="Date du décès, du jugement de divorce ou du mariage."
    )
    operation = models.ForeignKey(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="fins_dependance",
    )  # validation workflow D12
    pieces_jointes = GenericRelation(
        "agents.PieceJointe", content_type_field="content_type", object_id_field="objet_id"
    )  # documents on events D6

    class Meta:
        verbose_name = "fin de qualité de dépendant"
        verbose_name_plural = "fins de qualité de dépendant"
        ordering = ["agent", "date_fin", "id"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(conjoint__isnull=False, enfant__isnull=True)
                | Q(conjoint__isnull=True, enfant__isnull=False),
                name="fin_un_dependant",
                violation_error_message=FIN_UN_DEPENDANT,
            ),
            models.CheckConstraint(
                condition=Q(motif__in=["deces", "divorce", "mariage_enfant"]),
                name="fin_motif_valide",
                violation_error_message="Motif de fin inconnu.",
            ),
            models.CheckConstraint(
                condition=~Q(motif="divorce", conjoint__isnull=True),
                name="fin_divorce_epouse",
                violation_error_message=FIN_MOTIF_ENFANT,
            ),
            models.CheckConstraint(
                condition=~Q(motif="mariage_enfant", enfant__isnull=True),
                name="fin_mariage_enfant",
                violation_error_message=FIN_MOTIF_EPOUSE,
            ),
        ]  # fmt: skip

    @property
    def dependant(self) -> "Conjoint | Enfant | None":
        if self.conjoint_id:
            return self.conjoint
        return self.enfant if self.enfant_id else None

    def __str__(self):
        dependant = self.dependant
        return f"Fin de qualité de dépendant : {dependant} ({self.get_motif_display().lower()})"

    @property
    def evenement(self) -> str | None:
        """Always a Fin de qualité de dépendant (D6)."""
        from apps.referentiels.models import Evenement

        return Evenement.FIN_DEPENDANCE

    @property
    def date_evenement(self) -> date:
        return self.date_fin

    @property
    def piece_exigee(self) -> str:
        """The code of the piece the cause requires (D5)."""
        return self.PIECE_DU_MOTIF.get(self.motif, "")

    def check_rules(self) -> None:
        """The cause allowed, the dependant of this agent and validated, one end each,
        the dates, fixed links, frozen while submitted (D2 to D4, validation D16)."""
        errors: dict[str, list[str]] = {}
        dependant = self.dependant
        champ = "conjoint" if self.conjoint_id else "enfant"
        if dependant is None or (self.conjoint_id and self.enfant_id):
            errors["__all__"] = [FIN_UN_DEPENDANT]
        else:
            if self.motif == self.Motif.DIVORCE and self.enfant_id:
                errors["motif"] = [FIN_MOTIF_ENFANT]
            elif self.motif == self.Motif.MARIAGE_ENFANT and self.conjoint_id:
                errors["motif"] = [FIN_MOTIF_EPOUSE]
            if self.agent_id and dependant.agent_id != self.agent_id:
                errors[champ] = [FIN_AUTRE_AGENT]
            elif not validee(dependant):
                errors[champ] = [FIN_NON_VALIDE]
            else:
                autres = type(self)._base_manager.filter(**{f"{champ}_id": dependant.pk})
                if self.pk is not None:
                    autres = autres.exclude(pk=self.pk)
                if autres.exists():
                    errors[champ] = [FIN_DEJA]
            fin = self.date_fin
            if isinstance(fin, date):
                if fin > timezone.localdate():
                    errors["date_fin"] = [FIN_FUTURE]
                else:
                    debut, quoi = (
                        (dependant.date_mariage, "le mariage") if self.conjoint_id
                        else (dependant.date_naissance, "la naissance")
                    )  # fmt: skip
                    if fin < debut:
                        errors["date_fin"] = [FIN_AVANT_DEBUT.format(debut=quoi, jour=fr(debut))]
        if self.pk is not None:
            old = type(self)._base_manager.filter(pk=self.pk).values(
                "agent_id", "conjoint_id", "enfant_id"
            ).first()  # fmt: skip
            now = {"agent_id": self.agent_id, "conjoint_id": self.conjoint_id,
                   "enfant_id": self.enfant_id}  # fmt: skip
            if old is not None and old != now:
                errors["__all__"] = [*errors.get("__all__", []), FIN_FIXE]
        check_operation_libre(self, errors)
        check_apres_sortie(self, self.date_fin, "date_fin", errors)  # exit D7
        if errors:
            raise ValidationError(errors)

    def clean(self):
        super().clean()
        self.check_rules()

    def save(self, **kwargs):
        self.check_rules()
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(FIN_NEVER_DELETED)


def chemin_document(instance, filename) -> str:
    """documents/<yyyy>/<mm>/<uuid>, never the original name (D4)."""
    now = timezone.now()
    return f"documents/{now:%Y}/{now:%m}/{uuid.uuid4().hex}"


class DocumentQuerySet(BaseQuerySet):
    def lisibles_par(self, user) -> "DocumentQuerySet":
        """Documents a user may read: any non-confidential type, a confidential one
        only through one of its groups; everything for a superuser (D14)."""
        if user.is_superuser:
            return self
        return self.filter(
            Q(type_document__confidentiel=False)
            | Q(type_document__groupes_autorises__in=user.groups.all())
        ).distinct()


class Document(BaseModel):
    """One scanned supporting document of an agent's file (document storage D1).

    The file is encrypted on disk (D7); the row keeps what was checked at upload,
    which never changes (D2). A wrong upload is retired with a reason, never
    deleted (D17). Phase 2.7 links events to these rows.
    """

    module = "agents"

    agent = models.ForeignKey(
        Agent, verbose_name="agent", on_delete=models.PROTECT, related_name="documents"
    )
    type_document = models.ForeignKey(
        "referentiels.TypeDocument",
        verbose_name="type de pièce",
        on_delete=models.PROTECT,
        related_name="+",
    )
    fichier = models.FileField(
        "fichier", storage=get_document_storage, upload_to=chemin_document, max_length=100
    )
    nom_original = models.CharField("nom du fichier déposé", max_length=150)
    type_mime = models.CharField("format", max_length=30, choices=DOCUMENT_TYPES_MIME)
    taille = models.PositiveIntegerField("taille (octets)")
    empreinte = models.CharField("empreinte SHA-256", max_length=64)
    date_document = models.DateField(
        "date de la pièce", null=True, blank=True, help_text="La date imprimée sur la pièce."
    )
    retire = models.BooleanField("retirée", default=False)
    motif_retrait = models.TextField("motif du retrait", blank=True)
    date_retrait = models.DateTimeField("date du retrait", null=True, blank=True)
    retire_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="retirée par",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )

    objects = DocumentQuerySet.as_manager()

    class Meta:
        verbose_name = "pièce justificative"
        verbose_name_plural = "pièces justificatives"
        ordering = ["agent", "-date_creation", "-id"]  # D5
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(type_mime__in=[value for value, _ in DOCUMENT_TYPES_MIME]),
                name="document_format_valide",
                violation_error_message="Format refusé : PDF, JPEG ou PNG seulement.",
            ),
            models.CheckConstraint(
                condition=Q(taille__gt=0),
                name="document_non_vide",
                violation_error_message="Le fichier est vide.",
            ),
            models.CheckConstraint(
                condition=Q(empreinte__regex=r"^[0-9a-f]{64}$"),
                name="document_empreinte_valide",
                violation_error_message="Empreinte invalide.",
            ),
            models.CheckConstraint(
                condition=Q(
                    retire=False,
                    motif_retrait="",
                    date_retrait__isnull=True,
                    retire_par__isnull=True,
                )
                | Q(retire=True, motif_retrait__regex=r"\S", date_retrait__isnull=False),
                name="document_retrait_coherent",
                violation_error_message=RETRAIT_INCOHERENT,
            ),  # fmt: skip
            models.UniqueConstraint(
                fields=["agent", "type_document", "empreinte"],
                condition=Q(retire=False),
                name="document_sans_doublon",
                violation_error_message=DOCUMENT_DOUBLON,
            ),
        ]

    def __str__(self):
        code = self.type_document.code if self.type_document_id else "?"
        matricule = self.agent.matricule if self.agent_id else "?"
        return f"{code} — {self.nom_original or '?'} — {matricule}"

    def check_rules(self) -> None:
        """Type open on the upload day; nothing but the retirement changes (D2, D3)."""
        errors: dict[str, list[str]] = {}
        if self.pk is None:
            if self.type_document_id:
                jour = timezone.localdate()
                if ferme_le(self.type_document, jour):
                    errors["type_document"] = [
                        TYPE_DOCUMENT_FERME.format(ref=self.type_document.code, jour=fr(jour))
                    ]
        else:
            old = type(self)._base_manager.filter(pk=self.pk).values(*DOCUMENT_FIXED_FIELDS).first()
            if old is not None:
                for name in DOCUMENT_FIXED_FIELDS:
                    current = getattr(self, name)
                    if name == "fichier":
                        current = current.name
                    if old[name] != current:
                        errors.setdefault(name.removesuffix("_id"), []).append(DOCUMENT_FIXE)
        if errors:
            raise ValidationError(errors)

    def clean(self):
        super().clean()
        self.check_rules()

    def save(self, **kwargs):
        self.check_rules()
        super().save(**kwargs)

    def retirer(self, motif: str, auteur=None) -> None:
        """Retire a wrong upload once, with its reason; the file is kept (D17)."""
        if self.retire:
            raise ValidationError({"motif": [DEJA_RETIRE]})
        motif = (motif or "").strip()
        if len(motif) < MOTIF_MIN:
            raise ValidationError({"motif": [MOTIF_COURT]})
        self.retire = True
        self.motif_retrait = motif
        self.date_retrait = timezone.now()
        self.retire_par = auteur
        self.modifie_par = auteur
        self.save()

    def delete(self, *args, **kwargs):
        raise PermissionError(DOCUMENT_NEVER_DELETED)


# Documents attached to the events they justify (documents on events D1 to D5).
# The event models wired so far; later phases add theirs (D7).
MODELES_EVENEMENT = ("contrat", "affectation", "classement", "conjoint", "enfant",
                     "findependance", "interim", "suspension", "reprise", "sortie",
                     "sanction", "distinction", "absence")  # fmt: skip
LIEN_DOUBLON = "Cette pièce est déjà jointe à cet événement."
LIEN_AUTRE_AGENT = "Cette pièce appartient au dossier d'un autre agent."
LIEN_PIECE_RETIREE = "Une pièce retirée ne peut pas être jointe."
LIEN_EVENEMENT_INCONNU = "Cet enregistrement n'est pas un événement qui porte des pièces."
LIEN_FIXE = "Un lien ne peut pas être modifié : retirez-le et joignez la bonne pièce."
LIEN_DEJA_RETIRE = "Ce lien est déjà retiré."
LIEN_NEVER_DELETED = "Un lien n'est jamais supprimé : retirez-le."


PIECES_FIGEES = (
    "Les pièces d'une saisie soumise ou validée ne changent plus : elles sont celles qui ont "
    "été vues par le validateur."
)


class PieceJointe(BaseModel):
    """A document of the agent's file attached to one of their events (documents on
    events D1 to D5).

    The event is any model of MODELES_EVENEMENT, through a generic key; one
    document can justify several events. A wrong link is removed (date_retrait),
    never deleted (D4); only active links count (D14).
    """

    module = "agents"

    document = models.ForeignKey(
        Document, verbose_name="pièce", on_delete=models.PROTECT, related_name="liens"
    )
    content_type = models.ForeignKey(
        "contenttypes.ContentType",
        verbose_name="type d'événement",
        on_delete=models.PROTECT,
        related_name="+",
    )
    objet_id = models.PositiveBigIntegerField("événement")
    evenement_objet = GenericForeignKey("content_type", "objet_id")
    date_retrait = models.DateTimeField("date du retrait", null=True, blank=True)
    retire_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="retiré par",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        verbose_name = "pièce jointe à un événement"
        verbose_name_plural = "pièces jointes aux événements"
        ordering = ["content_type", "objet_id", "date_creation", "id"]
        default_permissions = NO_DELETE
        indexes = [models.Index(fields=["content_type", "objet_id"], name="piecejointe_evenement")]
        constraints = [
            models.UniqueConstraint(
                fields=["document", "content_type", "objet_id"],
                condition=Q(date_retrait__isnull=True),
                name="piecejointe_un_lien_actif",
                violation_error_message=LIEN_DOUBLON,
            ),
            models.CheckConstraint(
                condition=Q(retire_par__isnull=True) | Q(date_retrait__isnull=False),
                name="piecejointe_retrait_date",
                violation_error_message="Un lien retiré a une date de retrait.",
            ),
        ]

    def __str__(self):
        if self.document_id:
            piece = f"{self.document.type_document.code} — {self.document.nom_original}"
        else:
            piece = "?"
        evenement = self.evenement_objet if self.content_type_id and self.objet_id else "?"
        return f"{piece} → {evenement}"

    @property
    def actif(self) -> bool:
        return self.date_retrait is None

    def check_rules(self) -> None:
        """Event of a known model and of the document's agent, document not retired, no
        duplicate active link; nothing changes once saved but the removal (D2 to D4).
        The pieces of a submitted or validated event are frozen (validation D17)."""
        errors: dict[str, list[str]] = {}
        if self.pk is None:
            if self.content_type_id and (
                self.content_type.app_label != "agents"
                or self.content_type.model not in MODELES_EVENEMENT
            ):
                errors["content_type"] = [LIEN_EVENEMENT_INCONNU]
            elif self.content_type_id and self.objet_id:
                evenement = self.evenement_objet
                if evenement is None:
                    errors["objet_id"] = [LIEN_EVENEMENT_INCONNU]
                elif self.document_id and evenement.agent_id != self.document.agent_id:
                    errors["document"] = [LIEN_AUTRE_AGENT]
            if self.document_id and "document" not in errors:
                if self.document.retire:
                    errors["document"] = [LIEN_PIECE_RETIREE]
                elif (
                    self.content_type_id
                    and self.objet_id
                    and type(self)
                    ._base_manager.filter(
                        document_id=self.document_id,
                        content_type_id=self.content_type_id,
                        objet_id=self.objet_id,
                        date_retrait__isnull=True,
                    )
                    .exists()
                ):
                    errors["document"] = [LIEN_DOUBLON]
        else:
            old = (
                type(self)
                ._base_manager.filter(pk=self.pk)
                .values("document_id", "content_type_id", "objet_id")
                .first()
            )
            if old is not None:
                for name, value in old.items():
                    if getattr(self, name) != value:
                        errors.setdefault(name.removesuffix("_id"), []).append(LIEN_FIXE)
        if not errors and self.content_type_id and self.objet_id:
            # The status is read from the database: the event object may be stale.
            operation_id = getattr(self.evenement_objet, "operation_id", None)
            if (
                operation_id
                and not Operation.objects.filter(pk=operation_id, statut__in=MODIFIABLES).exists()
            ):
                errors["lien"] = [PIECES_FIGEES]
        if errors:
            raise ValidationError(errors)

    def clean(self):
        super().clean()
        self.check_rules()

    def save(self, **kwargs):
        self.check_rules()
        super().save(**kwargs)

    def retirer(self, auteur=None) -> None:
        """Remove the link once; the row and the document stay (D4)."""
        if self.date_retrait is not None:
            raise ValidationError({"lien": [LIEN_DEJA_RETIRE]})
        self.date_retrait = timezone.now()
        self.retire_par = auteur
        self.modifie_par = auteur
        self.save()

    def delete(self, *args, **kwargs):
        raise PermissionError(LIEN_NEVER_DELETED)


class ImportDossiers(BaseModel):
    """One take-over of existing files from the import template (data import D14).

    Keeps who imported which file, when, and how many rows of each kind; the file
    itself is not kept. Its SHA-256 refuses the same file twice. Never changed.
    """

    module = "agents"

    nom_fichier = models.CharField("fichier", max_length=255)
    empreinte = models.CharField("empreinte SHA-256", max_length=64, unique=True)
    comptes = models.JSONField("lignes importées", default=dict)

    class Meta:
        verbose_name = "import de dossiers"
        verbose_name_plural = "imports de dossiers"
        ordering = ["-date_creation"]
        default_permissions = ("view",)
        permissions = [("importer_dossiers", "Importer les dossiers existants")]

    def __str__(self):
        return (
            f"{self.nom_fichier} ({self.date_creation:%d/%m/%Y})"
            if self.date_creation
            else (self.nom_fichier)
        )
