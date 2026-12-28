"""SyRH profiles: the modules, the groups, and which group opens which module.

Single source of truth for roles (specs/2026-11-17-roles/requirements.md).
The ModuleAccess model, the group setup and HasModuleAccess all read it.
"""

# Module key -> label. Each module gets one permission, accounts.access_<key>.
MODULES: dict[str, str] = {
    "agents": "Agents",
    "carriere": "Carrière",
    "personnel": "Présences",
    "paie": "Paie",
    "social": "Social",
    "formation": "Formation",
    "referentiels": "Référentiels",
    "systeme": "Système",
    "audit": "Journal d'audit",
}

_SERVICES: dict[str, tuple[str, str]] = {
    # slug: (group name of the service, its own module)
    "carriere": ("Gestion de carrière", "carriere"),
    "personnel": ("Administration du personnel", "personnel"),
    "remuneration": ("Rémunération", "paie"),
    "social": ("Social", "social"),
    "formation": ("Formation", "formation"),
}

ADMIN_GROUP = "Administrateur système"

# Group name -> (slug for demo accounts, modules it opens). Chefs de service
# open the same modules as their service; validation rights come in phase 2.11.
GROUPS: dict[str, tuple[str, tuple[str, ...]]] = {
    **{
        name: (slug, ("agents", module, "referentiels"))
        for slug, (name, module) in _SERVICES.items()
    },
    **{
        f"Chef de service — {name}": (f"chef-{slug}", ("agents", module, "referentiels"))
        for slug, (name, module) in _SERVICES.items()
    },
    # Salaries: Rémunération and Direction RH only. Care details: Social and
    # Direction RH only, which reads every HR module (stakeholders, 2026-11-17).
    # The Auditeur reads neither pay nor care details.
    "Direction RH": (
        "direction",
        (
            "agents",
            "carriere",
            "personnel",
            "paie",
            "social",
            "formation",
            "referentiels",
            "audit",
        ),
    ),
    "Auditeur": (
        "auditeur",
        ("agents", "carriere", "personnel", "formation", "referentiels", "audit"),
    ),
    # The audit log shows each reader only the modules they open (audit phase
    # D21): for the administrator, account changes and Référentiels.
    ADMIN_GROUP: ("admin", ("referentiels", "systeme", "audit")),
}

# Django admin rights of the Administrateur système: manage accounts and
# profiles, never delete them (an account that leaves is deactivated).
ACCOUNT_ADMIN_PERMISSIONS = (
    "accounts.view_user",
    "accounts.add_user",
    "accounts.change_user",
    "auth.view_group",
    "auth.add_group",
    "auth.change_group",
)

# Editing the organisation in Django admin: sites and units, never deleted
# (organisation phase D16).
ORGANISATION_EDIT_PERMISSIONS = tuple(
    f"referentiels.{action}_{model}"
    for model in ("site", "uniteorganisationnelle")
    for action in ("view", "add", "change")
)

# Editing the classification in Django admin: catégories, grades, échelons,
# never deleted (classification phase D18, D19).
CLASSIFICATION_EDIT_PERMISSIONS = tuple(
    f"referentiels.{action}_{model}"
    for model in ("categorie", "grade", "echelon")
    for action in ("view", "add", "change")
)

# Editing the fonctions in Django admin, never deleted (fonctions phase D11, D12).
FONCTION_EDIT_PERMISSIONS = tuple(
    f"referentiels.{action}_fonction" for action in ("view", "add", "change")
)

# Editing the contract types in Django admin, never deleted (contract types D12, D13).
TYPE_CONTRAT_EDIT_PERMISSIONS = tuple(
    f"referentiels.{action}_typecontrat" for action in ("view", "add", "change")
)

# Editing the document types and the documents each event requires, never deleted
# (document types D14, D15).
DOCUMENT_EDIT_PERMISSIONS = tuple(
    f"referentiels.{action}_{model}"
    for model in ("typedocument", "piecerequise")
    for action in ("view", "add", "change")
)

# Editing the exit reasons, suspension, sanction and distinction types, never deleted (exit
# reasons D14, D15; sanctions and distinctions D1).
SORTIE_EDIT_PERMISSIONS = tuple(
    f"referentiels.{action}_{model}"
    for model in ("motifsortie", "typesuspension", "typesanction", "typedistinction")
    for action in ("view", "add", "change")
)

