from rest_framework.routers import SimpleRouter

from .views import (
    BanqueViewSet,
    CategorieViewSet,
    EchelonViewSet,
    FonctionViewSet,
    GradeViewSet,
    JourFerieViewSet,
    MajorationHeuresViewSet,
    MotifSortieViewSet,
    ParametreViewSet,
    PieceRequiseViewSet,
    SiteViewSet,
    TypeAbsenceViewSet,
    TypeAlerteViewSet,
    TypeContratViewSet,
    TypeDistinctionViewSet,
    TypeDocumentViewSet,
    TypeSanctionViewSet,
    TypeStageViewSet,
    TypeSuspensionViewSet,
    UniteOrganisationnelleViewSet,
)

router = SimpleRouter()
router.register("sites", SiteViewSet, basename="referentiels-site")
router.register("unites", UniteOrganisationnelleViewSet, basename="referentiels-unite")
router.register("categories", CategorieViewSet, basename="referentiels-categorie")
router.register("grades", GradeViewSet, basename="referentiels-grade")
router.register("echelons", EchelonViewSet, basename="referentiels-echelon")
router.register("fonctions", FonctionViewSet, basename="referentiels-fonction")
router.register("types-contrat", TypeContratViewSet, basename="referentiels-typecontrat")
router.register("types-document", TypeDocumentViewSet, basename="referentiels-typedocument")
router.register("pieces-requises", PieceRequiseViewSet, basename="referentiels-piecerequise")
router.register("motifs-sortie", MotifSortieViewSet, basename="referentiels-motifsortie")
router.register("types-suspension", TypeSuspensionViewSet, basename="referentiels-typesuspension")
router.register("types-absence", TypeAbsenceViewSet, basename="referentiels-typeabsence")
router.register("types-sanction", TypeSanctionViewSet, basename="referentiels-typesanction")
router.register(
    "types-distinction", TypeDistinctionViewSet, basename="referentiels-typedistinction"
)
router.register("types-stage", TypeStageViewSet, basename="referentiels-typestage")
router.register("banques", BanqueViewSet, basename="referentiels-banque")
router.register("jours-feries", JourFerieViewSet, basename="referentiels-jourferie")
router.register(
    "majorations-heures", MajorationHeuresViewSet, basename="referentiels-majorationheures"
)
router.register("types-alerte", TypeAlerteViewSet, basename="referentiels-typealerte")
router.register("parametres", ParametreViewSet, basename="referentiels-parametre")

urlpatterns = router.urls
