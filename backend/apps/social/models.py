"""The module Social. See specs/2026-12-23-hospitals-providers, 2026-12-23-tariff-grid and
2026-12-23-care-vouchers, 2026-12-27-voucher-printing, 2026-12-28-voucher-lifecycle and
2026-12-28-invoice-entry.

A provider (Prestataire) is one row for good, corrected in place: price lists, vouchers and
invoices will all point to it (D5). Its agreements (Convention) are dated records (D7), and so are
the versions of its price list (GrilleTarifaire), each with all its acts (Tarif).
"""

import re
import secrets
import unicodedata
from datetime import date
from decimal import Decimal

from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import RangeOperators
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Case, Exists, F, OuterRef, Q, Value, When
from django.db.models.functions import Lower, Upper
from django.utils import timezone

from apps.agents.models import PHONE_HELP, PHONE_PATTERN, phone_ok
from apps.core.models import NO_DELETE, BaseModel, BaseQuerySet
from apps.referentiels.models import DateRange, fr
from apps.registres.models import NonSupprimable
from apps.validations.models import StatutOperation

CODE_PRIS = "Un autre prestataire porte déjà ce code."
DOUBLON = "Un prestataire du même type porte déjà ce nom dans cette ville."
RENSEIGNE = "Le code, le nom et la ville sont obligatoires."
TYPE_INCONNU = "Type de prestataire inconnu."
FIN_AVANT_DEBUT = "La fin ne peut pas précéder le début."
CHEVAUCHE = "Ce prestataire a déjà une convention {periode}."
SANS_FIN = "La convention {periode} n'a pas de date de fin : donnez-lui-en une d'abord."
CHEVAUCHENT = "Deux conventions d'un prestataire ne peuvent pas se chevaucher."
PRESTATAIRE_FIXE = "Une convention ne peut pas passer à un autre prestataire."


class TypePrestataire(models.TextChoices):
    """Fixed in the code: the later phases treat them differently (D2)."""

    HOPITAL = "hopital", "Hôpital"
    PHARMACIE = "pharmacie", "Pharmacie"
    LABORATOIRE = "laboratoire", "Laboratoire"
    OPTIQUE = "optique", "Optique"


class EtatConvention(models.TextChoices):
    """Worked out from the dates, never stored (D11)."""

    EN_VIGUEUR = "en_vigueur", "En vigueur"
    A_VENIR = "a_venir", "À venir"
    TERMINEE = "terminee", "Terminée"
    AUCUNE = "aucune", "Aucune"


EN_VIGUEUR = EtatConvention.EN_VIGUEUR


class Prestataire(NonSupprimable, BaseModel):
    """A hospital, pharmacy, laboratory or optician the ARPTC works with (D1 to D6)."""

    module = "social"

    type = models.CharField("type", max_length=20, choices=TypePrestataire.choices)
    code = models.CharField(
        "code", max_length=20, unique=True, error_messages={"unique": CODE_PRIS}
    )
    nom = models.CharField("nom", max_length=150)
    adresse = models.CharField(
        "adresse", max_length=200, blank=True, help_text="Avenue, numéro et commune."
    )
    ville = models.CharField("ville", max_length=100)
    contact = models.CharField("personne à contacter", max_length=150, blank=True)
    telephone = models.CharField("téléphone", max_length=20, blank=True, help_text=PHONE_HELP)
    courriel = models.EmailField("courriel", blank=True)

    class Meta:
        verbose_name = "prestataire"
        verbose_name_plural = "prestataires"
        ordering = ["nom", "ville", "pk"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(type__in=TypePrestataire.values),
                name="prestataire_type_connu",
                violation_error_message=TYPE_INCONNU,
            ),
            models.CheckConstraint(
                condition=Q(code__regex=r"\S") & Q(nom__regex=r"\S") & Q(ville__regex=r"\S"),
                name="prestataire_renseigne",
                violation_error_message=RENSEIGNE,
            ),
            models.CheckConstraint(
                condition=Q(telephone="") | phone_ok("telephone"),
                name="prestataire_telephone_valide",
                violation_error_message=PHONE_HELP,
            ),
            # In capitals also for a write that skips save(), so that it stays unique (D3).
            models.CheckConstraint(
                condition=Q(code=Upper("code")), name="prestataire_code_en_capitales"
            ),
            models.UniqueConstraint(
                Lower("nom"),
                "type",
                Lower("ville"),
                name="prestataire_nom_unique_par_ville",
                violation_error_message=DOUBLON,
            ),
        ]

    def __str__(self):
        return f"{self.code} — {self.nom}"

    def normalise(self) -> None:
        self.code = (self.code or "").strip().upper()
        for name in ("nom", "adresse", "ville", "contact", "telephone"):
            setattr(self, name, " ".join((getattr(self, name) or "").split()))
        self.courriel = (self.courriel or "").strip().lower()

    def clean(self):
        super().clean()
        self.normalise()
        if self.telephone and not re.fullmatch(PHONE_PATTERN, self.telephone):
            raise ValidationError({"telephone": [PHONE_HELP]})

    def save(self, **kwargs):
        self.normalise()
        super().save(**kwargs)

    def convention_au(self, jour: date) -> "Convention | None":
        """The agreement that covers a day: the provider is under agreement when there is one
        (D8). Reads .all(), so a prefetch serves it."""
        return next((c for c in self.conventions.all() if c.etat(jour) == EN_VIGUEUR), None)

    def etat(self, jour: date | None = None) -> EtatConvention:
        """The state of its agreements on a day, today by default (D11)."""
        jour = jour or timezone.localdate()
        etats = {convention.etat(jour) for convention in self.conventions.all()}
        for etat in (EN_VIGUEUR, EtatConvention.A_VENIR, EtatConvention.TERMINEE):
            if etat in etats:
                return etat
        return EtatConvention.AUCUNE