# Editing the absence types, never deleted (absence types D10): the usual reference editors.
TYPE_ABSENCE_EDIT_PERMISSIONS = tuple(
    f"referentiels.{action}_typeabsence" for action in ("view", "add", "change")
)

# Editing the public holidays, never deleted (annual leave D1): the usual reference editors.
JOUR_FERIE_EDIT_PERMISSIONS = tuple(
    f"referentiels.{action}_jourferie" for action in ("view", "add", "change")
)

# Editing the overtime rates, never deleted (overtime D3): the usual reference editors.
MAJORATION_EDIT_PERMISSIONS = tuple(
    f"referentiels.{action}_majorationheures" for action in ("view", "add", "change")
)

# Editing the internship types, never deleted (interns D3): the usual reference editors.
TYPE_STAGE_EDIT_PERMISSIONS = tuple(
    f"referentiels.{action}_typestage" for action in ("view", "add", "change")
)

# Editing the general parameters, never deleted (general parameters D12, D13).
PARAMETRE_EDIT_PERMISSIONS = tuple(
    f"referentiels.{action}_parametre" for action in ("view", "add", "change")
)

# Correcting the alert types, which come with their calculator's migration: no creation
# (alert engine D5, D19).
TYPE_ALERTE_EDIT_PERMISSIONS = ("referentiels.view_typealerte", "referentiels.change_typealerte")

# Reference data the Gestion de carrière profiles and the administrator edit.
REFERENTIELS_EDIT_PERMISSIONS = (
    ORGANISATION_EDIT_PERMISSIONS
    + CLASSIFICATION_EDIT_PERMISSIONS
    + FONCTION_EDIT_PERMISSIONS
    + TYPE_CONTRAT_EDIT_PERMISSIONS
    + DOCUMENT_EDIT_PERMISSIONS
    + SORTIE_EDIT_PERMISSIONS
    + PARAMETRE_EDIT_PERMISSIONS
    + TYPE_ALERTE_EDIT_PERMISSIONS
    + TYPE_ABSENCE_EDIT_PERMISSIONS
    + JOUR_FERIE_EDIT_PERMISSIONS
    + MAJORATION_EDIT_PERMISSIONS
    + TYPE_STAGE_EDIT_PERMISSIONS
)

# Editing the banks, never deleted: they belong to pay, so Rémunération edits them
# rather than Gestion de carrière (banks D12, D13).
BANQUE_EDIT_PERMISSIONS = tuple(
    f"referentiels.{action}_banque" for action in ("view", "add", "change")
)

# Editing the pay items, never deleted: Rémunération and its chef (pay items D11). Whoever
# opens Paie reads them in SyRH.
RUBRIQUE_PAIE_EDIT_PERMISSIONS = tuple(
    f"paie.{action}_{model}"
    # and the pay scales (pay scales D11), and the header of the payslip (payslip D26)
    for model in ("rubriquepaie", "bareme", "entetebulletin")
    for action in ("view", "add", "change")
)

# Opening and starting the months of pay and submitting their closing: Rémunération and its chef
# (pay period D12). Who validates and approves is the circuit's.
PERIODE_PAIE_PERMISSIONS = (
    "paie.view_periodepaie",
    "paie.add_periodepaie",
    "paie.change_periodepaie",
    "paie.view_cloturepaie",
    "paie.view_versementscolarite",
    "paie.soumettre_cloture",
)

# Reading the month's calculation, with every agent's pay: Rémunération, its chef and the
# Direction RH (base salary D14).
CALCUL_PAIE_READ_PERMISSIONS = ("paie.view_calcul",)

# The entries of the month: typed by Rémunération and its chef, read by them and the Direction RH
# (typed items D29). They are validated with the month's closing.
SAISIE_PAIE_READ_PERMISSIONS = ("paie.view_saisiepaie",)
SAISIE_PAIE_PERMISSIONS = SAISIE_PAIE_READ_PERMISSIONS + ("paie.saisir_elements",)

# Writing why an anomaly of the control report is accepted: Rémunération and its chef. The report
# itself is read with the calculation (control report D12, D16).
JUSTIFICATION_ECART_PERMISSIONS = ("paie.justifier_ecarts",)

