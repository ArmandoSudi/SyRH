"""Sanctions and distinctions: the records. See specs/2026-12-03-sanctions-distinctions (D4 to
D11)."""

from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.models import EntreeAudit
from apps.referentiels.models import TypeContrat, TypeDistinction, TypeSanction
from apps.validations.models import StatutOperation as S
from apps.validations.models import TypeOperation
from apps.validations.testing import D2015

from .models import (
    CHAMP_REFUSE,
    CHAMP_REQUIS,
    DECISION_APRES_EFFET,
    DECISION_FUTURE,
    DECISION_REQUISE_SANCTION,
    DISTINCTION_NEVER_DELETED,
    FIN_AVANT_EFFET,
    HORS_CONTRAT,
    MOIS_HORS_BORNES,
    SANCTION_AGENT_FIXED,
    SANCTION_NEVER_DELETED,
    TAUX_HORS_BORNES,
    Agent,
    Contrat,
    Distinction,
    Sanction,
    StatutAgent,
)
from .test_sortie_agent import Base as SortieBase

JOUR = date(2025, 3, 10)
DECIDE = date(2025, 3, 1)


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
        cls.bla = TypeSanction.objects.create(code="BLA", nom="Blâme", type_document=cls.dec,
                                              date_ouverture=D2015)  # fmt: skip
        cls.ret = TypeSanction.objects.create(code="RET", nom="Retenue sur traitement",
                                              type_document=cls.dec, retenue=True,
                                              date_ouverture=D2015)  # fmt: skip
        cls.map = TypeSanction.objects.create(code="MAP", nom="Mise à pied", retenue=True,
                                              datee=True, type_document=cls.dec,
                                              date_ouverture=D2015)  # fmt: skip
        cls.fel = TypeDistinction.objects.create(code="FEL", nom="Lettre de félicitations",
                                                 type_document=cls.dec,
                                                 date_ouverture=D2015)  # fmt: skip
        cls.prx = TypeDistinction.objects.create(code="PRX", nom="Prime exceptionnelle",
                                                 type_document=cls.dec, montant=True,
                                                 date_ouverture=D2015)  # fmt: skip

    def sanction(self, type_=None, jour=JOUR, *, agent=None, reference="DEC/SAN/1", decide=DECIDE,
                 circuit=True, **extra):  # fmt: skip
        row = Sanction(agent=agent or self.attache.agent, type=type_ or self.bla, date_effet=jour,
                       motif="Absences répétées", reference_decision=reference,
                       date_decision=decide, **extra)  # fmt: skip
        row.circuit = circuit
        return row

    def distinction(self, type_=None, jour=JOUR, *, agent=None, reference="DEC/DIS/1",
                    decide=DECIDE, circuit=True, **extra):  # fmt: skip
        row = Distinction(agent=agent or self.attache.agent, type=type_ or self.fel,
                          date_effet=jour, motif="Travail remarquable",
                          reference_decision=reference, date_decision=decide,
                          **extra)  # fmt: skip
        row.circuit = circuit
        return row

    def enregistrer(self, row, type_operation, statut=S.VALIDEE):
        row.full_clean()
        row.cree_par = self.attache
        row.save()
        return self.attacher(row, type_operation, statut)


class RecordTests(Base):
    def test_saved_audited_never_deleted(self):
        row = self.enregistrer(self.sanction(), TypeOperation.SANCTION)
        self.assertEqual((row.type, row.date_effet, row.piece_exigee), (self.bla, JOUR, "DEC"))
        entry = EntreeAudit.objects.get(table__model="sanction", objet_id=row.pk,
                                        action="creation")  # fmt: skip
        self.assertEqual(entry.auteur, self.attache)
        with self.assertRaisesMessage(PermissionError, SANCTION_NEVER_DELETED):
            row.delete()
        prime = self.enregistrer(self.distinction(self.prx, montant=500_000),
                                 TypeOperation.DISTINCTION)  # fmt: skip
        self.assertEqual((prime.montant, prime.evenement), (500_000, "distinction"))
        with self.assertRaisesMessage(PermissionError, DISTINCTION_NEVER_DELETED):
            prime.delete()

    def test_the_agent_is_fixed(self):
        row = self.enregistrer(self.sanction(), TypeOperation.SANCTION, S.BROUILLON)
        row.agent = self.juriste.agent
        self.assertEqual(errors_of(row)["agent"], [SANCTION_AGENT_FIXED])

    def test_several_on_one_day(self):
        self.enregistrer(self.sanction(), TypeOperation.SANCTION)
        self.assertEqual(errors_of(self.sanction(reference="DEC/SAN/2")), {})


