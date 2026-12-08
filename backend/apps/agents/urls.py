from django.urls import path
from rest_framework.routers import SimpleRouter

from .absence_views import AbsenceListeViewSet, AbsenceViewSet
from .carriere_views import (
    AffectationViewSet,
    ClassementViewSet,
    DistinctionViewSet,
    InterimViewSet,
    RepriseViewSet,
    SanctionViewSet,
    SortieViewSet,
    SuspensionViewSet,
)
from .conge_views import ApercuCongeView, CongesView, PlanningCongesView, SoldeCongeView
from .dependant_views import ConjointViewSet, EnfantViewSet, FinDependanceViewSet
from .document_views import DocumentViewSet
from .evenement_views import EvenementViewSet
from .heures_sup_views import ApercuHeuresView, HeuresSupListeViewSet, HeuresSupViewSet
from .import_views import HistoriqueView, ImporterView, ModeleView, VerifierView
from .maladie_views import ApercuMaladieView, ApercuMaterniteView, MaladiesView
from .presence_views import PresencesExportView, PresencesView
from .releve_views import AbsencesPaieView, SoumettreReleveView
from .saisie_mois import SaisieMoisView
from .views import AgentViewSet

router = SimpleRouter()
router.register("", AgentViewSet, basename="agents-agent")

documents = DocumentViewSet.as_view({"get": "list", "post": "create"})
fichier = DocumentViewSet.as_view({"get": "fichier"})
retrait = DocumentViewSet.as_view({"post": "retrait"})
evenements = EvenementViewSet.as_view({"get": "list"})
joindre = EvenementViewSet.as_view({"post": "joindre"})
detacher = EvenementViewSet.as_view({"post": "retrait"})
conjoint = ConjointViewSet.as_view({"post": "create"})
conjoint_detail = ConjointViewSet.as_view({"patch": "partial_update"})
enfants = EnfantViewSet.as_view({"post": "create"})
enfant_detail = EnfantViewSet.as_view({"patch": "partial_update"})
fins = FinDependanceViewSet.as_view({"post": "create"})
fin_detail = FinDependanceViewSet.as_view({"patch": "partial_update"})
classements = ClassementViewSet.as_view({"get": "list", "post": "create"})
classement_detail = ClassementViewSet.as_view({"patch": "partial_update"})
affectations = AffectationViewSet.as_view({"get": "list", "post": "create"})
affectation_detail = AffectationViewSet.as_view({"patch": "partial_update"})
interims = InterimViewSet.as_view({"get": "list", "post": "create"})
interim_detail = InterimViewSet.as_view({"patch": "partial_update"})
interim_titulaire = InterimViewSet.as_view({"get": "titulaire"})
suspensions = SuspensionViewSet.as_view({"get": "list", "post": "create"})
suspension_detail = SuspensionViewSet.as_view({"patch": "partial_update"})
reprises = RepriseViewSet.as_view({"post": "create"})
reprise_detail = RepriseViewSet.as_view({"patch": "partial_update"})
sortie = SortieViewSet.as_view({"get": "list", "post": "create"})
sortie_detail = SortieViewSet.as_view({"patch": "partial_update"})
sanctions = SanctionViewSet.as_view({"get": "list", "post": "create"})
sanction_detail = SanctionViewSet.as_view({"patch": "partial_update"})
distinctions = DistinctionViewSet.as_view({"get": "list", "post": "create"})
distinction_detail = DistinctionViewSet.as_view({"patch": "partial_update"})
absences = AbsenceViewSet.as_view({"get": "list", "post": "create"})
absence_detail = AbsenceViewSet.as_view({"patch": "partial_update"})
absence_annulation = AbsenceViewSet.as_view({"post": "annulation"})
absence_raccourci = AbsenceViewSet.as_view({"post": "raccourci"})
absence_naissance = AbsenceViewSet.as_view({"post": "naissance"})
absences_liste = AbsenceListeViewSet.as_view({"get": "list"})
heures_liste = HeuresSupListeViewSet.as_view({"get": "list", "post": "create"})
heures = HeuresSupViewSet.as_view({"get": "list"})
heures_detail = HeuresSupViewSet.as_view({"patch": "partial_update"})
heures_annulation = HeuresSupViewSet.as_view({"post": "annulation"})
EVENEMENT = "<int:agent_pk>/evenements/<str:modele>/<int:objet_id>/pieces/"

