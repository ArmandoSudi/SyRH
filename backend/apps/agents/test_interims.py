"""Interim assignments: the record. See specs/2026-12-01-interim-assignments (D1 to D7, D10)."""

from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.models import EntreeAudit
from apps.referentiels.models import TypeContrat
from apps.validations.models import Operation, StatutOperation, TypeOperation
from apps.validations.testing import D2015, Hierarchie

from .models import (
    DECISION_FUTURE,
    DECISION_PAIRE,
    DECISION_REQUISE_INTERIM,
    FONCTION_FERMEE,
    INTERIM_AGENT_FIXED,
    INTERIM_AGENT_PRIS_PAR,
    INTERIM_FIN_AVANT_DEBUT,
    INTERIM_HORS_CONTRAT,
    INTERIM_NEVER_DELETED,
    INTERIM_NIVEAU,
    INTERIM_POSTE_PRIS_PAR,
    INTERIM_PROPRE_POSTE,
    Contrat,
    Interim,
)

DEBUT = date(2026, 3, 1)
FIN = date(2026, 3, 31)
DECIDE = date(2026, 2, 20)


def errors_of(row) -> dict:
    try:
        row.full_clean()
    except ValidationError as error:
        return error.message_dict
    return {}


class Base(Hierarchie):
    def interim(self, agent=None, unite=None, fonction=None, debut=DEBUT, fin=FIN, *,
                reference="DEC/INT/1", decide=DECIDE, circuit=True):  # fmt: skip
        row = Interim(agent=agent or self.attache.agent, unite=unite or self.bcar,
                      fonction=fonction or self.f_cb, date_debut=debut, date_fin=fin,
                      reference_decision=reference, date_decision=decide)  # fmt: skip
        row.circuit = circuit
        return row

    def saisir(self, *args, statut=StatutOperation.BROUILLON, **kwargs):
        """Entered through the workflow: saved, then attached to its Intérim operation."""
        row = self.interim(*args, **kwargs)
        row.full_clean()
        row.cree_par = self.attache
        row.save()
        operation = self.operation(self.attache, TypeOperation.INTERIM, row.agent, statut=statut)
        row.operation = operation
        row.save(update_fields=["operation"])
        return Interim.objects.select_related("operation", "titulaire_remplace").get(pk=row.pk)


class RecordTests(Base):
    def test_saved_with_its_decision_and_audited(self):
        row = self.saisir(reference=" DEC/INT/9 ")
        self.assertEqual((row.reference_decision, row.date_decision), ("DEC/INT/9", DECIDE))
        self.assertEqual((row.date_debut, row.date_fin), (DEBUT, FIN))
        entry = EntreeAudit.objects.get(table__model="interim", objet_id=row.pk,
                                        action="creation")  # fmt: skip
        self.assertEqual(entry.auteur, self.attache)
        self.assertIn("titulaire_remplace", [c["champ"] for c in entry.changements])

    def test_never_deleted(self):
        row = self.saisir()
        with self.assertRaisesMessage(PermissionError, INTERIM_NEVER_DELETED):
            row.delete()

    def test_agent_fixed(self):
        row = self.saisir()
        row.agent = self.attache_baut.agent
        self.assertEqual(errors_of(row).get("agent"), [INTERIM_AGENT_FIXED])

    def test_end_before_start(self):
        row = self.interim(fin=DEBUT - timedelta(days=1))
        self.assertEqual(errors_of(row).get("date_fin"), [INTERIM_FIN_AVANT_DEBUT])
        with self.assertRaises(IntegrityError), transaction.atomic():
            Interim._base_manager.bulk_create([row])

    def test_one_day_interim(self):
        self.assertEqual(errors_of(self.interim(fin=DEBUT)), {})

    def test_half_a_decision_refused_by_the_database(self):
        row = self.interim(decide=None, circuit=False)
        self.assertIn("date_decision", errors_of(row))
        with self.assertRaisesMessage(IntegrityError, "interim_decision_complete"), \
                transaction.atomic():  # fmt: skip
            Interim._base_manager.bulk_create([row])
        self.assertEqual(DECISION_PAIRE, Interim._meta.constraints[1].violation_error_message)