class Convention(NonSupprimable, BaseModel):
    """An agreement with a provider (D7 to D10). date_fin is the last day covered, as on the
    signed paper; without one, it runs until one is entered."""

    module = "social"

    prestataire = models.ForeignKey(
        Prestataire,
        verbose_name="prestataire",
        on_delete=models.PROTECT,
        related_name="conventions",
    )
    numero = models.CharField("numéro", max_length=50, blank=True)
    date_debut = models.DateField("date de début", help_text="Premier jour couvert.")
    date_fin = models.DateField(
        "date de fin",
        null=True,
        blank=True,
        help_text="Dernier jour couvert. Vide si la convention n'a pas de fin.",
    )

    class Meta:
        verbose_name = "convention"
        verbose_name_plural = "conventions"
        ordering = ["prestataire", "-date_debut"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(date_fin__isnull=True) | Q(date_fin__gte=F("date_debut")),
                name="convention_fin_apres_debut",
                violation_error_message=FIN_AVANT_DEBUT,
            ),
            ExclusionConstraint(
                name="convention_sans_chevauchement",
                expressions=[
                    ("prestataire", RangeOperators.EQUAL),
                    (
                        DateRange("date_debut", "date_fin", Value("[]")),
                        RangeOperators.OVERLAPS,
                    ),
                ],
                violation_error_message=CHEVAUCHENT,
            ),
        ]

    def __str__(self):
        nom = self.prestataire if self.prestataire_id else "?"
        numero = f"{self.numero} " if self.numero else ""
        return f"Convention {numero}{self.periode} — {nom}"

    @property
    def periode(self) -> str:
        debut = fr(self.date_debut) if self.date_debut else "?"
        return f"du {debut} au {fr(self.date_fin)}" if self.date_fin else f"depuis le {debut}"

    def etat(self, jour: date | None = None) -> EtatConvention:
        jour = jour or timezone.localdate()
        if jour < self.date_debut:
            return EtatConvention.A_VENIR
        if self.date_fin is not None and jour > self.date_fin:
            return EtatConvention.TERMINEE
        return EN_VIGUEUR

    def clean(self):
        super().clean()
        self.numero = " ".join((self.numero or "").split())
        self.check_prestataire()
        # Reported on its field before the exclusion constraint runs: a daterange whose end
        # precedes its start is a PostgreSQL error, not a message.
        if self.date_debut and self.date_fin and self.date_fin < self.date_debut:
            raise ValidationError({"date_fin": [FIN_AVANT_DEBUT]})
        self.check_chevauchement()

    def check_prestataire(self) -> None:
        if self.pk is None:
            return
        ancien = type(self)._base_manager.filter(pk=self.pk).values_list("prestataire_id")
        if ancien.exclude(prestataire=self.prestataire_id).exists():
            raise ValidationError({"prestataire": [PRESTATAIRE_FIXE]})

    def check_chevauchement(self) -> None:
        """Names the agreement in the way, and says what to do when it has no end (D9)."""
        if not (self.prestataire_id and self.date_debut):
            return
        autres = Convention.objects.filter(prestataire=self.prestataire_id).exclude(pk=self.pk)
        autres = autres.filter(Q(date_fin__isnull=True) | Q(date_fin__gte=self.date_debut))
        if self.date_fin:
            autres = autres.filter(date_debut__lte=self.date_fin)
        autre = autres.order_by("date_debut").first()
        if autre is None:
            return
        a_terminer = autre.date_fin is None and autre.date_debut < self.date_debut
        message = SANS_FIN if a_terminer else CHEVAUCHE
        raise ValidationError({"date_debut": [message.format(periode=autre.periode)]})


# The price lists (tariff grid).

GRILLE_EXISTE = "Ce prestataire a déjà une version à cette date."
GRILLE_FIGEE = "Cette version ne compte plus : elle ne se modifie pas."
GRILLE_PRESTATAIRE_FIXE = "Une grille ne peut pas passer à un autre prestataire."
TARIF_GRILLE_FIXE = "Un acte ne peut pas passer à une autre version."
ACTE_EXISTE = "Cet acte est déjà dans la grille."
ACTE_RENSEIGNE = "Le code et le libellé sont obligatoires."
PRIX_POSITIF = "Le prix doit être supérieur à zéro."
DEVISE_INCONNUE = "Devise inconnue : USD ou CDF."


class EtatGrille(models.TextChoices):
    EN_USAGE = "en_usage", "En usage"
    REMPLACEE = "remplacee", "Remplacée"
    ANNULEE = "annulee", "Annulée"


class OrigineGrille(models.TextChoices):
    IMPORT = "import", "Fichier Excel"
    COPIE = "copie", "Copie de la version précédente"
    VIDE = "vide", "Saisie"


class Devise(models.TextChoices):
    USD = "USD", "USD"
    CDF = "CDF", "CDF"


class GrilleTarifaire(NonSupprimable, BaseModel):
    """A version of a provider's whole price list, in force from date_effet until the provider's
    next version in use (tariff grid D1). Written by apps.social.tarifs; a replaced or cancelled
    one stays readable and no longer counts (D2, D3)."""

    module = "social"

    prestataire = models.ForeignKey(
        Prestataire, verbose_name="prestataire", on_delete=models.PROTECT, related_name="grilles"
    )
    date_effet = models.DateField("date d'effet")
    etat = models.CharField(
        "état", max_length=10, choices=EtatGrille.choices, default=EtatGrille.EN_USAGE
    )
    origine = models.CharField("origine", max_length=10, choices=OrigineGrille.choices)
    fichier_nom = models.CharField("fichier", max_length=255, blank=True)
    # For the audit log, which does not list the acts of an import (D19).
    nombre_initial = models.PositiveIntegerField("nombre d'actes à la création", default=0)

    class Meta:
        verbose_name = "grille tarifaire"
        verbose_name_plural = "grilles tarifaires"
        ordering = ["prestataire", "-date_effet", "-pk"]
        default_permissions = NO_DELETE
        constraints = [
            models.UniqueConstraint(
                fields=["prestataire", "date_effet"],
                condition=Q(etat="en_usage"),
                name="grille_une_version_par_date",
                violation_error_message=GRILLE_EXISTE,
            ),
            models.CheckConstraint(
                condition=Q(etat__in=EtatGrille.values), name="grille_etat_connu"
            ),
            models.CheckConstraint(
                condition=Q(origine__in=OrigineGrille.values), name="grille_origine_connue"
            ),
        ]

    def __str__(self):
        return f"Grille au {fr(self.date_effet)} — {self.prestataire}"

    @property
    def en_usage(self) -> bool:
        return self.etat == EtatGrille.EN_USAGE

    def clean(self):
        super().clean()
        if self.pk is not None:
            avant = type(self)._base_manager.get(pk=self.pk)
            if avant.prestataire_id != self.prestataire_id:
                raise ValidationError({"prestataire": [GRILLE_PRESTATAIRE_FIXE]})
            if not avant.en_usage:
                raise ValidationError(GRILLE_FIGEE)


