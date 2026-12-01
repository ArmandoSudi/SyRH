"""One holder per post of responsibility. See specs/2026-12-01-transfers (D8, D9)."""

from datetime import date

from django.core.exceptions import ValidationError

from apps.validations.models import StatutOperation
from apps.validations.testing import D2015, Hierarchie

from .models import POSTE_OCCUPE, Affectation, Contrat
from .validation import ouvrir_engagement, ouvrir_operation

JOUR = date(2026, 3, 1)


def errors_of(row) -> dict:
    try:
        row.full_clean()
    except ValidationError as error:
        return error.message_dict
    return {}


class Base(Hierarchie):
    def poste(self, agent, unite, fonction, jour=JOUR, circuit=True):
        row = Affectation(agent=agent, unite=unite, fonction=fonction, date_effet=jour,
                          reference_decision="DEC/1", date_decision=date(2026, 1, 5))  # fmt: skip
        row.circuit = circuit
        return row

    def muter(self, agent, unite, fonction, jour=JOUR):
        row = self.poste(agent, unite, fonction, jour)
        row.full_clean()
        row.save()
        ouvrir_operation(row, self.attache)
        return Affectation.objects.select_related("operation").get(pk=row.pk)

    def occupe(self, holder_user):
        agent = holder_user.agent
        return POSTE_OCCUPE.format(titulaire=f"{agent.nom} ({agent.matricule})", jour="01/03/2026")


class HolderTests(Base):
    def test_a_second_chef_de_bureau_is_refused_by_transfer(self):
        row = self.poste(self.attache_baut.agent, self.bcar, self.f_cb)
        self.assertEqual(errors_of(row).get("fonction"), [self.occupe(self.chef_bureau)])

    def test_every_post_of_responsibility(self):
        for unite, fonction, holder in ((self.scar, self.f_cs, self.chef_service),
                                        (self.drh, self.f_dir, self.directeur)):  # fmt: skip
            with self.subTest(fonction.code):
                row = self.poste(self.attache_baut.agent, unite, fonction)
                self.assertEqual(errors_of(row).get("fonction"), [self.occupe(holder)])

    def test_refused_at_hiring(self):
        nouveau = self.agent("Nouveau")
        Contrat.objects.create(agent=nouveau, type_contrat=self.cdi, date_debut=JOUR)
        operation = ouvrir_engagement(nouveau, self.attache)
        row = Affectation(agent=nouveau, unite=self.bcar, fonction=self.f_cb, date_effet=JOUR,
                          operation=operation)  # fmt: skip
        self.assertEqual(errors_of(row).get("fonction"), [self.occupe(self.chef_bureau)])

    def test_free_once_the_holder_moves_out_unless_rejected(self):
        sortie = self.muter(self.chef_bureau.agent, self.baut, self.f_cb, date(2026, 2, 1))
        self.assertEqual(errors_of(self.poste(self.attache_baut.agent, self.bcar, self.f_cb)), {})
        sortie.operation.statut = StatutOperation.VALIDEE
        sortie.operation.save()
        self.assertEqual(errors_of(self.poste(self.attache_baut.agent, self.bcar, self.f_cb)), {})
        sortie.operation.statut = StatutOperation.REJETEE
        sortie.operation.save()
        row = self.poste(self.attache_baut.agent, self.bcar, self.f_cb)
        self.assertEqual(errors_of(row).get("fonction"), [self.occupe(self.chef_bureau)])


class UnlimitedTests(Base):
    def test_attaches_and_functions_without_level(self):
        for fonction in (self.f_atb, self.f_jur):
            with self.subTest(fonction.code):
                row = self.poste(self.attache_baut.agent, self.bcar, fonction)
                self.assertEqual(errors_of(row), {})

    def test_scripts_are_not_checked(self):
        autre = self.agent("Autre")
        Contrat.objects.create(agent=autre, type_contrat=self.cdi, date_debut=D2015)
        Affectation.objects.create(agent=autre, unite=self.bcar, fonction=self.f_cb,
                                   date_effet=JOUR)  # fmt: skip