# The transfer orders: made by Rémunération and its chef, read by them and the Direction RH. Only
# the chef marks a returned transfer, which allows a second payment (bank transfer D17, D20).
VIREMENT_READ_PERMISSIONS = ("paie.view_ordrevirement",)
VIREMENT_PERMISSIONS = VIREMENT_READ_PERMISSIONS + ("paie.creer_virement",)
RETOUR_VIREMENT_PERMISSIONS = ("paie.signaler_retour",)

# The loans and the advances: entered by Rémunération and its chef, read by them and the Direction
# RH (advances and loans D19). Who validates them is the circuit's.
PRET_READ_PERMISSIONS = ("paie.view_pret",)
PRET_PERMISSIONS = PRET_READ_PERMISSIONS + ("paie.saisir_prets",)

# The final settlements, by the same people (final settlement D20).
DECOMPTE_READ_PERMISSIONS = ("paie.view_decomptefinal",)
DECOMPTE_PERMISSIONS = DECOMPTE_READ_PERMISSIONS + ("paie.saisir_decomptes",)

# The parallel run: kept by Rémunération and its chef, read by them and the Direction RH, who
# approves the switch in the circuit (parallel run D22).
DOUBLE_PAIE_READ_PERMISSIONS = ("paie.view_doublepaie",)
DOUBLE_PAIE_PERMISSIONS = DOUBLE_PAIE_READ_PERMISSIONS + ("paie.gerer_double_paie",)

# Emailing the payslips of an approved month: Rémunération and its chef; the report is read by
# whoever opens Paie (payslips by email D15).
ENVOI_BULLETINS_PERMISSIONS = ("paie.envoyer_bulletins",)

# Editing the agents in Django admin until the creation form of phase 2.9, never
# deleted: an agent's matricule is never reused (agent identity D14, D15).
AGENT_EDIT_PERMISSIONS = tuple(f"agents.{action}_agent" for action in ("view", "add", "change"))

# The agents' contact details, never deleted (contact details D15). Only the
# Direction RH reads and corrects them (stakeholders, 2026-11-26, Q35), on their own
# admin page, viewing the agents to pick one; it also enters those missing.
# Gestion de carrière still enters them at hiring, without reading them back.
COORDONNEES_ENTRY_PERMISSIONS = ("agents.add_coordonnees",)
COORDONNEES_READ_PERMISSIONS = (
    "agents.view_coordonnees",
    "agents.add_coordonnees",
    "agents.change_coordonnees",
    "agents.view_agent",
)

# Editing the agents' contracts, inline on the agent page, never deleted
# (contract D16).
CONTRAT_EDIT_PERMISSIONS = tuple(f"agents.{action}_contrat" for action in ("view", "add", "change"))

# Editing the agents' assignments and classifications, inline on the agent page,
# never deleted (position history D17).
AFFECTATION_EDIT_PERMISSIONS = tuple(
    f"agents.{action}_affectation" for action in ("view", "add", "change")
)
CLASSEMENT_EDIT_PERMISSIONS = tuple(
    f"agents.{action}_classement" for action in ("view", "add", "change")
)
# Interims, entered by Gestion de carrière, never deleted (interims D13).
INTERIM_EDIT_PERMISSIONS = tuple(f"agents.{action}_interim" for action in ("view", "add", "change"))
# Suspensions, reprises, exits, sanctions and distinctions, entered by Gestion de carrière,
# never deleted (suspensions D18, exit D14, sanctions and distinctions D13).
SUSPENSION_EDIT_PERMISSIONS = tuple(
    f"agents.{action}_{model}"
    for model in ("suspension", "reprise", "sortie", "sanction", "distinction")
    for action in ("view", "add", "change")
)

# Editing the agents' bank accounts on their own admin page, never deleted; pay
# data, so Rémunération edits them and views the agents to pick one, read-only
# (bank account D16, D17).
COMPTE_BANCAIRE_EDIT_PERMISSIONS = tuple(
    f"agents.{action}_comptebancaire" for action in ("view", "add", "change")
)
# The CNSS numbers, the same way (deductions D2).
AFFILIATION_CNSS_EDIT_PERMISSIONS = tuple(
    f"agents.{action}_affiliationcnss" for action in ("view", "add", "change")
)
PAIE_RECORD_EDIT_PERMISSIONS = (
    COMPTE_BANCAIRE_EDIT_PERMISSIONS + AFFILIATION_CNSS_EDIT_PERMISSIONS + ("agents.view_agent",)
)

