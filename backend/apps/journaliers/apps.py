from django.apps import AppConfig


class JournaliersConfig(AppConfig):
    name = "apps.journaliers"
    verbose_name = "Journaliers"

    def ready(self):
        from apps.validations import services

        from .services import registre

        if registre.verifier not in services.verifications:
            services.verifications.append(registre.verifier)
