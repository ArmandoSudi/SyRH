from django.apps import AppConfig


class StagiairesConfig(AppConfig):
    name = "apps.stagiaires"
    verbose_name = "Stagiaires"

    def ready(self):
        from apps.validations import services

        from . import alertes  # noqa: F401 - registers the calculator
        from .services import verifier_stage

        if verifier_stage not in services.verifications:
            services.verifications.append(verifier_stage)
