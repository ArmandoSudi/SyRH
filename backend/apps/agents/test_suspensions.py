"""Suspensions and reprises: the records. See specs/2026-12-01-suspensions (D1 to D10)."""

import importlib
from datetime import date, timedelta

from django.apps import apps as django_apps
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.models import EntreeAudit
from apps.referentiels.models import GENRE_FIXE, TypeContrat, TypeDocument, TypeSuspension
from apps.validations.models import StatutOperation, TypeOperation
from apps.validations.testing import D2015, Hierarchie

from .models import (
    DECISION_FUTURE,
    DECISION_REQUISE_REPRISE,
    DECISION_REQUISE_SUSPENSION,
    RENOUVELLEMENT_APRES_REPRISE,
    RENOUVELLEMENT_AUTRE_TYPE,
    RENOUVELLEMENT_DEJA,
    RENOUVELLEMENT_LIMITE,
    RENOUVELLEMENT_NON_VALIDE,
    RENOUVELLEMENT_SUITE,
    REPRISE_DEJA,
    REPRISE_NEVER_DELETED,
    REPRISE_NON_VALIDEE,
    REPRISE_PAS_DERNIERE,
    REPRISE_TROP_TOT,
    SUSPENSION_AGENT_FIXED,
    SUSPENSION_CHEVAUCHE_PAR,
    SUSPENSION_FIN_AVANT_DEBUT,
    SUSPENSION_HORS_CONTRAT,
    SUSPENSION_NEVER_DELETED,
    SUSPENSION_TROP_LONGUE,
    Contrat,
    Reprise,
    Suspension,
)

DEBUT = date(2024, 1, 1)
FIN = date(2025, 12, 31)  # 24 months, the longest mise en disponibilité
DECIDE = date(2023, 12, 15)
V, B, R = StatutOperation.VALIDEE, StatutOperation.BROUILLON, StatutOperation.REJETEE


def errors_of(row) -> dict:
    try:
        row.full_clean()
    except ValidationError as error:
        return error.message_dict
    return {}


class Base(Hierarchie):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.dec = TypeDocument.objects.create(code="DEC", nom="Décision", date_ouverture=D2015)
        cls.dispo = TypeSuspension.objects.create(
            code="DISPO", nom="Mise en disponibilité", evenement="disponibilite",
            type_document=cls.dec, compte_anciennete=False, duree_max_mois=24,
            renouvellements_max=1, date_ouverture=D2015,
        )  # fmt: skip
        cls.deta = TypeSuspension.objects.create(
            code="DETA", nom="Détachement", evenement="detachement", type_document=cls.dec,
            compte_anciennete=True, date_ouverture=D2015,
        )  # fmt: skip

    def suspension(self, debut=DEBUT, fin=FIN, *, type_suspension=None, agent=None,
                   renouvelle=None, reference="DEC/S/1", decide=DECIDE, circuit=True):  # fmt: skip
        row = Suspension(agent=agent or self.attache.agent,
                         type_suspension=type_suspension or self.dispo, date_debut=debut,
                         date_fin=fin, renouvelle=renouvelle, reference_decision=reference,
                         date_decision=decide)  # fmt: skip
        row.circuit = circuit
        return row

    def attacher(self, row, type_operation, statut):
        row.operation = self.operation(self.attache, type_operation, row.agent, statut=statut)
        row.save(update_fields=["operation"])
        return type(row).objects.select_related("operation").get(pk=row.pk)

    def saisir(self, *args, statut=V, **kwargs) -> Suspension:
        row = self.suspension(*args, **kwargs)
        row.full_clean()
        row.cree_par = self.attache
        row.save()
        return self.attacher(row, row.type_suspension.evenement, statut)

    def reprise(self, suspension, jour, *, reference="DEC/R/1", decide=DECIDE, circuit=True):
        row = Reprise(agent=suspension.agent, suspension=suspension, date_reprise=jour,
                      reference_decision=reference, date_decision=decide)  # fmt: skip
        row.circuit = circuit
        return row

    def reprendre(self, suspension, jour, statut=V) -> Reprise:
        row = self.reprise(suspension, jour)
        row.full_clean()
        row.save()
        return self.attacher(row, TypeOperation.REPRISE, statut)


class TypeTests(Base):
    def test_the_kind_comes_from_the_type(self):
        self.assertEqual(self.suspension().evenement, "disponibilite")
        self.assertEqual(self.suspension(type_suspension=self.deta).evenement, "detachement")

    def test_a_used_type_keeps_its_kind(self):
        self.dispo.evenement = "detachement"
        self.dispo.full_clean()  # unused: may change
        self.dispo.refresh_from_db()
        self.saisir()
        self.dispo.evenement = "detachement"
        self.assertEqual(errors_of(self.dispo), {"evenement": [GENRE_FIXE]})

    def test_the_migration_names_the_kind_of_existing_types(self):
        migration = importlib.import_module(
            "apps.referentiels.migrations.0015_typesuspension_evenement"
        )
        TypeSuspension.objects.filter(pk=self.dispo.pk).update_audited(
            None, evenement="detachement"
        )
        migration.renseigner(django_apps, None)
        self.dispo.refresh_from_db()
        self.deta.refresh_from_db()
        self.assertEqual((self.dispo.evenement, self.deta.evenement),
                         ("disponibilite", "detachement"))  # fmt: skip