class Tarif(NonSupprimable, BaseModel):
    """The price of an act in a version (tariff grid D6 to D11). `code` is the provider's own: it
    follows the act from one version to the next. Withdrawn by hand, it stays in the database."""

    module = "social"

    grille = models.ForeignKey(
        GrilleTarifaire, verbose_name="grille", on_delete=models.PROTECT, related_name="tarifs"
    )
    code = models.CharField("code", max_length=30)
    libelle = models.CharField("libellé", max_length=250)
    categorie = models.CharField("catégorie", max_length=100, blank=True)
    prix = models.DecimalField("prix unitaire", max_digits=12, decimal_places=2)
    devise = models.CharField("devise", max_length=3, choices=Devise.choices)
    retire = models.BooleanField("retiré", default=False, editable=False)

    class Meta:
        verbose_name = "tarif"
        verbose_name_plural = "tarifs"
        ordering = ["grille", "code"]
        default_permissions = NO_DELETE
        constraints = [
            models.UniqueConstraint(
                fields=["grille", "code"],
                condition=Q(retire=False),
                name="tarif_acte_unique",
                violation_error_message=ACTE_EXISTE,
            ),
            models.CheckConstraint(
                condition=Q(code__regex=r"\S") & Q(libelle__regex=r"\S") & Q(code=Upper("code")),
                name="tarif_renseigne",
                violation_error_message=ACTE_RENSEIGNE,
            ),
            models.CheckConstraint(
                condition=Q(prix__gt=0), name="tarif_prix_positif",
                violation_error_message=PRIX_POSITIF,
            ),
            models.CheckConstraint(
                condition=Q(devise__in=Devise.values), name="tarif_devise_connue",
                violation_error_message=DEVISE_INCONNUE,
            ),
        ]  # fmt: skip

    def __str__(self):
        return f"{self.code} — {self.libelle} ({self.grille})"

    def normalise(self) -> None:
        self.code = " ".join((self.code or "").split()).upper()
        for name in ("libelle", "categorie"):
            setattr(self, name, " ".join((getattr(self, name) or "").split()))

    def clean(self):
        super().clean()
        self.normalise()
        if self.pk is not None:
            avant = type(self)._base_manager.filter(pk=self.pk).values_list("grille_id", flat=True)
            if avant.first() != self.grille_id:
                raise ValidationError({"grille": [TARIF_GRILLE_FIXE]})
        if self.grille_id is None:
            return
        if not self.grille.en_usage:
            raise ValidationError(GRILLE_FIGEE)
        erreurs = {}
        if self.prix is not None and self.prix <= 0:
            erreurs["prix"] = [PRIX_POSITIF]
        autres = Tarif.objects.filter(grille=self.grille_id, retire=False).exclude(pk=self.pk)
        if self.code and autres.filter(code=self.code).exists():
            erreurs["code"] = [ACTE_EXISTE]
        if erreurs:
            raise ValidationError(erreurs)

    def save(self, **kwargs):
        self.normalise()
        if self.categorie:
            autres = Tarif.objects.filter(grille=self.grille_id, retire=False).exclude(pk=self.pk)
            connues = autres.order_by("pk").values_list("categorie", flat=True)
            self.categorie = Categories(connues).ecrire(self.categorie)
        super().save(**kwargs)


class Categories:
    """One spelling per category of a version: the first one met (tariff grid D10)."""

    def __init__(self, connues=()):
        self.par_cle: dict[str, str] = {}
        for categorie in connues:
            self.ecrire(categorie)

    def ecrire(self, categorie: str) -> str:
        texte = unicodedata.normalize("NFD", categorie.casefold())
        cle = "".join(c for c in texte if not unicodedata.combining(c))
        return self.par_cle.setdefault(cle, categorie)


# The care vouchers (care vouchers).

TYPE_SOIN_PRIS = "Ce type de soin existe déjà."
TYPE_SOIN_NOM = "Indiquez le nom du type de soin."
BON_FIGE = "Un bon émis ne se modifie pas."
UN_BENEFICIAIRE = "Un bon a un seul bénéficiaire."
PAS_SON_DEPENDANT = "Cette personne n'est pas un dépendant de l'agent."
BON_INCOMPLET = "Le bon garde le nom de l'agent, du bénéficiaire, du prestataire et du soin."
URGENCE_INCOMPLETE = "Un bon d'urgence porte le jour des soins et un motif, un autre n'en a pas."
VALIDITE_INCOHERENTE = "Les dates du bon ne s'accordent pas."
NUMERO_BON = r"^BS/[0-9]{2}/[0-9]{5,}$"
# Neither 0, O, 1, I, L nor U, misread or misheard on paper (voucher printing D1).
ALPHABET_CODE = "23456789ABCDEFGHJKMNPQRSTVWXYZ"
CODE_BON = rf"^[{ALPHABET_CODE}]{{8}}$"
IMPRESSION_FIGEE = "Une impression ne se modifie pas."


