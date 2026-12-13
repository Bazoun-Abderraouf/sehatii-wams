"""post_migrate handlers: groups with model permissions, and the first admin."""
import logging

from django.conf import settings
from django.contrib.auth.models import Group, Permission

log = logging.getLogger("sehatii.auth")

GROUP_PERMISSIONS = {
    "ADMIN": ["add_account", "change_account", "delete_account", "view_account"],
    "DOCTOR": ["view_account"],
    "PATIENT": ["view_account"],
}


def create_groups(sender=None, **kwargs):
    for name, codenames in GROUP_PERMISSIONS.items():
        group, _ = Group.objects.get_or_create(name=name)
        perms = Permission.objects.filter(content_type__app_label="accounts", codename__in=codenames)
        group.permissions.set(perms)


def create_first_admin(sender=None, **kwargs):
    """Create the admin from FIRST_ADMIN_EMAIL / FIRST_ADMIN_PASSWORD once."""
    from .models import Account, Role

    email = (settings.FIRST_ADMIN_EMAIL or "").strip().lower()
    password = settings.FIRST_ADMIN_PASSWORD
    if not email or not password:
        return None
    if Account.objects.filter(email=email).exists():
        return None
    admin = Account.objects.create_user(
        email, password, full_name="Administrateur Sehatii", role=Role.ADMIN, is_staff=True
    )
    log.info("first admin %s created", email)
    return admin
