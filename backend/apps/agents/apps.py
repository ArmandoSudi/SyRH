from django.apps import AppConfig


class AgentsConfig(AppConfig):
    name = "apps.agents"
    verbose_name = "Agents"

    def ready(self):
        from apps.validations import services

        from . import alertes  # noqa: F401  registers the agents' alert kinds
        from .comptes import verifier_compte
        from .conges import approbation_conge
        from .heures_sup import approbation_heures, verifier_heures
        from .maladies import approbation_maladie
        from .releves import verifier_releve
        from .validation import verifier_pieces

        if verifier_pieces not in services.verifications:
            services.verifications.append(verifier_pieces)
        if verifier_releve not in services.verifications:
            services.verifications.append(verifier_releve)
        if verifier_heures not in services.verifications:
            services.verifications.append(verifier_heures)
        if verifier_compte not in services.verifications:
            services.verifications.append(verifier_compte)
        if approbation_heures not in services.approbations:
            services.approbations.append(approbation_heures)
        if approbation_conge not in services.approbations:
            services.approbations.append(approbation_conge)
        if approbation_maladie not in services.approbations:
            services.approbations.append(approbation_maladie)