# Uploading and retiring the agents' scanned documents through the API, never
# deleted (document storage D15); view also opens the read-only admin page.
AGENT_DOCUMENT_EDIT_PERMISSIONS = tuple(
    f"agents.{action}_document" for action in ("view", "add", "change")
)

# Attaching documents to events and removing those links, never deleted
# (documents on events D20): the same profiles as the documents.
PIECE_JOINTE_EDIT_PERMISSIONS = tuple(
    f"agents.{action}_piecejointe" for action in ("view", "add", "change")
)
AGENT_FILE_EDIT_PERMISSIONS = AGENT_DOCUMENT_EDIT_PERMISSIONS + PIECE_JOINTE_EDIT_PERMISSIONS

# Dependants, entered by Administration du personnel (wife D9, children D11, ADM-12, ADM-13).
DEPENDANT_EDIT_PERMISSIONS = tuple(
    f"agents.{action}_{model}"
    for model in ("conjoint", "enfant", "findependance")
    for action in ("view", "add", "change")
)

# Absences, entered by Administration du personnel, never deleted (absences D9, ADM-01).
ABSENCE_EDIT_PERMISSIONS = tuple(f"agents.{action}_absence" for action in ("view", "add", "change"))

# Overtime, by the same people, never deleted (overtime D18, ADM-09).
HEURES_SUP_EDIT_PERMISSIONS = tuple(
    f"agents.{action}_heuressup" for action in ("view", "add", "change")
)

# Opening leave balances, by the same people, never deleted (annual leave D10, D13).
SOLDE_CONGE_EDIT_PERMISSIONS = tuple(
    f"agents.{action}_soldeconge" for action in ("view", "add", "change")
)

# The birth dates of maternity leave (maternity and sickness D6): those who enter them, Social
# and the Direction RH.
NAISSANCE_READ_PERMISSIONS = ("agents.view_naissance_absence",)

# The providers, their agreements, their price lists, the care vouchers and their care types, never
# deleted (hospitals and providers D12, tariff grid D18, care vouchers D19): Social and its chef.
# Whoever opens Social reads them.
PRESTATAIRE_EDIT_PERMISSIONS = tuple(
    f"social.{action}_{model}"
    for model in (
        "prestataire",
        "convention",
        "grilletarifaire",
        "tarif",
        "bondesoins",
        "typesoin",
        "facturesoins",  # invoice entry D10
        "lignefacture",
        "exclusion",  # exclusions D3
    )
    for action in ("view", "add", "change")
) + (
    "social.view_impressionbon",  # voucher printing D19
    "social.add_impressionbon",
    "social.view_utilisationbon",  # voucher lifecycle D12
    "social.add_utilisationbon",
    "social.change_utilisationbon",
    "social.view_annulationbon",
    "social.add_annulationbon",
)
# The catalogue of the trainings and the organisations, never deleted: Formation and its chef.
# Whoever opens Formation reads it (training catalogue D6).
FORMATION_EDIT_PERMISSIONS = tuple(
    f"formation.{action}_{model}"
    for model in ("formation", "organisme", "session", "inscription", "besoin", "planformation")
    for action in ("view", "add", "change")
)
# Cancelling an emergency undoes what a superior validated (voucher lifecycle D7).
ANNULER_URGENCE_PERMISSIONS = ("social.annuler_urgence",)

# The month's days of absence for pay (maternity and sickness D13, days of absence for pay D21):
# read, and submitted by Administration du personnel and its chef.
ABSENCE_PAIE_READ_PERMISSIONS = ("agents.view_absences_paie",)
RELEVE_ABSENCES_PERMISSIONS = ABSENCE_PAIE_READ_PERMISSIONS + ("agents.soumettre_releve_absences",)

