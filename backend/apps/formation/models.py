"""The module Formation. See specs/2026-12-28-training-catalogue and
2026-12-28-training-sessions.

A training (Formation) and an organisation (Organisme) are each one row for good, corrected in
place; one no longer used is taken out of the catalogue with `actif`, never deleted (D5).
"""

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower
from django.utils import timezone

from apps.agents.models import PHONE_HELP, PHONE_PATTERN, phone_ok
from apps.core.models import NO_DELETE, BaseModel
from apps.referentiels.models import fr
from apps.registres.models import NonSupprimable
from apps.validations.models import MODIFIABLES, StatutOperation

INTITULE_PRIS = "Cette formation est déjà au catalogue."
FORMATION_RENSEIGNEE = "L'intitulé et le domaine sont obligatoires."
HEURES_MAX = 5000
HEURES_BORNES = "La durée va de 1 à 5 000 heures."
ORGANISME_EXISTE = "Un organisme porte déjà ce nom dans cette ville."
ORGANISME_RENSEIGNE = "Le nom, la ville et le pays sont obligatoires."
TYPE_INCONNU = "Type d'organisme inconnu."
PAYS = "RD Congo"


def net(texte: str | None) -> str:
    """Without the spaces typed by mistake."""
    return " ".join((texte or "").split())


class Formation(NonSupprimable, BaseModel):
    """A training of the catalogue (D1)."""

    module = "formation"

    intitule = models.CharField("intitulé", max_length=200)
    domaine = models.CharField("domaine", max_length=80)
    objectifs = models.TextField("objectifs", max_length=1000, blank=True)
    competences = models.TextField("compétences acquises", max_length=1000, blank=True)
    duree_heures = models.PositiveSmallIntegerField(
        "durée habituelle (heures)", null=True, blank=True
    )
    actif = models.BooleanField("au catalogue", default=True)

    class Meta:
        verbose_name = "formation"
        verbose_name_plural = "formations"
        ordering = ["intitule", "pk"]
        default_permissions = NO_DELETE
        constraints = [
            models.UniqueConstraint(
                Lower("intitule"), name="formation_intitule_unique",
                violation_error_message=INTITULE_PRIS,
            ),
            models.CheckConstraint(
                condition=Q(intitule__regex=r"\S", domaine__regex=r"\S"),
                name="formation_renseignee", violation_error_message=FORMATION_RENSEIGNEE,
            ),
            models.CheckConstraint(
                condition=Q(duree_heures__isnull=True) | Q(duree_heures__range=(1, HEURES_MAX)),
                name="formation_duree_bornee", violation_error_message=HEURES_BORNES,
            ),
        ]  # fmt: skip

    def __str__(self):
        return self.intitule

    def normalise(self) -> None:
        self.intitule, self.domaine = net(self.intitule), net(self.domaine)
        self.objectifs, self.competences = self.objectifs.strip(), self.competences.strip()
        # The first spelling of a field is kept, so that its trainings stay together (D2).
        autres = Formation.objects.filter(domaine__iexact=self.domaine).exclude(pk=self.pk)
        self.domaine = autres.values_list("domaine", flat=True).first() or self.domaine

    def clean(self):
        super().clean()
        self.normalise()

    def save(self, **kwargs):
        self.normalise()
        super().save(**kwargs)


class TypeOrganisme(models.TextChoices):
    INTERNE = "interne", "Interne"
    PUBLIC = "public", "Public"
    PRIVE = "prive", "Privé"
    INTERNATIONAL = "international", "International"


