"""The exit record. See specs/2026-12-02-exit (D1 to D5)."""

from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.models import EntreeAudit
from apps.referentiels.models import MotifSortie, TypeContrat
from apps.validations.models import StatutOperation, TypeOperation
from apps.validations.testing import D2015

from .models import (
    DECISION_FUTURE,
    DECISION_REQUISE_SORTIE,
    MOTIF_SORTIE_AUTRE_POPULATION,
    SORTIE_DEJA,
    SORTIE_HORS_CONTRAT,
    SORTIE_NEVER_DELETED,
    Affectation,
    Contrat,
    Sortie,
)
from .test_suspensions import Base as SuspensionBase

JOUR = date(2025, 6, 30)
DECIDE = date(2025, 5, 15)


def errors_of(row) -> dict:
    try:
        row.full_clean()
    except ValidationError as error:
        return error.message_dict
    return {}


class Base(SuspensionBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        from apps.referentiels.models import TypeDocument

        cls.drt = TypeDocument.objects.create(code="DRT", nom="Décision de retraite",
                                              date_ouverture=D2015)  # fmt: skip
        cls.adc = TypeDocument.objects.create(code="ADC", nom="Acte de décès",
                                              date_ouverture=D2015)  # fmt: skip
        cls.retraite = MotifSortie.objects.create(code="RET", nom="Retraite", type_document=cls.drt,
                                                  retraite=True, deces=False,
                                                  date_ouverture=D2015)  # fmt: skip
        cls.deces = MotifSortie.objects.create(code="DCD", nom="Décès", type_document=cls.adc,
                                               retraite=False, deces=True,
                                               date_ouverture=D2015)  # fmt: skip

    def sortie(self, jour=JOUR, *, agent=None, motif=None, reference="DEC/SOR/1", decide=DECIDE,
               circuit=True):  # fmt: skip
        row = Sortie(agent=agent or self.attache.agent, motif=motif or self.retraite,
                     date_sortie=jour, reference_decision=reference,
                     date_decision=decide)  # fmt: skip
        row.circuit = circuit
        return row

    def sortir(self, *args, statut=StatutOperation.VALIDEE, **kwargs) -> Sortie:
        row = self.sortie(*args, **kwargs)
        row.full_clean()
        row.cree_par = self.attache
        row.save()
        return self.attacher(row, TypeOperation.SORTIE, statut)


class RecordTests(Base):
    def test_saved_with_its_reason_and_decision_and_audited(self):
        row = self.sortir()
        self.assertEqual((row.motif, row.date_sortie, row.reference_decision),
                         (self.retraite, JOUR, "DEC/SOR/1"))  # fmt: skip
        self.assertEqual(row.piece_exigee, "DRT")
        entry = EntreeAudit.objects.get(table__model="sortie", objet_id=row.pk, action="creation")
        self.assertEqual(entry.auteur, self.attache)

    def test_never_deleted_and_one_per_agent(self):
        row = self.sortir()
        with self.assertRaisesMessage(PermissionError, SORTIE_NEVER_DELETED):
            row.delete()
        self.assertEqual(errors_of(self.sortie(date(2025, 12, 31))), {"agent": [SORTIE_DEJA]})

    def test_half_a_decision_refused_by_the_database(self):
        row = self.sortie(decide=None, circuit=False)
        self.assertIn("date_decision", errors_of(row))
        with self.assertRaisesMessage(IntegrityError, "sortie_decision_complete"), \
                transaction.atomic():  # fmt: skip
            Sortie._base_manager.bulk_create([row])


class DateTests(Base):
    def test_closed_reason_outside_contract_and_decision(self):
        self.retraite.date_fermeture = date(2025, 1, 1)
        self.retraite.save()
        self.assertIn("motif", errors_of(self.sortie()))
        cdd = TypeContrat.objects.create(code="CDD", nom="CDD", duree_determinee=True,
                                         periode_essai=False, date_ouverture=D2015)  # fmt: skip
        agent = self.agent("Temporaire")
        Contrat.objects.create(agent=agent, type_contrat=cdd, date_debut=D2015,
                               date_fin=date(2024, 12, 31))  # fmt: skip
        row = self.sortie(agent=agent, motif=self.deces)
        self.assertEqual(errors_of(row), {"date_sortie": [SORTIE_HORS_CONTRAT]})
        futur = self.sortie(decide=timezone.localdate() + timedelta(days=1), motif=self.deces)
        self.assertEqual(errors_of(futur), {"date_decision": [DECISION_FUTURE]})

    def test_not_before_the_latest_entry(self):
        Affectation.objects.create(agent=self.attache.agent, unite=self.baut, fonction=self.f_atb,
                                   date_effet=date(2025, 9, 1))  # fmt: skip
        errors = errors_of(self.sortie())
        self.assertIn("affectation du 01/09/2025", errors["date_sortie"][0])
        self.assertEqual(errors_of(self.sortie(date(2025, 9, 1))), {})

    def test_past_and_future(self):
        self.assertEqual(errors_of(self.sortie(date(2020, 1, 31))), {})
        self.assertEqual(errors_of(self.sortie(date(2030, 1, 31))), {})


class PopulationTests(Base):
    """Only the reasons that apply to agents (specs/2026-12-14-exit-reasons D5, D6)."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.fin_stage = MotifSortie.objects.create(code="FIN-STA", nom="Fin de stage",
                                                   type_document=cls.drt, agents=False,
                                                   stagiaires=True,
                                                   date_ouverture=D2015)  # fmt: skip

    def refus(self):
        return [MOTIF_SORTIE_AUTRE_POPULATION.format(ref="FIN-STA")]

    def test_a_reason_for_interns_only_is_refused_on_creation(self):
        self.assertEqual(errors_of(self.sortie(motif=self.fin_stage))["motif"], self.refus())

    def test_a_reason_for_interns_only_is_refused_on_correction(self):
        row = self.sortir(statut=StatutOperation.BROUILLON)
        row.motif = self.fin_stage
        self.assertEqual(errors_of(row)["motif"], self.refus())
        with self.assertRaises(ValidationError):
            row.save()

    def test_a_reason_also_for_interns_is_accepted(self):
        self.retraite.stagiaires = True
        self.retraite.save()
        self.assertEqual(errors_of(self.sortie()), {})

    def test_a_validated_exit_keeps_a_reason_no_longer_for_agents(self):
        row = self.sortir()
        self.retraite.agents = False
        self.retraite.stagiaires = True
        self.retraite.full_clean()
        self.retraite.save()

        row.refresh_from_db()
        self.assertEqual((row.motif, row.operation.statut),
                         (self.retraite, StatutOperation.VALIDEE))  # fmt: skip


class DecisionTests(Base):
    def test_required_through_the_workflow_not_in_scripts(self):
        row = self.sortie(reference="", decide=None)
        self.assertEqual(errors_of(row)["reference_decision"],
                         [DECISION_REQUISE_SORTIE.format(champ="référence")])  # fmt: skip
        self.assertEqual(errors_of(self.sortie(reference="", decide=None, circuit=False)), {})