class RecordTests(Base):
    def test_saved_with_its_decision_and_audited(self):
        row = self.saisir(reference=" DEC/S/9 ")
        self.assertEqual((row.reference_decision, row.date_decision), ("DEC/S/9", DECIDE))
        entry = EntreeAudit.objects.get(table__model="suspension", objet_id=row.pk,
                                        action="creation")  # fmt: skip
        self.assertEqual(entry.auteur, self.attache)

    def test_never_deleted_and_agent_fixed(self):
        row = self.saisir()
        with self.assertRaisesMessage(PermissionError, SUSPENSION_NEVER_DELETED):
            row.delete()
        row.agent = self.juriste.agent
        self.assertEqual(errors_of(row).get("agent"), [SUSPENSION_AGENT_FIXED])

    def test_end_before_start_and_half_a_decision(self):
        row = self.suspension(fin=DEBUT - timedelta(days=1))
        self.assertEqual(errors_of(row).get("date_fin"), [SUSPENSION_FIN_AVANT_DEBUT])
        with self.assertRaises(IntegrityError), transaction.atomic():
            Suspension._base_manager.bulk_create([row])
        half = self.suspension(decide=None, circuit=False)
        self.assertIn("date_decision", errors_of(half))
        with self.assertRaisesMessage(IntegrityError, "suspension_decision_complete"), \
                transaction.atomic():  # fmt: skip
            Suspension._base_manager.bulk_create([half])


class DateTests(Base):
    def test_the_types_maximum_length(self):
        self.assertEqual(errors_of(self.suspension()), {})
        row = self.suspension(fin=FIN + timedelta(days=1))
        message = SUSPENSION_TROP_LONGUE.format(type="mise en disponibilité", mois=24,
                                                limite="31/12/2025")  # fmt: skip
        self.assertEqual(errors_of(row), {"date_fin": [message]})
        long = self.suspension(fin=date(2034, 1, 1), type_suspension=self.deta)
        self.assertEqual(errors_of(long), {})

    def test_closed_type_contract_and_decision(self):
        self.deta.date_fermeture = date(2020, 1, 1)
        self.deta.save()
        self.assertIn("type_suspension", errors_of(self.suspension(type_suspension=self.deta)))
        cdd = TypeContrat.objects.create(code="CDD", nom="CDD", duree_determinee=True,
                                         periode_essai=False, date_ouverture=D2015)  # fmt: skip
        agent = self.agent("Temporaire")
        Contrat.objects.create(agent=agent, type_contrat=cdd, date_debut=D2015,
                               date_fin=date(2023, 12, 31))  # fmt: skip
        self.assertEqual(errors_of(self.suspension(agent=agent)),
                         {"date_debut": [SUSPENSION_HORS_CONTRAT]})  # fmt: skip
        futur = self.suspension(decide=timezone.localdate() + timedelta(days=1))
        self.assertEqual(errors_of(futur), {"date_decision": [DECISION_FUTURE]})

    def test_past_and_future_periods(self):
        self.assertEqual(errors_of(self.suspension(date(2018, 1, 1), date(2018, 6, 30))), {})
        self.assertEqual(errors_of(self.suspension(date(2030, 1, 1), date(2030, 6, 30))), {})


class OverlapTests(Base):
    def test_overlapping_periods_are_refused_naming_the_other(self):
        self.saisir()
        row = self.suspension(date(2025, 6, 1), date(2026, 5, 31), type_suspension=self.deta)
        message = SUSPENSION_CHEVAUCHE_PAR.format(type="mise en disponibilité",
                                                  debut="01/01/2024", fin="31/12/2025")  # fmt: skip
        self.assertEqual(errors_of(row), {"date_debut": [message]})
        with self.assertRaises(IntegrityError), transaction.atomic():
            Suspension._base_manager.bulk_create([row])

    def test_no_new_chain_before_the_reprise(self):
        first = self.saisir()
        later = self.suspension(date(2026, 1, 1), date(2026, 6, 30), type_suspension=self.deta)
        self.assertIn("reprise de service", errors_of(later)["__all__"][0])
        self.reprendre(first, date(2025, 10, 1))
        self.assertEqual(errors_of(later), {})

    def test_a_rejected_period_does_not_block_a_new_chain(self):
        self.saisir(statut=R)
        later = self.suspension(date(2026, 1, 1), date(2026, 6, 30), type_suspension=self.deta)
        self.assertEqual(errors_of(later), {})