# Interns D19: Administration du personnel and its chef keep the register; the allowances are
# read by them, Rémunération and the Direction RH; the phone, email and documents by them and the
# Direction RH. The identity of a validated intern is corrected by the chef or the Direction RH
# (D5).
PRIMES_STAGE_READ_PERMISSIONS = ("stagiaires.view_primes",)
CONTACT_STAGIAIRE_READ_PERMISSIONS = ("stagiaires.view_contact_stagiaire",)
DOCUMENT_STAGIAIRE_READ_PERMISSIONS = ("stagiaires.view_documentstagiaire",)
IDENTITE_STAGIAIRE_PERMISSIONS = ("stagiaires.corriger_identite",)
STAGIAIRE_EDIT_PERMISSIONS = (
    tuple(
        f"stagiaires.{action}_{model}"
        for model in ("stagiaire", "stage", "documentstagiaire")
        for action in ("view", "add", "change")
    )
    + PRIMES_STAGE_READ_PERMISSIONS
    + CONTACT_STAGIAIRE_READ_PERMISSIONS
)

# Day labourers D18: the same profiles as for the interns. The rates, days worked and statement
# come with view_montants.
MONTANTS_JOURNALIERS_READ_PERMISSIONS = ("journaliers.view_montants",)
DIRECTION_JOURNALIERS_PERMISSIONS = MONTANTS_JOURNALIERS_READ_PERMISSIONS + (
    "journaliers.view_contact_journalier",
    "journaliers.view_documentjournalier",
    "journaliers.corriger_identite",
)
JOURNALIER_EDIT_PERMISSIONS = (
    tuple(
        f"journaliers.{action}_{model}"
        for model in ("journalier", "engagement", "documentjournalier", "jourpreste")
        for action in ("view", "add", "change")
    )
    + MONTANTS_JOURNALIERS_READ_PERMISSIONS
    + ("journaliers.view_contact_journalier", "journaliers.soumettre_releve")
)

# The templates of the documents and the documents issued, never deleted (document templates D4,
# D13).
MODELE_DOCUMENT_EDIT_PERMISSIONS = tuple(
    f"editions.{action}_modeledocument" for action in ("view", "add", "change")
)
DOCUMENT_EDITE_READ_PERMISSIONS = ("editions.view_documentedite",)
DOCUMENT_EDITE_PERMISSIONS = DOCUMENT_EDITE_READ_PERMISSIONS + (
    "editions.add_documentedite",
    "editions.change_documentedite",
)
EDITIONS_PERMISSIONS = MODELE_DOCUMENT_EDIT_PERMISSIONS + DOCUMENT_EDITE_PERMISSIONS

# What the Gestion de carrière profiles edit on the agent record.
AGENT_RECORD_EDIT_PERMISSIONS = (
    AGENT_EDIT_PERMISSIONS
    + COORDONNEES_ENTRY_PERMISSIONS
    + CONTRAT_EDIT_PERMISSIONS
    + AFFECTATION_EDIT_PERMISSIONS
    + CLASSEMENT_EDIT_PERMISSIONS
    + INTERIM_EDIT_PERMISSIONS
    + SUSPENSION_EDIT_PERMISSIONS
    + AGENT_FILE_EDIT_PERMISSIONS
)

# Sanctions and distinctions D14: the sanctions are read by the profiles opening Carrière;
# Gestion de carrière reads them through its edit rights.
SANCTION_READ_PERMISSIONS = ("agents.view_sanction",)

# Validation workflow D9, D18: the Direction RH follows every pending operation and sets
# which kinds it must approve.
VALIDATION_DRH_PERMISSIONS = (
    "validations.suivre_operations",
    "validations.view_regleapprobation",
    "validations.change_regleapprobation",
)

# Data import D12: the take-over of existing files, supervised by the Direction RH.
IMPORT_PERMISSIONS = ("agents.importer_dossiers", "agents.view_importdossiers")

