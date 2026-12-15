from django.apps import AppConfig


class PaieConfig(AppConfig):
    name = "apps.paie"
    verbose_name = "Paie"

    def ready(self):
        from apps.validations import services

        from .periodes import verifier_cloture

        if verifier_cloture not in services.verifications:
            services.verifications.append(verifier_cloture)
