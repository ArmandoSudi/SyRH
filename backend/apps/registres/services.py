"""Entering people and their periods, changing and cancelling them, for the registers of
apps.registres.models. The decision numbers are those of specs/2026-12-08-interns.

Each action locks the person first, so two entries at once cannot overlap. Refusals are French
ValidationErrors on their field. Submitting, validating and rejecting go through
apps.validations, which calls verifier() each time.
"""

from datetime import date

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.agents.documents import clean_original_name, lire_fichier
from apps.agents.recherche import sans_accents
from apps.referentiels.models import fr
from apps.validations import services
from apps.validations.models import EN_COURS, MODIFIABLES, Operation, StatutOperation, TypeOperation

from .models import FIN_AVANT_DEBUT, Changement, DocumentPersonne, Periode, Personne

IDENTITE = ("nom", "postnom", "prenom", "sexe", "date_naissance", "lieu_naissance", "nationalite")
CONTACT = ("telephone", "courriel")
MOTIF_REQUIS = "Indiquez le motif."
DOUBLONS_MAX = 10


class Registre:
    """A subclass names its models, operation types and messages."""

    personne: type[Personne]
    periode: type[Periode]
    changement: type[Changement]
    document: type[DocumentPersonne]
    periodes: str  # the person's reverse name for their periods
    type_periode: str
    type_changement: str
    changement_de: str  # the operation's reverse name for a change
    liees: tuple[str, ...]  # what charger() reads with a period

    IDENTITE_FIXE: str
    PAS_VALIDE: str
    MEME_FIN: str
    CHANGEMENT_EN_ATTENTE: str
    CHANGEMENT_ANCIEN: str
    ANNULE: str
    ENGAGE_DEJA: str
    ENGAGEMENT_EN_ATTENTE: str
    CONTRAT_TROP_TOT: str

    @property
    def app(self) -> str:
        return self.personne._meta.app_label

    def verrouiller(self, personne_id: int) -> Personne:
        return self.personne.objects.select_for_update().get(pk=personne_id)

    def charger(self, periode_id: int) -> Periode:
        """The period with its actual last day and status."""
        return self.periode.objects.complets().select_related(*self.liees).get(pk=periode_id)

    def periodes_de(self, personne: Personne):
        return getattr(personne, self.periodes)

    def doublons(self, nom: str, date_naissance: date):
        """D4: the people with the same name, case and accents ignored, and birth date."""
        return self.personne.objects.filter(
            nom__unaccent__iexact=sans_accents(nom.strip()), date_naissance=date_naissance
        )[:DOUBLONS_MAX]

    def ouvrir(self, type_operation: str, auteur) -> Operation:
        return Operation.objects.create(
            type_operation=type_operation, auteur=auteur, cree_par=auteur, modifie_par=auteur
        )

    def identite(self, personne: Personne | None, data: dict, auteur) -> Personne:
        """A new person, or a correction (D5)."""
        if personne is None:
            personne = self.personne(cree_par=auteur)
        else:
            personne = self.verrouiller(personne.pk)
        avant = {name: getattr(personne, name) for name in IDENTITE}
        for name, value in data.items():
            setattr(personne, name, value)
        personne.modifie_par = auteur
        personne.full_clean()
        change = any(avant[name] != getattr(personne, name) for name in IDENTITE)
        if (
            personne.pk
            and change
            and not auteur.has_perm(f"{self.app}.corriger_identite")
            and self.periodes_de(personne).exclude(operation__statut__in=MODIFIABLES).exists()
        ):
            raise PermissionDenied(self.IDENTITE_FIXE)
        personne.save()
        return personne

    @transaction.atomic
    def corriger_identite(self, personne: Personne, data: dict, auteur) -> Personne:
        return self.identite(personne, data, auteur)

    @transaction.atomic
    def ajouter_periode(self, personne: Personne, data: dict, auteur, soumettre: bool) -> Periode:
        personne = self.verrouiller(personne.pk)
        periode = self.periode(
            **{self.periode.PERSONNE: personne}, cree_par=auteur, modifie_par=auteur, **data
        )
        periode.full_clean(exclude=["operation"])
        periode.operation = self.ouvrir(self.type_periode, auteur)
        periode.save()
        if soumettre:
            services.soumettre(periode.operation, auteur)
        return periode

    def ajouter_personne(self, identite: dict, data: dict, auteur, soumettre: bool) -> Personne:
        """D1, D2: the person and their first period, or neither; the errors of both."""
        errors: dict[str, list[str]] = {}
        with transaction.atomic():
            personne = None
            try:
                personne = self.identite(None, identite, auteur)
            except ValidationError as error:
                errors.update(error.message_dict)
            try:
                if personne is None:
                    periode = self.periode(**data)
                    periode.full_clean(exclude=["operation", self.periode.PERSONNE])
                else:
                    self.ajouter_periode(personne, data, auteur, soumettre)
            except ValidationError as error:
                if not hasattr(error, "error_dict"):  # the circuit's
                    raise
                errors.update(error.message_dict)
            if errors:
                raise ValidationError(errors)
        return personne

    @transaction.atomic
    def corriger_periode(self, periode: Periode, data: dict, auteur, soumettre: bool) -> Periode:
        """D5: while it is a draft or rejected."""
        self.verrouiller(periode.personne_id)
        periode = self.charger(periode.pk)
        for name, value in data.items():
            setattr(periode, name, value)
        periode.modifie_par = auteur
        periode.full_clean()
        periode.save()
        if soumettre:
            services.soumettre(periode.operation, auteur)
        return periode

    def refus_changement(self, periode: Periode) -> str | None:
        """A register's own reason why a validated period no longer changes."""
        return None

    def refus_annulation(self, periode: Periode) -> str | None:
        """A register's own reason why a validated period is not cancelled."""
        return self.refus_changement(periode)

    def refus_fin(self, periode: Periode, fin: date) -> str | None:
        """A register's own reason why a period may not end on that day."""
        return None

    def verifier_changement(
        self, periode: Periode, changement: Changement
    ) -> dict[str, list[str]]:  # fmt: skip
        """D6, D18: why a new last day cannot move on, by field. `periode` is from charger()."""
        if periode.personne.agent_id:
            return {"__all__": [periode.DEJA_ENGAGE]}
        if periode.date_annulation:
            return {"__all__": [self.ANNULE]}
        if periode.operation.statut != StatutOperation.VALIDEE:
            return {"__all__": [self.PAS_VALIDE]}
        if refus := self.refus_changement(periode):
            return {"__all__": [refus]}
        autres = periode.changements.exclude(pk=changement.pk)
        if autres.exclude(operation__statut__in=(StatutOperation.VALIDEE, StatutOperation.REJETEE)):
            return {"__all__": [self.CHANGEMENT_EN_ATTENTE]}
        if changement.pk and autres.filter(pk__gt=changement.pk).exists():
            return {"__all__": [self.CHANGEMENT_ANCIEN]}
        errors: dict[str, list[str]] = {}
        if not changement.motif.strip():
            errors["motif"] = [MOTIF_REQUIS]
        if changement.date_fin < periode.date_debut:
            errors["date_fin"] = [FIN_AVANT_DEBUT]
        elif changement.date_fin == periode.fin:
            errors["date_fin"] = [self.MEME_FIN.format(jour=fr(periode.fin))]
        elif refus := self.refus_fin(periode, changement.date_fin):
            errors["date_fin"] = [refus]
        else:
            periode.check_chevauchement(changement.date_fin, errors)
        return errors

    @transaction.atomic
    def changer_fin(
        self, periode: Periode, date_fin: date, motif: str, auteur, changement=None
    ) -> Changement:
        """D6: a new last day, or the correction of the last rejected one, submitted at once."""
        self.verrouiller(periode.personne_id)
        periode = self.charger(periode.pk)
        if changement is None:
            changement = self.changement(**{self.changement.PERIODE: periode}, cree_par=auteur)
        changement.date_fin = date_fin
        changement.motif = motif.strip()
        changement.modifie_par = auteur
        errors = self.verifier_changement(periode, changement)
        if errors:
            raise ValidationError(errors)
        if changement.pk is None:
            changement.operation = self.ouvrir(self.type_changement, auteur)
        changement.save()
        changement.operation = services.soumettre(changement.operation, auteur)
        return changement

    @transaction.atomic
    def annuler(self, periode: Periode, motif: str, auteur) -> Periode:
        """D7: a validated period that did not take place."""
        self.verrouiller(periode.personne_id)
        periode = self.charger(periode.pk)
        if periode.date_annulation or periode.operation.statut != StatutOperation.VALIDEE:
            raise ValidationError(self.PAS_VALIDE)
        if refus := self.refus_annulation(periode):
            raise ValidationError(refus)
        if periode.changements.filter(operation__statut__in=EN_COURS).exists():
            raise ValidationError(self.CHANGEMENT_EN_ATTENTE)
        motif = (motif or "").strip()
        if not motif:
            raise ValidationError({"motif_annulation": [MOTIF_REQUIS]})
        periode.date_annulation = timezone.now()
        periode.motif_annulation = motif
        periode.annule_par = auteur
        periode.modifie_par = auteur
        periode.save(update_fields=["date_annulation", "motif_annulation", "annule_par"])
        return periode

    def dernier_jour(self, personne: Personne) -> date | None:
        """The day the first contract must follow: the actual end of their last period."""
        return self.periodes_de(personne).valides().complets().aggregate(jour=Max("fin"))["jour"]

    def refus_engagement(self, personne: Personne) -> str | None:
        """D18: why a person cannot be hired now, whatever the contract."""
        if personne.agent_id:
            return self.ENGAGE_DEJA
        periodes = self.periodes_de(personne)
        if (
            periodes.filter(operation__statut__in=EN_COURS).exists()
            or periodes.filter(changements__operation__statut__in=EN_COURS).exists()
        ):
            return self.ENGAGEMENT_EN_ATTENTE
        return None

    def contrat_trop_tot(self, personne: Personne, debut: date) -> str | None:
        """D18: the first contract starts after their last day."""
        fin = self.dernier_jour(personne)
        return self.CONTRAT_TROP_TOT.format(jour=fr(fin)) if fin and debut <= fin else None

    def lier_agent(self, personne: Personne, agent, auteur) -> None:
        """D17, in the hiring's transaction, with the person locked."""
        personne.agent = agent
        personne.modifie_par = auteur
        personne.save()

    def deposer(self, personne: Personne, titre: str, fichier, auteur) -> DocumentPersonne:
        """D11: the checks of the agents' documents, then the encrypted file."""
        content, mime = lire_fichier(fichier)
        document = self.document(
            **{self.document.PERSONNE: personne},
            titre=titre.strip(),
            nom_original=clean_original_name(getattr(fichier, "name", ""), mime),
            type_mime=mime,
            taille=len(content),
            cree_par=auteur,
            modifie_par=auteur,
        )
        document.full_clean(exclude=["fichier"])
        try:
            with transaction.atomic():
                document.fichier.save("document", ContentFile(content), save=False)
                document.save()
        except Exception:
            # No row, so no file.
            if document.fichier.name:
                document.fichier.storage.delete(document.fichier.name)
            raise
        return document

    def verifier(self, operation: Operation) -> list[str]:
        """Why a period, its change or the person's hiring cannot move on: they were hired
        meanwhile, or, when a draft or rejected entry is sent again, a check that no longer
        holds."""
        errors: dict[str, list[str]] = {}
        if operation.type_operation == self.type_periode:
            periode = self.periode.objects.get(operation=operation)
            if periode.personne.agent_id:
                return [periode.DEJA_ENGAGE]
            if operation.statut in MODIFIABLES:
                periode.check_saisie(errors)
                periode.check_chevauchement(periode.date_fin, errors)
        elif operation.type_operation == self.type_changement:
            changement = getattr(operation, self.changement_de)
            errors = self.verifier_changement(self.charger(changement.periode_id), changement)
        elif operation.type_operation == TypeOperation.ENGAGEMENT:
            # A contract corrected since the hiring (D18).
            personne = self.personne.objects.filter(agent=operation.agent_id).first()
            premier = operation.contrats.order_by("date_debut").first()
            if personne and premier:
                refus = self.contrat_trop_tot(personne, premier.date_debut)
                return [refus] if refus else []
        return [message for messages in errors.values() for message in messages]