# Group name -> Django permissions beyond module access. These groups work in
# Django admin, so their demo accounts get "Statut équipe".
EXTRA_PERMISSIONS: dict[str, tuple[str, ...]] = {
    ADMIN_GROUP: (
        ACCOUNT_ADMIN_PERMISSIONS
        + REFERENTIELS_EDIT_PERMISSIONS
        + BANQUE_EDIT_PERMISSIONS
        + MODELE_DOCUMENT_EDIT_PERMISSIONS
    ),
    "Gestion de carrière": (
        REFERENTIELS_EDIT_PERMISSIONS + AGENT_RECORD_EDIT_PERMISSIONS + EDITIONS_PERMISSIONS
    ),
    "Chef de service — Gestion de carrière": (
        REFERENTIELS_EDIT_PERMISSIONS + AGENT_RECORD_EDIT_PERMISSIONS + EDITIONS_PERMISSIONS
    ),
    "Administration du personnel": (
        EDITIONS_PERMISSIONS
        + AGENT_FILE_EDIT_PERMISSIONS
        + DEPENDANT_EDIT_PERMISSIONS
        + ABSENCE_EDIT_PERMISSIONS
        + HEURES_SUP_EDIT_PERMISSIONS
        + NAISSANCE_READ_PERMISSIONS
        + RELEVE_ABSENCES_PERMISSIONS
        + SOLDE_CONGE_EDIT_PERMISSIONS
        + STAGIAIRE_EDIT_PERMISSIONS
        + JOURNALIER_EDIT_PERMISSIONS
    ),
    "Chef de service — Administration du personnel": (
        EDITIONS_PERMISSIONS
        + AGENT_FILE_EDIT_PERMISSIONS
        + DEPENDANT_EDIT_PERMISSIONS
        + ABSENCE_EDIT_PERMISSIONS
        + HEURES_SUP_EDIT_PERMISSIONS
        + NAISSANCE_READ_PERMISSIONS
        + RELEVE_ABSENCES_PERMISSIONS
        + SOLDE_CONGE_EDIT_PERMISSIONS
        + STAGIAIRE_EDIT_PERMISSIONS
        + JOURNALIER_EDIT_PERMISSIONS
        + IDENTITE_STAGIAIRE_PERMISSIONS
        + ("journaliers.corriger_identite",)
    ),
    "Rémunération": (
        BANQUE_EDIT_PERMISSIONS
        + RUBRIQUE_PAIE_EDIT_PERMISSIONS
        + PERIODE_PAIE_PERMISSIONS
        + CALCUL_PAIE_READ_PERMISSIONS
        + SAISIE_PAIE_PERMISSIONS
        + JUSTIFICATION_ECART_PERMISSIONS
        + VIREMENT_PERMISSIONS
        + PRET_PERMISSIONS
        + DECOMPTE_PERMISSIONS
        + ENVOI_BULLETINS_PERMISSIONS
        + DOUBLE_PAIE_PERMISSIONS
        + PAIE_RECORD_EDIT_PERMISSIONS
        + ABSENCE_PAIE_READ_PERMISSIONS
        + PRIMES_STAGE_READ_PERMISSIONS
        + MONTANTS_JOURNALIERS_READ_PERMISSIONS
    ),
    "Chef de service — Rémunération": (
        BANQUE_EDIT_PERMISSIONS
        + RUBRIQUE_PAIE_EDIT_PERMISSIONS
        + PERIODE_PAIE_PERMISSIONS
        + CALCUL_PAIE_READ_PERMISSIONS
        + SAISIE_PAIE_PERMISSIONS
        + JUSTIFICATION_ECART_PERMISSIONS
        + VIREMENT_PERMISSIONS
        + PRET_PERMISSIONS
        + DECOMPTE_PERMISSIONS
        + ENVOI_BULLETINS_PERMISSIONS
        + DOUBLE_PAIE_PERMISSIONS
        + RETOUR_VIREMENT_PERMISSIONS
        + PAIE_RECORD_EDIT_PERMISSIONS
        + ABSENCE_PAIE_READ_PERMISSIONS
        + PRIMES_STAGE_READ_PERMISSIONS
        + MONTANTS_JOURNALIERS_READ_PERMISSIONS
    ),
    "Direction RH": (
        COORDONNEES_READ_PERMISSIONS
        + VALIDATION_DRH_PERMISSIONS
        + IMPORT_PERMISSIONS
        + SANCTION_READ_PERMISSIONS
        + NAISSANCE_READ_PERMISSIONS
        + ABSENCE_PAIE_READ_PERMISSIONS
        + CALCUL_PAIE_READ_PERMISSIONS
        + VIREMENT_READ_PERMISSIONS
        + PRET_READ_PERMISSIONS
        + DECOMPTE_READ_PERMISSIONS
        + DOUBLE_PAIE_READ_PERMISSIONS
        + SAISIE_PAIE_READ_PERMISSIONS
        + PRIMES_STAGE_READ_PERMISSIONS
        + CONTACT_STAGIAIRE_READ_PERMISSIONS
        + DOCUMENT_STAGIAIRE_READ_PERMISSIONS
        + IDENTITE_STAGIAIRE_PERMISSIONS
        + DIRECTION_JOURNALIERS_PERMISSIONS
        + DOCUMENT_EDITE_READ_PERMISSIONS
    ),
}

