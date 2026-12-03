from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _lier_groupes(sender, **kwargs):
    from django.apps import apps

    from .defauts import lier_groupes_par_defaut

    # Same moment as accounts' sync_groups(), which is connected first and so has created
    # the profile groups by now.
    last = [config for config in apps.get_app_configs() if config.models_module is not None][-1]
    if sender is last:
        lier_groupes_par_defaut()


class AlertesConfig(AppConfig):
    name = "apps.alertes"
    verbose_name = "Alertes"

    def ready(self):
        post_migrate.connect(_lier_groupes, dispatch_uid="alertes_lier_groupes")
