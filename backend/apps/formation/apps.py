from django.apps import AppConfig


class FormationConfig(AppConfig):
    name = "apps.formation"
    verbose_name = "Formation"

    def ready(self):
        from apps.validations import services

        from .sessions import verifier_inscription

        if verifier_inscription not in services.verifications:
            services.verifications.append(verifier_inscription)