def numero_de_bon(saisie: str) -> str:
    """A voucher's number as SyRH writes it: « bs-26-12 » is BS/26/00012 (invoice control D2).
    Anything else is kept, in capitals."""
    lu = " ".join((saisie or "").split()).upper()
    trouve = re.fullmatch(r"BS[ /.-]*([0-9]{2})[ /.-]+0*([0-9]+)", lu)
    return f"BS/{trouve[1]}/{int(trouve[2]):05d}" if trouve else lu


def tirer_code() -> str:
    return "".join(secrets.choice(ALPHABET_CODE) for _ in range(8))


class TypeSoin(NonSupprimable, BaseModel):
    """A kind of care a voucher asks for, kept by Social (D11). Closed, it is no longer offered."""

    module = "social"

    nom = models.CharField("nom", max_length=100)
    propose = models.BooleanField("proposé", default=True)

    class Meta:
        verbose_name = "type de soin"
        verbose_name_plural = "types de soin"
        ordering = ["nom", "pk"]
        default_permissions = NO_DELETE
        constraints = [
            models.UniqueConstraint(
                Lower("nom"), name="type_soin_unique", violation_error_message=TYPE_SOIN_PRIS
            ),
            models.CheckConstraint(
                condition=Q(nom__regex=r"\S"),
                name="type_soin_renseigne",
                violation_error_message=TYPE_SOIN_NOM,
            ),
        ]

    def __str__(self):
        return self.nom

    def normalise(self) -> None:
        self.nom = " ".join((self.nom or "").split())

    def clean(self):
        super().clean()
        self.normalise()
        # Here, so that the message comes beside its field.
        autres = TypeSoin.objects.filter(nom__iexact=self.nom).exclude(pk=self.pk)
        if self.nom and autres.exists():
            raise ValidationError({"nom": [TYPE_SOIN_PRIS]})

    def save(self, **kwargs):
        self.normalise()
        super().save(**kwargs)


class Lien(models.TextChoices):
    AGENT = "agent", "Agent"
    CONJOINT = "conjoint", "Épouse"
    ENFANT = "enfant", "Enfant"


class StatutBon(models.TextChoices):
    """Computed on a day, never stored (voucher lifecycle D1)."""

    EMIS = "emis", "Émis"
    UTILISE = "utilise", "Utilisé"
    FACTURE = "facture", "Facturé"  # invoice control D9
    EXPIRE = "expire", "Expiré"
    ANNULE = "annule", "Annulé"


class BonQuerySet(BaseQuerySet):
    def emis(self) -> "BonQuerySet":
        """The vouchers that count: the ordinary ones and the validated emergencies (D18). What
        is printed, invoiced or reported reads these, never the others."""
        return self.filter(Q(urgence=False) | Q(operation__statut=StatutOperation.VALIDEE))

    def avec_statut(self, jour: date) -> "BonQuerySet":
        """Adds `statut`, the only reading of where a voucher stands on a day, "" for an emergency
        that does not count (voucher lifecycle D1, D2)."""
        S = StatutBon
        utilise = UtilisationBon.objects.filter(bon=OuterRef("pk"), retiree=False)
        annule = AnnulationBon.objects.filter(bon=OuterRef("pk"))
        compte = Q(urgence=False) | Q(operation__statut=StatutOperation.VALIDEE)
        facture = LigneFacture.objects.facturees().filter(
            numero_bon=OuterRef("numero"), facture__prestataire=OuterRef("prestataire")
        )
        return self.annotate(
            statut=Case(
                When(Exists(annule), then=Value(S.ANNULE.value)),
                When(compte & Exists(facture), then=Value(S.FACTURE.value)),
                When(Q(urgence=True, operation__statut=StatutOperation.VALIDEE),
                     then=Value(S.UTILISE.value)),
                When(urgence=True, then=Value("")),
                When(Exists(utilise), then=Value(S.UTILISE.value)),
                When(date_fin__lt=jour, then=Value(S.EXPIRE.value)),
                default=Value(S.EMIS.value),
                output_field=models.CharField(),
            )
        )  # fmt: skip