class Organisme(NonSupprimable, BaseModel):
    """Who gives trainings, the ARPTC itself included (D3)."""

    module = "formation"

    nom = models.CharField("nom", max_length=150)
    type = models.CharField("type", max_length=20, choices=TypeOrganisme.choices)
    ville = models.CharField("ville", max_length=100)
    pays = models.CharField("pays", max_length=80, default=PAYS)
    contact = models.CharField("personne à contacter", max_length=150, blank=True)
    telephone = models.CharField("téléphone", max_length=20, blank=True, help_text=PHONE_HELP)
    courriel = models.EmailField("courriel", blank=True)
    actif = models.BooleanField("au catalogue", default=True)

    class Meta:
        verbose_name = "organisme de formation"
        verbose_name_plural = "organismes de formation"
        ordering = ["nom", "ville", "pk"]
        default_permissions = NO_DELETE
        constraints = [
            models.UniqueConstraint(
                Lower("nom"), Lower("ville"), name="organisme_nom_unique_par_ville",
                violation_error_message=ORGANISME_EXISTE,
            ),
            models.CheckConstraint(
                condition=Q(nom__regex=r"\S", ville__regex=r"\S", pays__regex=r"\S"),
                name="organisme_renseigne", violation_error_message=ORGANISME_RENSEIGNE,
            ),
            models.CheckConstraint(
                condition=Q(type__in=TypeOrganisme.values), name="organisme_type_connu",
                violation_error_message=TYPE_INCONNU,
            ),
            models.CheckConstraint(
                condition=Q(telephone="") | phone_ok("telephone"),
                name="organisme_telephone_valide", violation_error_message=PHONE_HELP,
            ),
        ]  # fmt: skip

    def __str__(self):
        return f"{self.nom}, {self.ville}"

    def normalise(self) -> None:
        for name in ("nom", "ville", "pays", "contact", "telephone"):
            setattr(self, name, net(getattr(self, name)))
        self.courriel = (self.courriel or "").strip().lower()

    def clean(self):
        super().clean()
        self.normalise()
        if self.telephone and not re.fullmatch(PHONE_PATTERN, self.telephone):
            raise ValidationError({"telephone": [PHONE_HELP]})

    def save(self, **kwargs):
        self.normalise()
        super().save(**kwargs)


SESSION_ANNULEE = "Cette session est annulée : elle ne change plus."
FIN_AVANT_DEBUT = "Le dernier jour précède le premier."
COUT_NEGATIF = "Le coût ne peut pas être négatif."
TAUX_REQUIS = "Un coût en CDF demande le taux du jour : combien de CDF vaut un dollar."
PLACES_MIN = "Indiquez au moins une place."
LIEU_RENSEIGNE = "La ville et le pays sont obligatoires."
MOTIF_OBLIGATOIRE = "Indiquez le motif."


class Devise(models.TextChoices):
    USD = "USD", "USD"
    CDF = "CDF", "CDF"


class EtatSession(models.TextChoices):
    """Worked out from the dates, never stored (training sessions D4)."""

    PREVUE = "prevue", "Prévue"
    EN_COURS = "en_cours", "En cours"
    TERMINEE = "terminee", "Terminée"
    ANNULEE = "annulee", "Annulée"


