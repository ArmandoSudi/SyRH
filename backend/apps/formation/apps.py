from django.apps import AppConfig


class FormationConfig(AppConfig):
    name = "apps.formation"
    verbose_name = "Formation"

    def ready(self):
        from apps.agents.formations import sources
        from apps.validations import services

        from .sessions import jours_de_formation, verifier_inscription

        if verifier_inscription not in services.verifications:
            services.verifications.append(verifier_inscription)
        if jours_de_formation not in sources:
            sources.append(jours_de_formation)