class BonDeSoins(NonSupprimable, BaseModel):
    """A voucher that sends an agent, or a dependant, to a provider (D1). Written by
    apps.social.bons only, which decides who may receive one. It keeps the names it was issued
    with (D4) and never changes (D5), except an emergency's while it is rejected (D16)."""

    module = "social"
    HORS_AUDIT = ("code",)  # read on the paper only (voucher printing D4)

    # The number is BS/<yy>/<rang>, the rank starting again each year (D2).
    annee = models.PositiveSmallIntegerField("année", editable=False)
    rang = models.PositiveIntegerField("rang", editable=False)
    numero = models.CharField("numéro", max_length=20, unique=True, editable=False)
    # What proves that a paper is genuine. No screen and no answer of the API gives it.
    code = models.CharField(
        "code de vérification", max_length=8, unique=True, editable=False, default=tirer_code
    )

    agent = models.ForeignKey(
        "agents.Agent", verbose_name="agent", on_delete=models.PROTECT, related_name="bons"
    )
    # Neither for the agent's own voucher (D3).
    conjoint = models.ForeignKey(
        "agents.Conjoint", verbose_name="épouse", on_delete=models.PROTECT, null=True, blank=True,
        related_name="bons",
    )  # fmt: skip
    enfant = models.ForeignKey(
        "agents.Enfant", verbose_name="enfant", on_delete=models.PROTECT, null=True, blank=True,
        related_name="bons",
    )  # fmt: skip
    prestataire = models.ForeignKey(
        Prestataire, verbose_name="prestataire", on_delete=models.PROTECT, related_name="bons"
    )
    type_soin = models.ForeignKey(
        TypeSoin, verbose_name="type de soin", on_delete=models.PROTECT, related_name="bons"
    )

    agent_matricule = models.CharField("matricule de l'agent", max_length=30)
    agent_nom = models.CharField("nom de l'agent", max_length=310)
    beneficiaire_nom = models.CharField("bénéficiaire", max_length=310)
    beneficiaire_naissance = models.DateField("date de naissance du bénéficiaire")
    prestataire_nom = models.CharField("nom du prestataire", max_length=150)
    type_soin_nom = models.CharField("soin demandé", max_length=100)

    date_emission = models.DateField("date d'émission")
    date_fin = models.DateField("dernier jour de validité")

    # An emergency, entered after the care: valid that day only, once validated (D14 to D16).
    urgence = models.BooleanField("urgence", default=False)
    date_soins = models.DateField("jour des soins", null=True, blank=True)
    motif = models.CharField("motif de l'urgence", max_length=255, blank=True)
    operation = models.OneToOneField(
        "validations.Operation", verbose_name="opération", on_delete=models.PROTECT, null=True,
        blank=True, editable=False, related_name="bon_de_soins",
    )  # fmt: skip

    objects = BonQuerySet.as_manager()

    class Meta:
        verbose_name = "bon de soins"
        verbose_name_plural = "bons de soins"
        ordering = ["-date_emission", "-pk"]
        default_permissions = NO_DELETE
        indexes = [models.Index(fields=["-date_emission", "-id"], name="bon_recents_idx")]
        constraints = [
            models.UniqueConstraint(fields=["annee", "rang"], name="bon_rang_unique"),
            models.CheckConstraint(
                condition=Q(numero__regex=NUMERO_BON, rang__gt=0), name="bon_numero_valide"
            ),
            models.CheckConstraint(condition=Q(code__regex=CODE_BON), name="bon_code_valide"),
            models.CheckConstraint(
                condition=Q(conjoint__isnull=True) | Q(enfant__isnull=True),
                name="bon_un_beneficiaire",
                violation_error_message=UN_BENEFICIAIRE,
            ),
            models.CheckConstraint(
                condition=(
                    Q(urgence=True, date_soins__isnull=False, operation__isnull=False)
                    & Q(motif__regex=r"\S")
                )
                | Q(urgence=False, date_soins__isnull=True, operation__isnull=True, motif=""),
                name="bon_urgence_complete",
                violation_error_message=URGENCE_INCOMPLETE,
            ),
            models.CheckConstraint(
                condition=Q(urgence=False, date_fin__gte=F("date_emission"))
                | Q(urgence=True, date_fin=F("date_soins"), date_soins__lte=F("date_emission")),
                name="bon_dates_coherentes",
                violation_error_message=VALIDITE_INCOHERENTE,
            ),
            models.CheckConstraint(
                condition=Q(agent_matricule__regex=r"\S")
                & Q(agent_nom__regex=r"\S")
                & Q(beneficiaire_nom__regex=r"\S")
                & Q(prestataire_nom__regex=r"\S")
                & Q(type_soin_nom__regex=r"\S"),
                name="bon_noms_gardes",
                violation_error_message=BON_INCOMPLET,
            ),
        ]

    def __str__(self):
        return f"{self.numero} — {self.beneficiaire_nom}"

    @property
    def dependant(self):
        return self.conjoint or self.enfant

    @property
    def lien(self) -> Lien:
        if self.conjoint_id:
            return Lien.CONJOINT
        return Lien.ENFANT if self.enfant_id else Lien.AGENT

    def clean(self):
        super().clean()
        if self.dependant is not None and self.dependant.agent_id != self.agent_id:
            raise ValidationError({"beneficiaire": [PAS_SON_DEPENDANT]})

    def save(self, **kwargs):
        if not self._state.adding:
            modifiable = type(self)._base_manager.filter(
                pk=self.pk, operation__statut=StatutOperation.REJETEE
            )
            if not modifiable.exists():
                raise PermissionError(BON_FIGE)
        super().save(**kwargs)


class ImpressionBon(NonSupprimable, BaseModel):
    """One print of a voucher: when is date_creation, by whom cree_par (voucher printing D11).
    Written by apps.social.bons.imprimer only. The second one and the next are duplicates."""

    module = "social"

    bon = models.ForeignKey(
        BonDeSoins, verbose_name="bon", on_delete=models.PROTECT, related_name="impressions"
    )
    rang = models.PositiveSmallIntegerField("rang")

    class Meta:
        verbose_name = "impression d'un bon"
        verbose_name_plural = "impressions des bons"
        ordering = ["bon", "rang"]
        default_permissions = ("view", "add")
        constraints = [
            models.UniqueConstraint(fields=["bon", "rang"], name="impression_rang_unique"),
            models.CheckConstraint(condition=Q(rang__gt=0), name="impression_rang_positif"),
        ]

    def __str__(self):
        return f"{self.bon.numero}, impression n° {self.rang}"

    def save(self, **kwargs):
        if not self._state.adding:
            raise PermissionError(IMPRESSION_FIGEE)
        super().save(**kwargs)


UTILISATION_FIGEE = (
    "Le jour d'utilisation ne se modifie pas : retirez-le, puis indiquez le bon jour."
)
ANNULATION_FIGEE = "Une annulation est définitive."
DEJA_UTILISE = "Ce bon est déjà marqué utilisé."
DEJA_ANNULE = "Ce bon est déjà annulé."
MOTIF_ANNULATION = "Indiquez le motif de l'annulation."


class UtilisationBon(NonSupprimable, BaseModel):
    """The day a voucher was used, as Social learnt it (voucher lifecycle D4). A wrong one is
    withdrawn, once, and stays (D5). Written by apps.social.bons only."""

    module = "social"

    bon = models.ForeignKey(
        BonDeSoins, verbose_name="bon", on_delete=models.PROTECT, related_name="utilisations"
    )
    date_soins = models.DateField("jour des soins")
    retiree = models.BooleanField("retirée", default=False)

    class Meta:
        verbose_name = "utilisation d'un bon"
        verbose_name_plural = "utilisations des bons"
        ordering = ["bon", "pk"]
        default_permissions = NO_DELETE
        constraints = [
            models.UniqueConstraint(
                fields=["bon"], condition=Q(retiree=False), name="utilisation_unique",
                violation_error_message=DEJA_UTILISE,
            ),
        ]  # fmt: skip

    def __str__(self):
        return f"{self.bon.numero}, utilisé le {self.date_soins:%d/%m/%Y}"

    def save(self, **kwargs):
        if not self._state.adding:
            avant = type(self)._base_manager.get(pk=self.pk)
            memes = (avant.bon_id, avant.date_soins) == (self.bon_id, self.date_soins)
            if avant.retiree or not memes:
                raise PermissionError(UTILISATION_FIGEE)
        super().save(**kwargs)