class Session(NonSupprimable, BaseModel):
    """A training given once, by an organisation (training sessions D1 to D5). Written by
    apps.formation.sessions."""

    module = "formation"

    formation = models.ForeignKey(
        Formation, verbose_name="formation", on_delete=models.PROTECT, related_name="sessions"
    )
    organisme = models.ForeignKey(
        Organisme, verbose_name="organisme", on_delete=models.PROTECT, related_name="sessions"
    )
    a_distance = models.BooleanField("à distance", default=False)
    ville = models.CharField("ville", max_length=100)
    pays = models.CharField("pays", max_length=80, default=PAYS)
    date_debut = models.DateField("premier jour")
    date_fin = models.DateField("dernier jour")
    heures = models.PositiveSmallIntegerField("durée (heures)")
    # The whole session's, travel included; None while it is not known.
    cout = models.DecimalField("coût", max_digits=12, decimal_places=2, null=True, blank=True)
    devise = models.CharField("devise", max_length=3, choices=Devise.choices, default=Devise.USD)
    taux = models.DecimalField(
        "taux : 1 USD en CDF", max_digits=10, decimal_places=2, null=True, blank=True
    )
    places = models.PositiveSmallIntegerField("places", null=True, blank=True)
    date_annulation = models.DateTimeField(
        "date de l'annulation", null=True, blank=True, editable=False
    )
    motif_annulation = models.CharField(
        "motif de l'annulation", max_length=255, blank=True, editable=False
    )

    class Meta:
        verbose_name = "session de formation"
        verbose_name_plural = "sessions de formation"
        ordering = ["-date_debut", "-pk"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(date_fin__gte=F("date_debut")), name="session_dates_ordonnees",
                violation_error_message=FIN_AVANT_DEBUT,
            ),
            models.CheckConstraint(
                condition=Q(heures__range=(1, HEURES_MAX)), name="session_heures_bornees",
                violation_error_message=HEURES_BORNES,
            ),
            models.CheckConstraint(
                condition=Q(cout__isnull=True) | Q(cout__gte=0), name="session_cout_positif",
                violation_error_message=COUT_NEGATIF,
            ),
            models.CheckConstraint(
                condition=Q(devise="USD", taux__isnull=True)
                | Q(devise="CDF", taux__isnull=False, taux__range=(100, 100000)),
                name="session_taux_en_cdf", violation_error_message=TAUX_REQUIS,
            ),
            models.CheckConstraint(
                condition=Q(places__isnull=True) | Q(places__gte=1), name="session_places",
                violation_error_message=PLACES_MIN,
            ),
            models.CheckConstraint(
                condition=Q(ville__regex=r"\S", pays__regex=r"\S"), name="session_lieu",
                violation_error_message=LIEU_RENSEIGNE,
            ),
            models.CheckConstraint(
                condition=Q(date_annulation__isnull=True, motif_annulation="")
                | (Q(date_annulation__isnull=False) & Q(motif_annulation__regex=r"\S")),
                name="session_annulation_motivee", violation_error_message=MOTIF_OBLIGATOIRE,
            ),
        ]  # fmt: skip

    def __str__(self):
        debut = fr(self.date_debut) if self.date_debut else "?"
        return f"{self.formation if self.formation_id else '?'}, du {debut}"

    @property
    def annulee(self) -> bool:
        return self.date_annulation is not None

    @property
    def a_l_etranger(self) -> bool:
        return not self.a_distance and self.pays.casefold() != PAYS.casefold()

    @property
    def cout_usd(self) -> Decimal | None:
        """The cost in dollars, for the budget (D3)."""
        if self.cout is None or self.devise == Devise.USD:
            return self.cout
        return (self.cout / self.taux).quantize(Decimal("0.01"), ROUND_HALF_UP)

    def etat(self, jour: date | None = None) -> EtatSession:
        jour = jour or timezone.localdate()
        if self.annulee:
            return EtatSession.ANNULEE
        if jour < self.date_debut:
            return EtatSession.PREVUE
        return EtatSession.EN_COURS if jour <= self.date_fin else EtatSession.TERMINEE

    def clean(self):
        super().clean()
        self.ville, self.pays = net(self.ville), net(self.pays)
        if self.devise == Devise.USD:
            self.taux = None
        if self.date_debut and self.date_fin and self.date_fin < self.date_debut:
            raise ValidationError({"date_fin": [FIN_AVANT_DEBUT]})
        if self.devise == Devise.CDF and not (self.taux and 100 <= self.taux <= 100_000):
            raise ValidationError({"taux": [TAUX_REQUIS]})

    def save(self, **kwargs):
        if not self._state.adding and type(self)._base_manager.get(pk=self.pk).annulee:
            raise PermissionError(SESSION_ANNULEE)
        super().save(**kwargs)


class Presence(models.TextChoices):
    PRESENT = "present", "Présent"
    PARTIEL = "partiel", "Présent en partie"
    ABSENT = "absent", "Absent"


class Resultat(models.TextChoices):
    REUSSITE = "reussite", "Réussite"
    ECHEC = "echec", "Échec"
    SANS_EVALUATION = "sans_evaluation", "Sans évaluation"


RESULTAT_INCOHERENT = "Une présence partielle a des heures ; une absence n'a pas de résultat."