# Group name -> rights of profiles that do not work in Django admin (their demo accounts get no
# "Statut équipe"): the Auditeur reads the sanctions (sanctions D14), Social works in its own
# screens.
SCREEN_PERMISSIONS: dict[str, tuple[str, ...]] = {
    "Auditeur": SANCTION_READ_PERMISSIONS + DOCUMENT_EDITE_READ_PERMISSIONS,
    "Social": NAISSANCE_READ_PERMISSIONS + PRESTATAIRE_EDIT_PERMISSIONS,
    "Chef de service — Social": (
        NAISSANCE_READ_PERMISSIONS + PRESTATAIRE_EDIT_PERMISSIONS + ANNULER_URGENCE_PERMISSIONS
    ),
    "Formation": FORMATION_EDIT_PERMISSIONS,
    "Chef de service — Formation": FORMATION_EDIT_PERMISSIONS,
}

# Group name -> permissions taken away on purpose. sync_groups() otherwise only adds,
# so a right a profile has lost is listed here to be removed from existing databases.
REVOKED_PERMISSIONS: dict[str, tuple[str, ...]] = {
    # Contact details: read by the Direction RH only (stakeholders, 2026-11-26, Q35).
    "Gestion de carrière": ("agents.view_coordonnees", "agents.change_coordonnees"),
    "Chef de service — Gestion de carrière": (
        "agents.view_coordonnees",
        "agents.change_coordonnees",
    ),
}


def module_permission(module: str) -> str:
    """Full permission name for a module, as user.has_perm() expects it."""
    if module not in MODULES:
        raise ValueError(f"Unknown module: {module!r}")
    return f"accounts.access_{module}"


def group_permissions(name: str) -> list[str]:
    _, modules = GROUPS[name]
    return (
        [module_permission(module) for module in modules]
        + list(EXTRA_PERMISSIONS.get(name, ()))
        + list(SCREEN_PERMISSIONS.get(name, ()))
    )


def sync_groups() -> None:
    """Create missing groups, add missing permissions, remove revoked ones.

    Adds, and removes only what REVOKED_PERMISSIONS lists: other permissions granted
    later in Django admin are kept, so "configurable profiles" survive every
    deployment. Runs after migrate. What it creates, adds or removes is written to
    the audit log, with no author.
    """
    from django.contrib.auth.models import Group, Permission

    from apps.audit import service
    from apps.audit.models import COMPTES

    for name in GROUPS:
        group, created = Group.objects.get_or_create(name=name)
        wanted = group_permissions(name)
        revoked = REVOKED_PERMISSIONS.get(name, ())
        found = list(
            Permission.objects.filter(
                content_type__app_label__in={n.split(".")[0] for n in (*wanted, *revoked)}
            ).select_related("content_type")
        )
        by_name = {f"{p.content_type.app_label}.{p.codename}": p for p in found}
        missing = [n for n in wanted if n not in by_name]
        if missing:
            raise RuntimeError(f"Permissions not found for {name!r}: {missing}")

        before = service.m2m_snapshot(group, ["permissions"])
        group.permissions.add(*(by_name[n] for n in wanted))
        group.permissions.remove(*(by_name[n] for n in revoked if n in by_name))
        changes = service.m2m_changes(Group, before, service.m2m_snapshot(group, ["permissions"]))
        if created:
            changes = service.changes(Group, {}, service.snapshot(group)) + changes
        service.record(
            group,
            service.Action.CREATION if created else service.Action.MODIFICATION,
            changes,
            module=COMPTES,
        )