class AnnulationBon(NonSupprimable, BaseModel):
    """The end of a voucher issued by mistake or no longer wanted, for good (voucher lifecycle D6).
    Written by apps.social.bons only."""

    module = "social"

    bon = models.OneToOneField(
        BonDeSoins, verbose_name="bon", on_delete=models.PROTECT, related_name="annulation",
        error_messages={"unique": DEJA_ANNULE},
    )  # fmt: skip
    motif = models.CharField("motif", max_length=255)

    class Meta:
        verbose_name = "annulation d'un bon"
        verbose_name_plural = "annulations des bons"
        ordering = ["pk"]
        default_permissions = ("view", "add")
        permissions = [("annuler_urgence", "Peut annuler un bon d'urgence validé")]
        constraints = [
            models.CheckConstraint(
                condition=Q(motif__regex=r"\S"),
                name="annulation_motivee",
                violation_error_message=MOTIF_ANNULATION,
            ),
        ]

    def __str__(self):
        return f"{self.bon.numero}, annulé"

    def save(self, **kwargs):
        if not self._state.adding:
            raise PermissionError(ANNULATION_FIGEE)
        super().save(**kwargs)


# The invoices of the providers (invoice entry).

FACTURE_EXISTE = "Ce prestataire a déjà une facture avec ce numéro."
FACTURE_RENSEIGNEE = "Indiquez le numéro de la facture."
FACTURE_FIGEE = "Cette facture n'est plus en saisie : elle ne se modifie pas."
FACTURE_PRESTATAIRE = "Cette facture a des lignes : son prestataire ne change plus."
MOIS_ENTIER = "Le mois commence le premier jour."
TOTAL_POSITIF = "Le total ne peut pas être négatif."
ANNULATION_MOTIF = "Une facture annulée porte un motif, une autre n'en a pas."
PATIENT_OBLIGATOIRE = "Indiquez le patient."
ACTE_OBLIGATOIRE = "Indiquez le code ou le libellé de l'acte."
QUANTITE_POSITIVE = "La quantité doit être supérieure à zéro."
MONTANT_POSITIF = "Un montant ne peut pas être négatif."
LIGNE_FIGEE = "Cette ligne est retirée ou sa facture n'est plus en saisie."


# A submitted invoice no longer changes, until it is rejected (dispute statement D6).
FIGEES = (StatutOperation.SOUMISE, StatutOperation.A_APPROUVER, StatutOperation.VALIDEE)
DECISION_INCOMPLETE = "Donnez le motif de votre décision."
DECISION_BORNES = "Le montant admis va de zéro au montant de la ligne."


class EtatFacture(models.TextChoices):
    SAISIE = "saisie", "En saisie"
    ANNULEE = "annulee", "Annulée"


class FactureSoins(NonSupprimable, BaseModel):
    """A provider's invoice for a month, as it was received (invoice entry D1 to D5). Written by
    apps.social.factures only."""

    module = "social"

    prestataire = models.ForeignKey(
        Prestataire, verbose_name="prestataire", on_delete=models.PROTECT, related_name="factures"
    )
    numero = models.CharField("numéro", max_length=50)
    mois = models.DateField("mois", help_text="Le premier jour du mois facturé.")
    date_facture = models.DateField("date de la facture")
    devise = models.CharField("devise", max_length=3, choices=Devise.choices)
    # What the provider wrote, never the sum of the lines (D5).
    total_annonce = models.DecimalField("total annoncé", max_digits=14, decimal_places=2)
    etat = models.CharField(
        "état", max_length=10, choices=EtatFacture.choices, default=EtatFacture.SAISIE
    )
    motif_annulation = models.CharField("motif de l'annulation", max_length=255, blank=True)
    # Its circuit, from the first submission on (dispute statement D3).
    operation = models.OneToOneField(
        "validations.Operation", verbose_name="validation", on_delete=models.PROTECT, null=True,
        blank=True, editable=False, related_name="facture_soins",
    )  # fmt: skip
    # The rate of its month, kept at the submission; None: no share (agent share D8).
    quote_part = models.PositiveSmallIntegerField(
        "quote-part de l'agent (%)", null=True, blank=True, editable=False
    )
    a_payer = models.DecimalField(
        "montant à payer", max_digits=14, decimal_places=2, null=True, blank=True, editable=False,
        help_text="Celui de la dernière soumission.",
    )  # fmt: skip
    # For the audit log, which does not list the lines of an import (D9).
    fichier_nom = models.CharField("fichier importé", max_length=255, blank=True)
    nombre_importe = models.PositiveIntegerField("lignes importées", default=0)

    class Meta:
        verbose_name = "facture de soins"
        verbose_name_plural = "factures de soins"
        ordering = ["-mois", "-pk"]
        default_permissions = NO_DELETE
        constraints = [
            models.UniqueConstraint(
                "prestataire", Upper("numero"), condition=~Q(etat="annulee"),
                name="facture_numero_unique", violation_error_message=FACTURE_EXISTE,
            ),
            models.CheckConstraint(
                condition=Q(numero__regex=r"\S"), name="facture_numero_renseigne",
                violation_error_message=FACTURE_RENSEIGNEE,
            ),
            models.CheckConstraint(
                condition=Q(mois__day=1), name="facture_mois_entier",
                violation_error_message=MOIS_ENTIER,
            ),
            models.CheckConstraint(
                condition=Q(total_annonce__gte=0), name="facture_total_positif",
                violation_error_message=TOTAL_POSITIF,
            ),
            models.CheckConstraint(
                condition=Q(devise__in=Devise.values), name="facture_devise_connue",
                violation_error_message=DEVISE_INCONNUE,
            ),
            models.CheckConstraint(
                condition=Q(etat="annulee", motif_annulation__regex=r"\S")
                | (Q(etat__in=EtatFacture.values, motif_annulation="") & ~Q(etat="annulee")),
                name="facture_annulation_motivee", violation_error_message=ANNULATION_MOTIF,
            ),
        ]  # fmt: skip

    def __str__(self):
        return f"Facture {self.numero} — {self.prestataire}, {self.mois:%m/%Y}"

    @property
    def figee(self) -> bool:
        """Submitted: its amounts are those kept on its lines (dispute statement D4)."""
        return self.operation is not None and self.operation.statut in FIGEES

    @property
    def en_saisie(self) -> bool:
        return self.etat == EtatFacture.SAISIE and not self.figee

    @property
    def situation(self) -> tuple[str, str]:
        """Where it stands, for the screens: « En saisie », « Annulée », or its circuit's status."""
        if self.etat == EtatFacture.ANNULEE or self.operation is None:
            return self.etat, self.get_etat_display()
        return self.operation.statut, self.operation.get_statut_display()

    def normalise(self) -> None:
        for champ in ("numero", "motif_annulation"):
            setattr(self, champ, " ".join((getattr(self, champ) or "").split()))

    def clean(self):
        super().clean()
        self.normalise()
        # Here, so that the message comes beside its field.
        autres = FactureSoins.objects.filter(
            prestataire=self.prestataire_id, numero__iexact=self.numero
        ).exclude(Q(pk=self.pk) | Q(etat=EtatFacture.ANNULEE))
        if self.numero and autres.exists():
            raise ValidationError({"numero": [FACTURE_EXISTE]})

    def save(self, **kwargs):
        self.normalise()
        if not self._state.adding:
            avant = type(self)._base_manager.get(pk=self.pk)
            if avant.etat == EtatFacture.ANNULEE:
                raise PermissionError(FACTURE_FIGEE)
        super().save(**kwargs)