class Inscription(NonSupprimable, BaseModel):
    """An agent enrolled in a session (training sessions D6 to D9), once its operation is
    validated. Written by apps.formation.sessions."""

    module = "formation"

    session = models.ForeignKey(
        Session, verbose_name="session", on_delete=models.PROTECT, related_name="inscriptions"
    )
    agent = models.ForeignKey(
        "agents.Agent", verbose_name="agent", on_delete=models.PROTECT,
        related_name="inscriptions",
    )  # fmt: skip
    operation = models.OneToOneField(
        "validations.Operation", verbose_name="validation", on_delete=models.PROTECT,
        editable=False, related_name="inscription_formation",
    )  # fmt: skip
    date_retrait = models.DateTimeField("date du retrait", null=True, blank=True, editable=False)
    motif_retrait = models.CharField("motif du retrait", max_length=255, blank=True, editable=False)
    retire_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="retiré par", on_delete=models.PROTECT, null=True,
        blank=True, editable=False, related_name="+",
    )  # fmt: skip

    # What came of it, once the session is over (training results D1 to D5). Empty until entered;
    # written by apps.formation.resultats.
    presence = models.CharField("présence", max_length=10, choices=Presence.choices, blank=True)
    # Only for a partial attendance: otherwise the session's, or none.
    heures_suivies = models.PositiveSmallIntegerField("heures suivies", null=True, blank=True)
    resultat = models.CharField("résultat", max_length=20, choices=Resultat.choices, blank=True)
    certificat_intitule = models.CharField(
        "certificat ou diplôme obtenu", max_length=150, blank=True
    )
    certificat = models.ForeignKey(
        "agents.Document", verbose_name="certificat", on_delete=models.PROTECT, null=True,
        blank=True, related_name="+",
    )  # fmt: skip

    class Meta:
        verbose_name = "inscription à une formation"
        verbose_name_plural = "inscriptions à une formation"
        ordering = ["session", "agent__nom", "agent__postnom", "pk"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(date_retrait__isnull=True, motif_retrait="")
                | (Q(date_retrait__isnull=False) & Q(motif_retrait__regex=r"\S")),
                name="inscription_retrait_motive", violation_error_message=MOTIF_OBLIGATOIRE,
            ),
            models.CheckConstraint(
                condition=Q(presence="", heures_suivies__isnull=True, resultat="",
                            certificat__isnull=True)
                | (Q(presence="present", heures_suivies__isnull=True) & ~Q(resultat=""))
                | (Q(presence="partiel", heures_suivies__isnull=False, heures_suivies__gte=1)
                   & ~Q(resultat=""))
                | Q(presence="absent", heures_suivies__isnull=True, resultat=""),
                name="inscription_resultat_coherent",
                violation_error_message=RESULTAT_INCOHERENT,
            ),
        ]  # fmt: skip

    def __str__(self):
        return f"{self.agent} — {self.session}"

    @property
    def active(self) -> bool:
        """It takes a place: waiting or validated, not withdrawn (D8, D9)."""
        return self.date_retrait is None and self.operation.statut != StatutOperation.REJETEE

    @property
    def validee(self) -> bool:
        return self.date_retrait is None and self.operation.statut == StatutOperation.VALIDEE

    @property
    def heures(self) -> int | None:
        """The hours the agent followed; None until the attendance is entered."""
        if not self.presence:
            return None
        if self.presence == Presence.ABSENT:
            return 0
        return self.session.heures if self.heures_suivies is None else self.heures_suivies

    @property
    def acquise(self) -> bool:
        """It gives its skills (training results D8)."""
        suivie = self.presence in (Presence.PRESENT, Presence.PARTIEL)
        return suivie and self.resultat != Resultat.ECHEC


# The enrolments that take a place, as Inscription.active, and those that count.
ACTIVES = Q(
    date_retrait__isnull=True,
    operation__statut__in=[s for s in StatutOperation.values if s != StatutOperation.REJETEE],
)
VALIDEES = Q(date_retrait__isnull=True, operation__statut=StatutOperation.VALIDEE)
SANS_RESULTAT = VALIDEES & Q(presence="")


ANNEE_BORNES = "Indiquez une année entre 2000 et 2100."
AGENTS_MIN = "Indiquez au moins un agent."
PLAN_FIGE = "Ce plan est soumis ou approuvé : il ne change plus."
UNE_FOIS = "Cette formation est déjà au plan."


def dans_les_annees(champ: str = "annee") -> Q:
    return Q(**{f"{champ}__range": (2000, 2100)})


class Priorite(models.TextChoices):
    HAUTE = "haute", "Haute"
    NORMALE = "normale", "Normale"


