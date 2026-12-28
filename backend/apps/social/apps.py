from django.apps import AppConfig


class SocialConfig(AppConfig):
    name = "apps.social"
    verbose_name = "Social"

    def ready(self):
        from apps.validations import services

        from . import alertes  # noqa: F401 - registers the calculator
        from .bons import verifier_bon
        from .factures import approbation_facture

        if verifier_bon not in services.verifications:
            services.verifications.append(verifier_bon)
        if approbation_facture not in services.approbations:
            services.approbations.append(approbation_facture)