class PostTests(Base):
    def test_posts_of_responsibility_only(self):
        for fonction in (self.f_atb, self.f_jur):
            with self.subTest(fonction.code):
                row = self.interim(fonction=fonction)
                self.assertEqual(errors_of(row).get("fonction"), [INTERIM_NIVEAU])

    def test_every_level_of_responsibility(self):
        for unite, fonction in ((self.bcar, self.f_cb), (self.scar, self.f_cs),
                                (self.drh, self.f_dir)):  # fmt: skip
            with self.subTest(fonction.code):
                self.assertEqual(errors_of(self.interim(unite=unite, fonction=fonction)), {})

    def test_closed_function_or_unit(self):
        self.f_cb.date_fermeture = date(2026, 1, 1)
        self.f_cb.save()
        row = self.interim()
        message = FONCTION_FERMEE.format(ref="CB", jour="01/03/2026")
        self.assertEqual(errors_of(row).get("fonction"), [message])
        self.bcar.date_ouverture = date(2026, 6, 1)
        self.bcar.save()
        self.assertIn("unite", errors_of(self.interim()))

    def test_not_ones_own_post(self):
        row = self.interim(agent=self.chef_bureau.agent)
        message = INTERIM_PROPRE_POSTE.format(jour="01/03/2026")
        self.assertEqual(errors_of(row), {"agent": [message]})


class ReplacedHolderTests(Base):
    def test_computed_from_the_post_holder(self):
        row = self.saisir()
        self.assertEqual(row.titulaire_remplace, self.chef_bureau.agent)

    def test_vacant_post(self):
        row = self.saisir(unite=self.baut)
        self.assertIsNone(row.titulaire_remplace)

    def test_cannot_be_set_by_hand(self):
        row = self.interim()
        row.titulaire_remplace = self.directeur.agent
        row.full_clean()
        row.save()
        self.assertEqual(row.titulaire_remplace, self.chef_bureau.agent)

    def test_recomputed_when_a_draft_or_rejected_interim_is_corrected(self):
        for statut, mois in ((StatutOperation.BROUILLON, 3), (StatutOperation.REJETEE, 5)):
            with self.subTest(statut):
                debut = date(2026, mois, 1)
                row = self.saisir(debut=debut, fin=debut + timedelta(days=20), statut=statut)
                row.unite, row.fonction = self.scar, self.f_cs
                row.full_clean()
                row.save()
                self.assertEqual(row.titulaire_remplace, self.chef_service.agent)

    def test_kept_once_validated(self):
        row = self.saisir(statut=StatutOperation.VALIDEE)
        row.unite, row.fonction = self.scar, self.f_cs
        row.save()
        self.assertEqual(row.titulaire_remplace, self.chef_bureau.agent)


class PeriodTests(Base):
    def test_retroactive_and_future(self):
        self.assertEqual(errors_of(self.interim(debut=date(2024, 1, 1), fin=date(2024, 6, 30))), {})
        self.assertEqual(errors_of(self.interim(debut=date(2027, 1, 1), fin=date(2027, 6, 30))), {})

    def test_the_whole_period_in_one_contract(self):
        cdd = TypeContrat.objects.create(code="CDD", nom="CDD", duree_determinee=True,
                                         periode_essai=False, date_ouverture=D2015)  # fmt: skip
        agent = self.agent("Temporaire")
        Contrat.objects.create(agent=agent, type_contrat=cdd, date_debut=D2015,
                               date_fin=date(2026, 3, 15))  # fmt: skip
        row = self.interim(agent=agent)
        self.assertEqual(errors_of(row), {"date_debut": [INTERIM_HORS_CONTRAT]})
        row.date_fin = date(2026, 3, 15)
        self.assertEqual(errors_of(row), {})

    def test_decision_in_the_future(self):
        row = self.interim(decide=timezone.localdate() + timedelta(days=1))
        self.assertEqual(errors_of(row), {"date_decision": [DECISION_FUTURE]})