urlpatterns = [
    # Data import D15, before the router so "import" is not read as an agent id.
    path("import/", ImporterView.as_view(), name="agents-import"),
    path("import/modele/", ModeleView.as_view(), name="agents-import-modele"),
    path("import/verifier/", VerifierView.as_view(), name="agents-import-verifier"),
    path("import/historique/", HistoriqueView.as_view(), name="agents-import-historique"),
    path("absences/", absences_liste, name="agents-absences-liste"),
    path("heures-sup/", heures_liste, name="agents-heures-sup-liste"),
    path("heures-sup/apercu/", ApercuHeuresView.as_view(), name="agents-heures-sup-apercu"),
    path("<int:agent_pk>/heures-sup/", heures, name="agents-heures-sup"),
    path("<int:agent_pk>/heures-sup/<int:pk>/", heures_detail, name="agents-heures-sup-detail"),
    path(
        "<int:agent_pk>/heures-sup/<int:pk>/annulation/",
        heures_annulation,
        name="agents-heures-sup-annulation",
    ),
    path("absences/saisie/", SaisieMoisView.as_view(), name="agents-absences-saisie"),
    path("absences/paie/", AbsencesPaieView.as_view(), name="agents-absences-paie"),
    path("absences/paie/soumettre/", SoumettreReleveView.as_view(), name="agents-releve-soumettre"),
    path("presences/", PresencesView.as_view(), name="agents-presences"),
    path("presences/export/", PresencesExportView.as_view(), name="agents-presences-export"),
    path("conges/planning/", PlanningCongesView.as_view(), name="agents-conges-planning"),
    path("<int:agent_pk>/documents/", documents, name="agents-documents"),
    path("<int:agent_pk>/documents/<int:pk>/fichier/", fichier, name="agents-document-fichier"),
    path("<int:agent_pk>/documents/<int:pk>/retrait/", retrait, name="agents-document-retrait"),
    path("<int:agent_pk>/evenements/", evenements, name="agents-evenements"),
    path("<int:agent_pk>/conjoint/", conjoint, name="agents-conjoint"),
    path("<int:agent_pk>/conjoint/<int:pk>/", conjoint_detail, name="agents-conjoint-detail"),
    path("<int:agent_pk>/enfants/", enfants, name="agents-enfants"),
    path("<int:agent_pk>/enfants/<int:pk>/", enfant_detail, name="agents-enfant-detail"),
    path("<int:agent_pk>/fins-dependance/", fins, name="agents-fins-dependance"),
    path("<int:agent_pk>/fins-dependance/<int:pk>/", fin_detail, name="agents-fin-detail"),
    path("<int:agent_pk>/classements/", classements, name="agents-classements"),
    path(
        "<int:agent_pk>/classements/<int:pk>/", classement_detail, name="agents-classement-detail"
    ),
    path("<int:agent_pk>/affectations/", affectations, name="agents-affectations"),
    path(
        "<int:agent_pk>/affectations/<int:pk>/",
        affectation_detail,
        name="agents-affectation-detail",
    ),
    path("<int:agent_pk>/interims/", interims, name="agents-interims"),
    path("<int:agent_pk>/interims/titulaire/", interim_titulaire, name="agents-interim-titulaire"),
    path("<int:agent_pk>/interims/<int:pk>/", interim_detail, name="agents-interim-detail"),
    path("<int:agent_pk>/suspensions/", suspensions, name="agents-suspensions"),
    path(
        "<int:agent_pk>/suspensions/<int:pk>/",
        suspension_detail,
        name="agents-suspension-detail",
    ),
    path("<int:agent_pk>/reprises/", reprises, name="agents-reprises"),
    path("<int:agent_pk>/reprises/<int:pk>/", reprise_detail, name="agents-reprise-detail"),
    path("<int:agent_pk>/sortie/", sortie, name="agents-sortie"),
    path("<int:agent_pk>/sortie/<int:pk>/", sortie_detail, name="agents-sortie-detail"),
    path("<int:agent_pk>/sanctions/", sanctions, name="agents-sanctions"),
    path("<int:agent_pk>/sanctions/<int:pk>/", sanction_detail, name="agents-sanction-detail"),
    path("<int:agent_pk>/distinctions/", distinctions, name="agents-distinctions"),
    path(
        "<int:agent_pk>/distinctions/<int:pk>/",
        distinction_detail,
        name="agents-distinction-detail",
    ),
    path("<int:agent_pk>/absences/", absences, name="agents-absences"),
    path("<int:agent_pk>/conges/", CongesView.as_view(), name="agents-conges"),
    path("<int:agent_pk>/conges/apercu/", ApercuCongeView.as_view(), name="agents-conges-apercu"),
    path("<int:agent_pk>/maladies/", MaladiesView.as_view(), name="agents-maladies"),
    path(
        "<int:agent_pk>/maladies/apercu/",
        ApercuMaladieView.as_view(),
        name="agents-maladies-apercu",
    ),
    path(
        "<int:agent_pk>/maternite/apercu/",
        ApercuMaterniteView.as_view(),
        name="agents-maternite-apercu",
    ),
    path("<int:agent_pk>/solde-conge/", SoldeCongeView.as_view(), name="agents-solde-conge"),
    path("<int:agent_pk>/absences/<int:pk>/", absence_detail, name="agents-absence-detail"),
    path(
        "<int:agent_pk>/absences/<int:pk>/annulation/",
        absence_annulation,
        name="agents-absence-annulation",
    ),
    path(
        "<int:agent_pk>/absences/<int:pk>/raccourci/",
        absence_raccourci,
        name="agents-absence-raccourci",
    ),
    path(
        "<int:agent_pk>/absences/<int:pk>/naissance/",
        absence_naissance,
        name="agents-absence-naissance",
    ),
    path(EVENEMENT, joindre, name="agents-evenement-joindre"),
    path(f"{EVENEMENT}<int:lien>/retrait/", detacher, name="agents-evenement-retrait"),
    *router.urls,
]
