"""Absences: the record and its rules. See specs/2026-12-06-absences (D1 to D8, D12, D18)."""

import importlib
from datetime import date

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.audit.models import EntreeAudit
from apps.referentiels.models import REGLE_FIXE, TypeAbsence, TypeDocument
from apps.validations.models import StatutOperation as S
from apps.validations.models import TypeOperation
from apps.validations.testing import D2015

from .models import (
    ABSENCE_AGENT_FIXED,
    ABSENCE_CHEVAUCHE,
    ABSENCE_FIN_AVANT_DEBUT,
    ABSENCE_HORS_CONTRAT,
    ABSENCE_NEVER_DELETED,
    ABSENCE_SUSPENDU,
    ABSENCE_VALIDEE,
    TYPE_FERME,
    Absence,
    Contrat,
    StatutAbsence,
)
from .test_sortie_agent import Base as SortieBase

DEBUT = date(2025, 3, 10)
FIN = date(2025, 3, 14)


def errors_of(row) -> dict:
    try:
        row.full_clean()
    except ValidationError as error:
        return error.message_dict
    return {}


class Base(SortieBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.cmd = TypeDocument.objects.create(code="TCMD", nom="Certificat médical",
                                              date_ouverture=D2015)  # fmt: skip
        cls.conge = TypeAbsence.objects.create(code="TCA", nom="Congé annuel", compte_conge=True,
                                               date_ouverture=D2015)  # fmt: skip
        cls.maladie = TypeAbsence.objects.create(
            code="TMAL", nom="Maladie", effet_paie="retenue_salaire", type_document=cls.cmd,
            duree_max=6, unite_duree="mois", date_ouverture=D2015,
        )  # fmt: skip
        cls.circ = TypeAbsence.objects.create(code="TCC", nom="Congé de circonstance",
                                              duree_max=5, unite_duree="jours",
                                              date_ouverture=D2015)  # fmt: skip
        cls.libre = TypeAbsence.objects.create(code="TAUT", nom="Absence autorisée",
                                               avec_validation=False,
                                               date_ouverture=D2015)  # fmt: skip

    def absence(self, type_=None, debut=DEBUT, fin=FIN, *, agent=None, **extra) -> Absence:
        return Absence(agent=agent or self.attache.agent, type=type_ or self.conge,
                       date_debut=debut, date_fin=fin, motif="Repos", **extra)  # fmt: skip

    def absenter(self, *args, statut=S.VALIDEE, **kwargs) -> Absence:
        row = self.absence(*args, **kwargs)
        row.full_clean()
        row.cree_par = self.attache
        row.save()
        if statut is None:
            return row
        return self.attacher(row, TypeOperation.ABSENCE, statut)


class RecordTests(Base):
    def test_saved_with_its_piece_length_and_status_and_audited(self):
        row = self.absenter(self.maladie, statut=S.BROUILLON)
        self.assertEqual(row.piece_exigee, "TCMD")
        self.assertEqual(row.duree, 5)
        self.assertEqual(row.statut, StatutAbsence.BROUILLON)
        self.assertEqual(row.evenement, "absence")
        entry = EntreeAudit.objects.get(table__model="absence", objet_id=row.pk, action="creation")
        self.assertEqual(entry.auteur, self.attache)

    def test_never_deleted_and_never_moved(self):
        row = self.absenter(statut=S.BROUILLON)
        with self.assertRaisesMessage(PermissionError, ABSENCE_NEVER_DELETED):
            row.delete()
        row.agent = self.chef_bureau.agent
        self.assertEqual(errors_of(row)["agent"], [ABSENCE_AGENT_FIXED])

    def test_status_from_the_operation_or_its_own(self):
        row = self.absenter(self.libre, statut=None)
        self.assertEqual(row.statut, StatutAbsence.VALIDEE)
        self.assertEqual(Absence.objects.with_statut().get(pk=row.pk).statut, "validee")
        rejected = self.absenter(debut=date(2025, 4, 1), fin=date(2025, 4, 2), statut=S.REJETEE)
        self.assertEqual(Absence.objects.with_statut().get(pk=rejected.pk).statut, "rejetee")

    def test_last_day_before_the_first_refused_by_the_database_too(self):
        row = self.absence(fin=date(2025, 3, 9))
        self.assertEqual(errors_of(row)["date_fin"], [ABSENCE_FIN_AVANT_DEBUT])
        with self.assertRaisesMessage(IntegrityError, "absence_fin_apres_debut"), \
                transaction.atomic():  # fmt: skip
            Absence._base_manager.bulk_create([row])

    def test_validated_absence_frozen(self):
        row = self.absenter()
        row.motif = "Autre"
        self.assertEqual(errors_of(row)["__all__"], [ABSENCE_VALIDEE])


class TypeRuleTests(Base):
    def test_type_closed_on_the_first_day(self):
        self.conge.date_fermeture = DEBUT
        self.conge.save()
        self.assertEqual(errors_of(self.absence())["type"],
                         [TYPE_FERME.format(ref="TCA", jour="10/03/2025")])  # fmt: skip

    def test_longest_in_days(self):
        self.assertEqual(errors_of(self.absence(self.circ, DEBUT, date(2025, 3, 14))), {})
        errors = errors_of(self.absence(self.circ, DEBUT, date(2025, 3, 15)))
        self.assertIn("5 jours au plus : l'absence en compte 6 jours", errors["date_fin"][0])

    def test_longest_in_months(self):
        self.assertEqual(errors_of(self.absence(self.maladie, DEBUT, date(2025, 9, 9))), {})
        errors = errors_of(self.absence(self.maladie, DEBUT, date(2025, 9, 10)))
        self.assertIn("6 mois au plus", errors["date_fin"][0])

    def test_no_overlap_whatever_the_type(self):
        self.absenter(statut=S.SOUMISE)
        errors = errors_of(self.absence(self.circ, date(2025, 3, 14), date(2025, 3, 17)))
        self.assertEqual(errors["date_debut"], [ABSENCE_CHEVAUCHE.format(
            type="Congé annuel", debut="10/03/2025", fin="14/03/2025")])  # fmt: skip
        self.assertEqual(errors_of(self.absence(self.circ, date(2025, 3, 15), date(2025, 3, 17))),
                         {})  # fmt: skip
        # Another agent is free.
        self.assertEqual(errors_of(self.absence(agent=self.chef_bureau.agent)), {})

    def test_rejected_and_cancelled_do_not_block_shortened_blocks_to_its_end(self):
        self.absenter(statut=S.REJETEE)
        self.assertEqual(errors_of(self.absence()), {})
        row = self.absenter(debut=date(2025, 4, 1), fin=date(2025, 4, 10))
        row.date_fin_reelle = date(2025, 4, 3)
        row.save(update_fields=["date_fin_reelle"])
        self.assertIn("date_debut", errors_of(self.absence(debut=date(2025, 4, 3),
                                                           fin=date(2025, 4, 4))))  # fmt: skip
        self.assertEqual(errors_of(self.absence(debut=date(2025, 4, 4), fin=date(2025, 4, 10))), {})
        from django.utils import timezone

        row.date_annulation, row.motif_annulation = timezone.now(), "Erreur"
        row.save(update_fields=["date_annulation", "motif_annulation"])
        self.assertEqual(errors_of(self.absence(debut=date(2025, 4, 1), fin=date(2025, 4, 3))), {})

    def test_only_under_contract(self):
        agent = self.agent("Nouveau")
        Contrat.objects.create(agent=agent, type_contrat=self.cdi, date_debut=date(2025, 3, 12))
        errors = errors_of(self.absence(agent=agent))
        self.assertEqual(errors["date_debut"], [ABSENCE_HORS_CONTRAT])
        self.assertEqual(errors_of(self.absence(agent=agent, debut=date(2025, 3, 12))), {})

    def test_contracts_end_to_end_cover_the_period(self):
        from apps.referentiels.models import TypeContrat

        cdd = TypeContrat.objects.create(code="TCDD", nom="CDD", duree_determinee=True,
                                         periode_essai=False, date_ouverture=D2015)  # fmt: skip
        agent = self.agent("Suivi")
        Contrat.objects.create(agent=agent, type_contrat=cdd, date_debut=date(2025, 1, 1),
                               date_fin=date(2025, 3, 11))  # fmt: skip
        Contrat.objects.create(agent=agent, type_contrat=cdd, date_debut=date(2025, 3, 12),
                               date_fin=date(2025, 12, 31))  # fmt: skip
        self.assertEqual(errors_of(self.absence(agent=agent)), {})
        self.assertIn("date_debut", errors_of(self.absence(agent=agent, fin=date(2026, 1, 2))))

    def test_not_after_the_exit(self):
        self.sortir(date(2025, 3, 12))
        errors = errors_of(self.absence())
        self.assertIn("date_fin", errors)
        self.assertEqual(errors_of(self.absence(debut=date(2025, 3, 11), fin=date(2025, 3, 12))),
                         {})  # fmt: skip

    def test_not_during_a_suspension(self):
        self.saisir(date(2025, 3, 13), date(2025, 6, 30))
        self.assertEqual(errors_of(self.absence())["date_debut"], [ABSENCE_SUSPENDU])
        self.assertEqual(errors_of(self.absence(fin=date(2025, 3, 12))), {})
        self.assertEqual(errors_of(self.absence(debut=date(2025, 4, 1), fin=date(2025, 4, 2)))
                         ["date_debut"], [ABSENCE_SUSPENDU])  # fmt: skip


class FixedTypeTests(Base):
    def test_rules_fixed_once_used_name_still_corrected(self):
        self.maladie.effet_paie = "transport_retenu"
        self.maladie.save()  # nothing uses it yet
        self.absenter(self.maladie, statut=S.BROUILLON)
        self.maladie.refresh_from_db()
        for field, value, libelle in (
            ("effet_paie", "remuneree", "l'effet sur la paie"),
            ("duree_max", 3, "la durée maximale"),
            ("avec_validation", False, "la validation"),
            ("type_document", None, "la pièce exigée"),
        ):
            row = TypeAbsence.objects.get(pk=self.maladie.pk)
            setattr(row, field, value)
            if field == "duree_max":
                row.unite_duree = "mois"
            with self.assertRaises(ValidationError) as caught:
                row.save()
            self.assertEqual(caught.exception.message_dict[field],
                             [REGLE_FIXE.format(objets="absences", regle=libelle)])  # fmt: skip
        row = TypeAbsence.objects.get(pk=self.maladie.pk)
        row.nom = "Maladie ordinaire"
        row.save()


class MaladieMigrationTests(Base):
    migration = importlib.import_module("apps.referentiels.migrations.0026_maladie_retenue_salaire")

    def run_migration(self):
        from django.apps import apps

        self.migration.corriger(apps, None)

    def seeded(self, effet="transport_retenu"):
        row = TypeAbsence.objects.filter(code="MAL").first()
        if row is None:
            row = TypeAbsence.objects.create(code="MAL", nom="Maladie", effet_paie=effet,
                                             date_ouverture=D2015)  # fmt: skip
        else:
            TypeAbsence.objects.filter(pk=row.pk).update_audited(None, effet_paie=effet)
        return TypeAbsence.objects.get(pk=row.pk)

    def test_seeded_maladie_is_retenue_sur_salaire_after_migrate(self):
        row = TypeAbsence.objects.get(code="MAL")
        self.assertEqual(row.effet_paie, "retenue_salaire")

    def test_seeded_maladie_corrected(self):
        row = self.seeded()
        self.run_migration()
        row.refresh_from_db()
        self.assertEqual(row.effet_paie, "retenue_salaire")

    def test_left_alone_when_changed_or_used(self):
        row = self.seeded("non_remuneree")
        self.run_migration()
        row.refresh_from_db()
        self.assertEqual(row.effet_paie, "non_remuneree")
        row = self.seeded()
        Absence.objects.bulk_create([self.absence(row)])
        self.run_migration()
        row.refresh_from_db()
        self.assertEqual(row.effet_paie, "transport_retenu")
