from django.apps import AppConfig
from django.db.models.signals import post_migrate


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"

    def ready(self):
        from .signals import create_first_admin, create_groups

        # Groups/permissions first, then the first admin (which needs the ADMIN group).
        post_migrate.connect(create_groups, sender=self, dispatch_uid="accounts_create_groups")
        post_migrate.connect(create_first_admin, sender=self, dispatch_uid="accounts_first_admin")
