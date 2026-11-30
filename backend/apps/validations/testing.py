"""An HR direction for the validation tests: a direction, a service and two bureaux,
one agent per level, each linked to a user account (validation workflow D1 to D3)."""

from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase

from apps.agents.models import Affectation, Agent, Contrat
from apps.referentiels.models import Fonction, NiveauHierarchique, Site, TypeContrat
from apps.referentiels.models import UniteOrganisationnelle as Unite

from .models import Operation, TypeOperation

D2015 = date(2015, 1, 1)
N = NiveauHierarchique


def unite(code, type_, parent=None):
    site = Site.objects.get(code="KIN")
    return Unite.objects.create(
        code=code, nom=f"Unité {code}", type=type_, parent=parent, site=site, date_ouverture=D2015
    )


def fonction(code, niveau=None):
    nature = Fonction.Nature.RESPONSABILITE if niveau and niveau > 1 else Fonction.Nature.EXECUTION
    return Fonction.objects.create(code=code, nom=f"Fonction {code}", nature=nature,
                                   niveau_hierarchique=niveau, date_ouverture=D2015)  # fmt: skip


class Hierarchie(TestCase):
    """DRH (direction) > SCAR (service) > BCAR and BAUT (bureaux).

    directeur in DRH, chef_service in SCAR, chef_bureau, attache and juriste
    (a function without a level) in BCAR, attache_baut in BAUT, which has no chef
    de bureau. Every agent is under a CDI since 2015 and has a user account in
    Gestion de carrière, except the directeur, in Direction RH.
    """

    numero = 0

    @classmethod
    def setUpTestData(cls):
        Site.objects.get_or_create(code="KIN", defaults={"nom": "Kinshasa", "ville": "Kinshasa",
                                                         "siege": True})  # fmt: skip
        cls.cdi, _ = TypeContrat.objects.get_or_create(
            code="CDI", defaults={"nom": "CDI", "duree_determinee": False, "periode_essai": True,
                                  "date_ouverture": D2015},
        )  # fmt: skip
        cls.drh = unite("DRH", "direction")
        cls.scar = unite("SCAR", "service", cls.drh)
        cls.bcar = unite("BCAR", "bureau", cls.scar)
        cls.baut = unite("BAUT", "bureau", cls.scar)
        cls.f_dir = fonction("DIR", N.DIRECTEUR)
        cls.f_cs = fonction("CS", N.CHEF_SERVICE)
        cls.f_cb = fonction("CB", N.CHEF_BUREAU)
        cls.f_atb = fonction("ATB", N.ATTACHE_BUREAU)
        cls.f_jur = fonction("JUR")
        cls.directeur = cls.personne("directeur", cls.drh, cls.f_dir, "Direction RH")
        cls.chef_service = cls.personne("chef_service", cls.scar, cls.f_cs)
        cls.chef_bureau = cls.personne("chef_bureau", cls.bcar, cls.f_cb)
        cls.attache = cls.personne("attache", cls.bcar, cls.f_atb)
        cls.juriste = cls.personne("juriste", cls.bcar, cls.f_jur)
        cls.attache_baut = cls.personne("attache_baut", cls.baut, cls.f_atb)

    @classmethod
    def agent(cls, nom="Agent"):
        cls.numero += 1
        return Agent.objects.create(
            matricule=f"T/{cls.numero:04d}",
            nom=nom,
            sexe="M",
            date_naissance=date(1985, 1, 1),
            lieu_naissance="K",
        )

    @classmethod
    def personne(cls, username, unite_, fonction_, groupe="Gestion de carrière", *, user=True):
        agent = cls.agent(username)
        Contrat.objects.create(agent=agent, type_contrat=cls.cdi, date_debut=D2015)
        Affectation.objects.create(agent=agent, unite=unite_, fonction=fonction_, date_effet=D2015)
        if not user:
            return agent
        account = get_user_model().objects.create_user(username, password="x", agent=agent)
        account.groups.set(Group.objects.filter(name=groupe))
        return account

    @classmethod
    def operation(cls, auteur, type_operation=TypeOperation.MUTATION, agent=None, **extra):
        return Operation.objects.create(type_operation=type_operation,
                                        agent=agent or auteur.agent, auteur=auteur,
                                        cree_par=auteur, **extra)  # fmt: skip
