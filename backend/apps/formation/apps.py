from django.apps import AppConfig


class FormationConfig(AppConfig):
    name = "apps.formation"
    verbose_name = "Formation"

    def ready(self):
        from apps.agents.formations import sources
        from apps.validations import services

        from .plans import approbation_inscription, verifier_plan
        from .sessions import jours_de_formation, verifier_inscription

        if verifier_inscription not in services.verifications:
            services.verifications.append(verifier_inscription)
        if jours_de_formation not in sources:
            sources.append(jours_de_formation)
        if verifier_plan not in services.verifications:
            services.verifications.append(verifier_plan)
        if approbation_inscription not in services.approbations:
            services.approbations.append(approbation_inscription)
