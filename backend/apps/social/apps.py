from django.apps import AppConfig


class SocialConfig(AppConfig):
    name = "apps.social"
    verbose_name = "Social"

    def ready(self):
        from apps.validations import services

        from .bons import verifier_bon

        if verifier_bon not in services.verifications:
            services.verifications.append(verifier_bon)