class LigneQuerySet(BaseQuerySet):
    def en_compte(self) -> "LigneQuerySet":
        """The lines of the invoices not cancelled, without those withdrawn."""
        return self.filter(retiree=False).exclude(facture__etat=EtatFacture.ANNULEE)

    def facturees(self) -> "LigneQuerySet":
        """Those that take their voucher: not a line a submitted invoice refuses to pay, which the
        provider may invoice again (dispute statement D7)."""
        return self.en_compte().exclude(facture__operation__statut__in=FIGEES, retenu=0)


class LigneFacture(NonSupprimable, BaseModel):
    """A line as the provider wrote it, right or wrong (invoice entry D3, D4). Withdrawn, it stays
    in the database and counts no more."""

    module = "social"

    facture = models.ForeignKey(
        FactureSoins, verbose_name="facture", on_delete=models.PROTECT, related_name="lignes"
    )
    rang = models.PositiveIntegerField("rang", editable=False)
    numero_bon = models.CharField("numéro du bon", max_length=30, blank=True, db_index=True)
    patient = models.CharField(
        "patient", max_length=310, error_messages={"blank": PATIENT_OBLIGATOIRE}
    )
    date_soins = models.DateField("date des soins")
    code = models.CharField("code de l'acte", max_length=30, blank=True)
    libelle = models.CharField("libellé de l'acte", max_length=250, blank=True)
    quantite = models.DecimalField("quantité", max_digits=8, decimal_places=2, default=Decimal(1))
    prix_unitaire = models.DecimalField("prix unitaire", max_digits=12, decimal_places=2)
    montant = models.DecimalField("montant", max_digits=14, decimal_places=2)
    retiree = models.BooleanField("retirée", default=False, editable=False)

    # Social's own decision, in place of the control's (dispute statement D1).
    admis = models.DecimalField(
        "montant admis par décision", max_digits=14, decimal_places=2, null=True, blank=True
    )
    motif_admis = models.CharField("motif de la décision", max_length=255, blank=True)
    # What the last submission kept: the amount admitted, and [anomaly, reason] (D4).
    retenu = models.DecimalField(
        "montant retenu", max_digits=14, decimal_places=2, null=True, blank=True, editable=False
    )
    constats = models.JSONField("anomalies constatées", default=list, blank=True, editable=False)

    objects = LigneQuerySet.as_manager()

    class Meta:
        verbose_name = "ligne de facture"
        verbose_name_plural = "lignes de facture"
        ordering = ["facture", "rang"]
        default_permissions = NO_DELETE
        constraints = [
            models.UniqueConstraint(fields=["facture", "rang"], name="ligne_rang_unique"),
            models.CheckConstraint(
                condition=Q(patient__regex=r"\S"), name="ligne_patient",
                violation_error_message=PATIENT_OBLIGATOIRE,
            ),
            models.CheckConstraint(
                condition=Q(code__regex=r"\S") | Q(libelle__regex=r"\S"), name="ligne_acte",
                violation_error_message=ACTE_OBLIGATOIRE,
            ),
            models.CheckConstraint(
                condition=Q(quantite__gt=0), name="ligne_quantite_positive",
                violation_error_message=QUANTITE_POSITIVE,
            ),
            models.CheckConstraint(
                condition=Q(admis__isnull=True, motif_admis="")
                | Q(admis__isnull=False, motif_admis__regex=r"\S"),
                name="ligne_decision_motivee", violation_error_message=DECISION_INCOMPLETE,
            ),
            models.CheckConstraint(
                condition=Q(admis__isnull=True) | Q(admis__gte=0, admis__lte=models.F("montant")),
                name="ligne_admis_borne", violation_error_message=DECISION_BORNES,
            ),
            models.CheckConstraint(
                condition=Q(prix_unitaire__gte=0, montant__gte=0), name="ligne_montants_positifs",
                violation_error_message=MONTANT_POSITIF,
            ),
        ]  # fmt: skip

    def __str__(self):
        return f"Ligne {self.rang}, {self.patient} ({self.facture})"

    def normalise(self) -> None:
        for champ in ("numero_bon", "patient", "code", "libelle", "motif_admis"):
            setattr(self, champ, " ".join((getattr(self, champ) or "").split()))
        self.code, self.numero_bon = self.code.upper(), numero_de_bon(self.numero_bon)

    def clean(self):
        super().clean()
        self.normalise()
        erreurs = {}
        if not (self.code or self.libelle):
            erreurs["code"] = [ACTE_OBLIGATOIRE]
        if self.quantite is not None and self.quantite <= 0:
            erreurs["quantite"] = [QUANTITE_POSITIVE]
        for champ in ("prix_unitaire", "montant"):
            valeur = getattr(self, champ)
            if valeur is not None and valeur < 0:
                erreurs[champ] = [MONTANT_POSITIF]
        if erreurs:
            raise ValidationError(erreurs)

    def save(self, **kwargs):
        self.normalise()
        super().save(**kwargs)


