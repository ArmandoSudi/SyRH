from django.apps import AppConfig


class AgentsConfig(AppConfig):
    name = "apps.agents"
    verbose_name = "Agents"

    def ready(self):
        from apps.validations import services

        from .validation import verifier_pieces

        if verifier_pieces not in services.verifications:
            services.verifications.append(verifier_pieces)