class OverlapTests(Base):
    def test_one_interim_per_post(self):
        self.saisir()
        row = self.interim(agent=self.juriste.agent, debut=date(2026, 3, 20), fin=date(2026, 4, 10))
        message = INTERIM_POSTE_PRIS_PAR.format(agent="attache (T/0004)", debut="01/03/2026",
                                                fin="31/03/2026")  # fmt: skip
        self.assertEqual(errors_of(row), {"fonction": [message]})

    def test_one_interim_per_agent(self):
        self.saisir()
        row = self.interim(unite=self.scar, fonction=self.f_cs, debut=date(2026, 3, 31),
                           fin=date(2026, 4, 30))  # fmt: skip
        message = INTERIM_AGENT_PRIS_PAR.format(poste="Fonction CB · BCAR", debut="01/03/2026",
                                                fin="31/03/2026")  # fmt: skip
        self.assertEqual(errors_of(row), {"date_debut": [message]})

    def test_adjacent_periods(self):
        self.saisir()
        suivant = self.interim(agent=self.juriste.agent, debut=FIN + timedelta(days=1),
                               fin=date(2026, 4, 30))  # fmt: skip
        self.assertEqual(errors_of(suivant), {})
        meme_agent = self.interim(unite=self.scar, fonction=self.f_cs, debut=FIN + timedelta(1),
                                  fin=date(2026, 4, 30))  # fmt: skip
        self.assertEqual(errors_of(meme_agent), {})

    def test_refused_by_the_database(self):
        self.saisir()
        for row in (self.interim(agent=self.juriste.agent),
                    self.interim(unite=self.scar, fonction=self.f_cs)):  # fmt: skip
            with self.subTest(row.unite.code), self.assertRaises(IntegrityError), \
                    transaction.atomic():  # fmt: skip
                Interim._base_manager.bulk_create([row])

    def test_a_rejected_interim_still_holds_its_period(self):
        self.saisir(statut=StatutOperation.REJETEE)
        row = self.interim(agent=self.juriste.agent)
        self.assertIn("fonction", errors_of(row))


class DecisionTests(Base):
    def test_required_through_the_workflow(self):
        row = self.interim(reference="", decide=None)
        self.assertEqual(errors_of(row), {
            "reference_decision": [DECISION_REQUISE_INTERIM.format(champ="référence")],
            "date_decision": [DECISION_REQUISE_INTERIM.format(champ="date")],
        })  # fmt: skip

    def test_required_once_attached_to_its_operation(self):
        row = self.saisir()
        row.reference_decision, row.date_decision = "", None
        self.assertIn("reference_decision", errors_of(row))

    def test_scripts_need_none(self):
        row = self.interim(reference="", decide=None, circuit=False)
        self.assertEqual(errors_of(row), {})
        row.save()


class InForceTests(Base):
    def test_validated_only_from_first_to_last_day(self):
        row = self.saisir()
        en_vigueur = Interim.objects.en_vigueur
        self.assertFalse(en_vigueur(DEBUT).exists())
        Operation.objects.filter(pk=row.operation_id).update_audited(
            None, statut=StatutOperation.VALIDEE
        )
        self.assertFalse(en_vigueur(DEBUT - timedelta(days=1)).exists())
        self.assertEqual(list(en_vigueur(DEBUT)), [row])
        self.assertEqual(list(en_vigueur(FIN)), [row])
        self.assertFalse(en_vigueur(FIN + timedelta(days=1)).exists())

    def test_rows_outside_the_workflow_count(self):
        row = self.interim(circuit=False)
        row.save()
        self.assertEqual(list(Interim.objects.en_vigueur(DEBUT)), [row])

    def test_frozen_while_submitted(self):
        row = self.saisir(statut=StatutOperation.SOUMISE)
        row.date_fin = date(2026, 4, 30)
        self.assertIn("__all__", errors_of(row))