class FieldTests(Base):
    def test_a_deduction_needs_its_rate_and_months(self):
        errors = errors_of(self.sanction(self.ret))
        self.assertEqual((errors["taux_retenue"], errors["mois_retenue"]),
                         ([CHAMP_REQUIS], [CHAMP_REQUIS]))  # fmt: skip
        self.assertEqual(errors_of(self.sanction(self.ret, taux_retenue=20, mois_retenue=3)), {})
        bad = errors_of(self.sanction(self.ret, taux_retenue=120, mois_retenue=13))
        self.assertIn(TAUX_HORS_BORNES, bad["taux_retenue"])
        self.assertIn(MOIS_HORS_BORNES, bad["mois_retenue"])

    def test_fields_the_type_does_not_ask_for_are_refused(self):
        errors = errors_of(self.sanction(taux_retenue=10, mois_retenue=1,
                                         date_fin=JOUR))  # fmt: skip
        self.assertEqual(errors, {"taux_retenue": [CHAMP_REFUSE], "mois_retenue": [CHAMP_REFUSE],
                                  "date_fin": [CHAMP_REFUSE]})  # fmt: skip
        self.assertEqual(errors_of(self.distinction(montant=1000)), {"montant": [CHAMP_REFUSE]})
        self.assertEqual(errors_of(self.distinction(self.prx)), {"montant": [CHAMP_REQUIS]})

    def test_a_mise_a_pied_has_its_end(self):
        base = {"taux_retenue": 100, "mois_retenue": 1}
        self.assertEqual(errors_of(self.sanction(self.map, **base))["date_fin"], [CHAMP_REQUIS])
        early = errors_of(self.sanction(self.map, date_fin=JOUR - timedelta(days=1), **base))
        self.assertIn(FIN_AVANT_EFFET, early["date_fin"])
        self.assertEqual(errors_of(self.sanction(self.map, date_fin=JOUR, **base)), {})

    def test_the_database_holds_the_bounds(self):
        for row, name in (
            (self.sanction(self.ret, taux_retenue=0, mois_retenue=1, circuit=False),
             "sanction_taux_retenue_borne"),
            (self.distinction(self.prx, montant=0, circuit=False), "distinction_montant_positif"),
            (self.sanction(decide=None, circuit=False), "sanction_decision_complete"),
        ):  # fmt: skip
            with self.subTest(name), self.assertRaisesMessage(IntegrityError, name), \
                    transaction.atomic():  # fmt: skip
                type(row)._base_manager.bulk_create([row])


class DateTests(Base):
    def test_closed_type_outside_contract_and_decision(self):
        self.bla.date_fermeture = date(2025, 1, 1)
        self.bla.save()
        self.assertIn("type", errors_of(self.sanction()))
        cdd = TypeContrat.objects.create(code="CDD", nom="CDD", duree_determinee=True,
                                         periode_essai=False, date_ouverture=D2015)  # fmt: skip
        agent = self.agent("Temporaire")
        Contrat.objects.create(agent=agent, type_contrat=cdd, date_debut=D2015,
                               date_fin=date(2024, 12, 31))  # fmt: skip
        self.assertEqual(errors_of(self.distinction(agent=agent)), {"date_effet": [HORS_CONTRAT]})
        late = self.distinction(decide=JOUR + timedelta(days=1))
        self.assertEqual(errors_of(late), {"date_decision": [DECISION_APRES_EFFET]})
        futur = timezone.localdate() + timedelta(days=30)
        errors = errors_of(self.distinction(jour=futur + timedelta(days=1), decide=futur))
        self.assertEqual(errors, {"date_decision": [DECISION_FUTURE]})

    def test_nothing_after_the_exit(self):
        self.sortir(date(2025, 2, 28))
        errors = errors_of(self.sanction())
        self.assertIn("rien ne peut être saisi après cette date", errors["date_effet"][0])

    def test_decision_required_through_the_workflow_only(self):
        row = self.sanction(reference="", decide=None)
        self.assertEqual(errors_of(row)["reference_decision"],
                         [DECISION_REQUISE_SANCTION.format(champ="référence")])  # fmt: skip
        self.assertEqual(errors_of(self.sanction(reference="", decide=None, circuit=False)), {})


class EffectTests(Base):
    def test_a_mise_a_pied_changes_no_status(self):
        self.enregistrer(self.sanction(self.map, taux_retenue=100, mois_retenue=1,
                                       date_fin=JOUR + timedelta(days=14)),
                         TypeOperation.SANCTION)  # fmt: skip
        agent = Agent.objects.get(pk=self.attache.agent.pk)
        jour = JOUR + timedelta(days=3)
        self.assertEqual(agent.statut_au(jour), StatutAgent.ACTIF)
        self.assertTrue(agent.beneficie_au(jour))
        self.assertFalse(Agent.objects.hors_service(jour).filter(pk=agent.pk).exists())

    def test_the_deduction_counts_once_validated(self):
        row = self.enregistrer(self.sanction(self.ret, taux_retenue=25, mois_retenue=2),
                               TypeOperation.SANCTION)  # fmt: skip
        self.assertEqual(row.fin_retenue(), date(2025, 5, 10))
        cases = [(JOUR - timedelta(days=1), 0), (JOUR, 25), (date(2025, 5, 9), 25),
                 (date(2025, 5, 10), 0)]  # fmt: skip
        for jour, taux in cases:
            with self.subTest(jour):
                self.assertEqual(row.retenue_au(jour), taux)
        pending = self.enregistrer(self.sanction(self.ret, taux_retenue=10, mois_retenue=1,
                                                 reference="DEC/SAN/9"),
                                   TypeOperation.SANCTION, S.SOUMISE)  # fmt: skip
        self.assertEqual(pending.retenue_au(JOUR), 0)
        self.assertEqual(self.sanction().retenue_au(JOUR), 0)  # no deduction for a blâme
