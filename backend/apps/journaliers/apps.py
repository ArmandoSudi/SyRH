from django.apps import AppConfig


class JournaliersConfig(AppConfig):
    name = "apps.journaliers"
    verbose_name = "Journaliers"

    def ready(self):
        from apps.validations import services

        from .jours import verifier_releve
        from .services import registre

        for verification in (registre.verifier, verifier_releve):
            if verification not in services.verifications:
                services.verifications.append(verification)