EXCLUSION_FIGEE = "Une exclusion ne change pas : seule sa fin s'avance, une fois validée."
EXCLUSION_DATES = "Le dernier jour précède le premier."
EXCLUSION_FAMILLE = "Choisissez toute la famille ou une seule personne."


class Exclusion(NonSupprimable, BaseModel):
    """Somebody without medical cover for a time (exclusions D1 to D6, specs/2026-12-28-exclusions-
    agent-share). Written by apps.social.exclusions only; it counts once validated."""

    module = "social"

    agent = models.ForeignKey(
        "agents.Agent", verbose_name="agent", on_delete=models.PROTECT, related_name="exclusions"
    )
    # The agent and all the dependants; otherwise the wife or the child given, or the agent alone.
    famille = models.BooleanField("toute la famille", default=False)
    conjoint = models.ForeignKey(
        "agents.Conjoint", verbose_name="épouse", on_delete=models.PROTECT, null=True, blank=True,
        related_name="exclusions",
    )  # fmt: skip
    enfant = models.ForeignKey(
        "agents.Enfant", verbose_name="enfant", on_delete=models.PROTECT, null=True, blank=True,
        related_name="exclusions",
    )  # fmt: skip
    date_debut = models.DateField("premier jour")
    date_fin = models.DateField("dernier jour", null=True, blank=True)
    motif = models.CharField("motif", max_length=255)
    operation = models.OneToOneField(
        "validations.Operation", verbose_name="validation", on_delete=models.PROTECT,
        editable=False, related_name="exclusion_soins",
    )  # fmt: skip

    class Meta:
        verbose_name = "exclusion des soins"
        verbose_name_plural = "exclusions des soins"
        ordering = ["-date_debut", "-pk"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(conjoint__isnull=True, enfant__isnull=True)
                | Q(famille=False, enfant__isnull=True)
                | Q(famille=False, conjoint__isnull=True),
                name="exclusion_une_portee", violation_error_message=EXCLUSION_FAMILLE,
            ),
            models.CheckConstraint(
                condition=Q(date_fin__isnull=True) | Q(date_fin__gte=models.F("date_debut")),
                name="exclusion_dates_ordonnees", violation_error_message=EXCLUSION_DATES,
            ),
            models.CheckConstraint(condition=Q(motif__regex=r"\S"), name="exclusion_motif"),
        ]  # fmt: skip

    def __str__(self):
        return f"{self.qui}, du {fr(self.date_debut)}"

    @property
    def dependant(self):
        return self.conjoint or self.enfant

    @property
    def qui(self) -> str:
        if self.famille:
            return f"{self.agent} et sa famille"
        return str(self.dependant or self.agent)

    def clean(self):
        super().clean()
        if self.dependant is not None and self.dependant.agent_id != self.agent_id:
            raise ValidationError({"beneficiaire": [PAS_SON_DEPENDANT]})

    def save(self, **kwargs):
        if not self._state.adding:
            avant = type(self)._base_manager.select_related("operation").get(pk=self.pk)
            champs = ("agent_id", "famille", "conjoint_id", "enfant_id", "date_debut", "motif",
                      "operation_id")  # fmt: skip
            avance = self.date_fin == avant.date_fin or (
                self.date_fin is not None
                and (avant.date_fin is None or self.date_fin < avant.date_fin)
                and avant.operation.statut == StatutOperation.VALIDEE
            )
            if not avance or any(getattr(self, c) != getattr(avant, c) for c in champs):
                raise PermissionError(EXCLUSION_FIGEE)
        super().save(**kwargs)


class QuotePart(NonSupprimable, BaseModel):
    """What an agent owes on a validated invoice, taken into a month's pay (agent share D9, D11).
    Written by apps.social.quotes_parts only. Its entry removed, it waits to be taken again."""

    module = "paie"  # an amount, and nothing of the care

    facture = models.ForeignKey(
        FactureSoins, verbose_name="facture", on_delete=models.PROTECT, related_name="quotes_parts"
    )
    agent = models.ForeignKey(
        "agents.Agent", verbose_name="agent", on_delete=models.PROTECT,
        related_name="quotes_parts",
    )  # fmt: skip
    montant = models.DecimalField("montant", max_digits=14, decimal_places=2)
    saisie = models.ForeignKey(
        "paie.SaisiePaie", verbose_name="saisie de paie", on_delete=models.SET_NULL, null=True,
        blank=True, related_name="quotes_parts",
    )  # fmt: skip

    class Meta:
        verbose_name = "quote-part des soins"
        verbose_name_plural = "quotes-parts des soins"
        ordering = ["facture", "agent"]
        default_permissions = ()
        constraints = [
            models.UniqueConstraint(fields=["facture", "agent"], name="quotepart_unique"),
            models.CheckConstraint(condition=Q(montant__gt=0), name="quotepart_positive"),
        ]

    def __str__(self):
        return f"{self.agent}, {self.montant} {self.facture.devise}"
