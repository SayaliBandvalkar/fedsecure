"""
Create the admin and analyst accounts if they don't exist yet.

Run: python manage.py create_default_users

Usernames and passwords come from environment variables (or .env):
    ADMIN_USERNAME    (default: admin)
    ADMIN_PASSWORD    required when DEBUG is off
    ADMIN_EMAIL       (optional)
    ANALYST_USERNAME  (default: analyst)
    ANALYST_PASSWORD  required when DEBUG is off

With DEBUG=True (your own computer) the demo passwords admin123 / analyst123
are used when none are set. On a live site (DEBUG off) the demo passwords are
never used: an account whose password isn't set is simply not created.
Existing accounts are never changed.
"""
import os

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

DEMO_PASSWORDS = {'admin': 'admin123', 'analyst': 'analyst123'}


class Command(BaseCommand):
    help = "Create default users (admin + analyst) from ADMIN_* / ANALYST_* settings"

    def _password(self, role):
        password = os.environ.get(f'{role.upper()}_PASSWORD', '').strip()
        if password:
            return password
        if settings.DEBUG:
            return DEMO_PASSWORDS[role]
        return None

    def handle(self, *args, **kwargs):
        # Analyst user
        analyst_name = os.environ.get('ANALYST_USERNAME', 'analyst').strip() or 'analyst'
        if User.objects.filter(username=analyst_name).exists():
            self.stdout.write(f"Analyst user '{analyst_name}' already exists - left unchanged")
        else:
            password = self._password('analyst')
            if password is None:
                self.stdout.write(self.style.WARNING(
                    "ANALYST_PASSWORD is not set - analyst user NOT created "
                    "(demo passwords are not allowed when DEBUG is off)"))
            else:
                User.objects.create_user(username=analyst_name, password=password)
                self.stdout.write(self.style.SUCCESS(f"Analyst user '{analyst_name}' created"))

        # Admin user
        admin_name = os.environ.get('ADMIN_USERNAME', 'admin').strip() or 'admin'
        if User.objects.filter(username=admin_name).exists():
            self.stdout.write(f"Admin user '{admin_name}' already exists - left unchanged")
        else:
            password = self._password('admin')
            if password is None:
                self.stdout.write(self.style.WARNING(
                    "ADMIN_PASSWORD is not set - admin user NOT created "
                    "(demo passwords are not allowed when DEBUG is off)"))
            else:
                User.objects.create_superuser(
                    username=admin_name,
                    email=os.environ.get('ADMIN_EMAIL', '').strip(),
                    password=password,
                )
                self.stdout.write(self.style.SUCCESS(f"Admin user '{admin_name}' created"))

        self.stdout.write(self.style.SUCCESS("Done"))
