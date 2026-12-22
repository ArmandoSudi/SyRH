from django.apps import AppConfig


class PaieConfig(AppConfig):
    name = "apps.paie"
    verbose_name = "Paie"

    def ready(self):
        from apps.validations import services

        from .decomptes import verifier_decompte
        from .double_bascule import verifier_bascule
        from .periodes import verifier_cloture
        from .prets import verifier_pret

        for verifier in (verifier_cloture, verifier_pret, verifier_decompte, verifier_bascule):
            if verifier not in services.verifications:
                services.verifications.append(verifier)