class RenewalTests(Base):
    def renouveler(self, precedent, mois=6, **kwargs):
        debut = precedent.date_fin + timedelta(days=1)
        return self.suspension(debut, debut + timedelta(days=30 * mois),
                               renouvelle=precedent, **kwargs)  # fmt: skip

    def test_one_renewal_then_the_limit(self):
        first = self.saisir()
        renewal = self.renouveler(first)
        self.assertEqual(errors_of(renewal), {})
        renewal.save()
        renewal = self.attacher(renewal, "disponibilite", V)
        self.assertEqual([s.pk for s in renewal.chaine()], [first.pk, renewal.pk])
        message = RENOUVELLEMENT_LIMITE.format(type="Mise en disponibilité", n=1)
        self.assertEqual(errors_of(self.renouveler(renewal)), {"renouvelle": [message]})

    def test_a_type_without_limit_renews_again(self):
        row = self.saisir(DEBUT, date(2024, 6, 30), type_suspension=self.deta)
        for _ in range(3):
            nxt = self.renouveler(row, type_suspension=self.deta)
            self.assertEqual(errors_of(nxt), {})
            nxt.save()
            row = self.attacher(nxt, "detachement", V)

    def test_the_renewed_period_rules(self):
        first = self.saisir(statut=B)
        self.assertEqual(errors_of(self.renouveler(first)),
                         {"renouvelle": [RENOUVELLEMENT_NON_VALIDE]})  # fmt: skip
        first = self.saisir(date(2018, 1, 1), date(2018, 6, 30))
        other = self.renouveler(first, type_suspension=self.deta)
        self.assertEqual(errors_of(other),
                         {"renouvelle": [RENOUVELLEMENT_AUTRE_TYPE.format(
                             type="Mise en disponibilité")]})  # fmt: skip
        late = self.suspension(date(2018, 7, 15), date(2018, 12, 31), renouvelle=first)
        message = RENOUVELLEMENT_SUITE.format(jour="01/07/2018")
        self.assertEqual(errors_of(late), {"date_debut": [message]})

    def test_renewed_once_and_not_after_the_reprise(self):
        first = self.saisir()
        renewal = self.renouveler(first)
        renewal.save()
        twice = self.renouveler(first, type_suspension=self.dispo)
        twice.date_debut = date(2026, 1, 1)
        self.assertIn(RENOUVELLEMENT_DEJA, errors_of(twice)["renouvelle"])
        self.assertIsNone(Suspension.objects.get(pk=renewal.pk).reprise_active())
        closed = self.saisir(date(2030, 1, 1), date(2030, 6, 30), type_suspension=self.deta,
                             agent=self.juriste.agent)  # fmt: skip
        self.reprendre(closed, date(2030, 3, 1))
        after = self.renouveler(closed, type_suspension=self.deta, agent=self.juriste.agent)
        self.assertEqual(errors_of(after), {"renouvelle": [RENOUVELLEMENT_APRES_REPRISE]})


class DecisionTests(Base):
    def test_required_through_the_workflow(self):
        row = self.suspension(reference="", decide=None)
        self.assertEqual(errors_of(row), {
            "reference_decision": [DECISION_REQUISE_SUSPENSION.format(champ="référence")],
            "date_decision": [DECISION_REQUISE_SUSPENSION.format(champ="date")],
        })  # fmt: skip
        script = self.suspension(reference="", decide=None, circuit=False)
        self.assertEqual(errors_of(script), {})

    def test_a_reprise_needs_its_decision_too(self):
        suspension = self.saisir()
        row = self.reprise(suspension, date(2025, 1, 1), reference="", decide=None)
        self.assertEqual(errors_of(row)["reference_decision"],
                         [DECISION_REQUISE_REPRISE.format(champ="référence")])  # fmt: skip


class RepriseTests(Base):
    def test_early_or_late_after_the_first_day(self):
        suspension = self.saisir()
        self.assertEqual(errors_of(self.reprise(suspension, date(2024, 6, 1))), {})
        self.assertEqual(errors_of(self.reprise(suspension, date(2026, 3, 1))), {})
        message = REPRISE_TROP_TOT.format(jour="01/01/2024")
        self.assertEqual(errors_of(self.reprise(suspension, DEBUT)), {"date_reprise": [message]})

    def test_ends_the_latest_validated_period_once(self):
        pending = self.saisir(
            date(2018, 1, 1), date(2018, 6, 30), statut=B, agent=self.juriste.agent
        )
        self.assertEqual(errors_of(self.reprise(pending, date(2018, 3, 1))),
                         {"suspension": [REPRISE_NON_VALIDEE]})  # fmt: skip
        first = self.saisir()
        renewal = self.suspension(date(2026, 1, 1), date(2026, 6, 30), renouvelle=first)
        renewal.save()
        message = REPRISE_PAS_DERNIERE.format(periode="du 01/01/2026")
        self.assertEqual(errors_of(self.reprise(first, date(2025, 1, 1))),
                         {"suspension": [message]})  # fmt: skip
        renewal = self.attacher(renewal, "disponibilite", V)
        self.reprendre(renewal, date(2026, 3, 1))
        self.assertEqual(errors_of(self.reprise(renewal, date(2026, 4, 1))),
                         {"suspension": [REPRISE_DEJA]})  # fmt: skip

    def test_never_deleted(self):
        row = self.reprendre(self.saisir(), date(2025, 1, 1))
        with self.assertRaisesMessage(PermissionError, REPRISE_NEVER_DELETED):
            row.delete()