class Besoin(NonSupprimable, BaseModel):
    """A training a service asks for, for a year (training plan D1, D2)."""

    module = "formation"

    annee = models.PositiveSmallIntegerField("année")
    unite = models.ForeignKey(
        "referentiels.UniteOrganisationnelle", verbose_name="service", on_delete=models.PROTECT,
        related_name="+",
    )  # fmt: skip
    formation = models.ForeignKey(
        Formation, verbose_name="formation", on_delete=models.PROTECT, related_name="besoins"
    )
    agents = models.PositiveSmallIntegerField("nombre d'agents")
    priorite = models.CharField(
        "priorité", max_length=10, choices=Priorite.choices, default=Priorite.NORMALE
    )
    motif = models.TextField("pourquoi", blank=True)
    motif_ecart = models.CharField("écarté parce que", max_length=255, blank=True, editable=False)

    class Meta:
        verbose_name = "besoin de formation"
        verbose_name_plural = "besoins de formation"
        ordering = ["priorite", "formation__intitule", "pk"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=dans_les_annees(), name="besoin_annee",
                violation_error_message=ANNEE_BORNES,
            ),
            models.CheckConstraint(
                condition=Q(agents__gte=1), name="besoin_agents",
                violation_error_message=AGENTS_MIN,
            ),
        ]  # fmt: skip

    def __str__(self):
        return f"{self.formation if self.formation_id else '?'} — {self.annee}"


class PlanFormation(NonSupprimable, BaseModel):
    """A version of a year's plan (training plan D3 to D7), in force once its operation is
    validated and no later version is. Written by apps.formation.plans."""

    module = "formation"

    annee = models.PositiveSmallIntegerField("année")
    numero = models.PositiveSmallIntegerField("version", default=1)
    operation = models.OneToOneField(
        "validations.Operation", verbose_name="validation", on_delete=models.PROTECT,
        editable=False, related_name="plan_formation",
    )  # fmt: skip

    class Meta:
        verbose_name = "plan de formation"
        verbose_name_plural = "plans de formation"
        ordering = ["-annee", "-numero"]
        default_permissions = NO_DELETE
        constraints = [
            models.UniqueConstraint(fields=["annee", "numero"], name="planformation_version"),
            models.CheckConstraint(
                condition=dans_les_annees(), name="planformation_annee",
                violation_error_message=ANNEE_BORNES,
            ),
        ]  # fmt: skip

    def __str__(self):
        return f"Plan de formation {self.annee}, version {self.numero}"

    @property
    def modifiable(self) -> bool:
        return self.operation.statut in MODIFIABLES

    @property
    def budget(self) -> Decimal:
        return sum((ligne.cout or Decimal(0) for ligne in self.lignes.all()), Decimal(0))


class LignePlan(BaseModel):
    """A training of the plan (training plan D3). It changes, or goes, only in preparation."""

    module = "formation"

    plan = models.ForeignKey(
        PlanFormation, verbose_name="plan", on_delete=models.PROTECT, related_name="lignes"
    )
    formation = models.ForeignKey(
        Formation, verbose_name="formation", on_delete=models.PROTECT, related_name="+"
    )
    agents = models.PositiveSmallIntegerField("nombre d'agents")
    # None while it is not known: the plan cannot be submitted then.
    cout = models.DecimalField(
        "coût prévu (USD)", max_digits=12, decimal_places=2, null=True, blank=True
    )
    trimestre = models.PositiveSmallIntegerField("trimestre", null=True, blank=True)

    class Meta:
        verbose_name = "ligne d'un plan de formation"
        verbose_name_plural = "lignes des plans de formation"
        ordering = ["formation__intitule", "pk"]
        default_permissions = ("view",)
        constraints = [
            models.UniqueConstraint(
                fields=["plan", "formation"], name="ligneplan_une_fois",
                violation_error_message=UNE_FOIS,
            ),
            models.CheckConstraint(
                condition=Q(agents__gte=1), name="ligneplan_agents",
                violation_error_message=AGENTS_MIN,
            ),
            models.CheckConstraint(
                condition=Q(cout__isnull=True) | Q(cout__gte=0), name="ligneplan_cout",
                violation_error_message=COUT_NEGATIF,
            ),
            models.CheckConstraint(
                condition=Q(trimestre__isnull=True) | Q(trimestre__range=(1, 4)),
                name="ligneplan_trimestre", violation_error_message="Choisissez un trimestre.",
            ),
        ]  # fmt: skip

    def __str__(self):
        return f"{self.formation} — {self.plan}"

    def _verifier_plan(self) -> None:
        if not PlanFormation.objects.select_related("operation").get(pk=self.plan_id).modifiable:
            raise PermissionError(PLAN_FIGE)

    def save(self, **kwargs):
        self._verifier_plan()
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        self._verifier_plan()
        return super().delete(*args, **kwargs)
