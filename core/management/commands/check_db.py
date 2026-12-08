"""
Check that the database is connected and that data can be saved, read,
updated and deleted.

Run: python manage.py check_db
"""
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from core.models import ClientNode, FederatedRound, AttackLog, ModelPerformance, TrainingSession


class _Rollback(Exception):
    pass


class Command(BaseCommand):
    help = "Check the database connection and test saving/reading/updating/deleting data"

    def handle(self, *args, **options):
        ok = self.style.SUCCESS
        s = connection.settings_dict

        # 1. Connection
        try:
            with connection.cursor() as cur:
                cur.execute("SELECT version()" if connection.vendor == 'postgresql' else "SELECT 1")
                version = cur.fetchone()[0]
        except Exception as e:
            raise CommandError(f"Could not connect to the database: {e}")

        self.stdout.write(ok("✅ Connected to the database"))
        self.stdout.write(f"   Engine:   {connection.vendor}")
        self.stdout.write(f"   Database: {s.get('NAME')}")
        self.stdout.write(f"   Server:   {s.get('HOST') or 'local'}:{s.get('PORT') or ''}")
        if connection.vendor == 'postgresql':
            self.stdout.write(f"   Version:  {str(version).split(',')[0]}")
        else:
            self.stdout.write(self.style.WARNING("   ⚠️  This is not PostgreSQL - check DATABASE_URL in .env"))

        # 2. Tables and how many rows they hold
        try:
            counts = {
                'Users': User.objects.count(),
                'Client nodes': ClientNode.objects.count(),
                'Federated rounds': FederatedRound.objects.count(),
                'Attack logs': AttackLog.objects.count(),
                'Model performances': ModelPerformance.objects.count(),
                'Training sessions': TrainingSession.objects.count(),
            }
        except Exception as e:
            raise CommandError(f"Tables are missing - run 'python manage.py migrate' first. ({e})")

        self.stdout.write(ok("\n✅ Tables found. Rows stored:"))
        for name, n in counts.items():
            self.stdout.write(f"   {name:<20} {n}")

        # 3. Save / read / update / delete test, undone afterwards
        try:
            with transaction.atomic():
                c = ClientNode.objects.create(name='__db_check__', ip_address='0.0.0.0')
                assert ClientNode.objects.get(pk=c.pk).name == '__db_check__'
                ClientNode.objects.filter(pk=c.pk).update(status='offline')
                assert ClientNode.objects.get(pk=c.pk).status == 'offline'
                ClientNode.objects.filter(pk=c.pk).delete()
                assert not ClientNode.objects.filter(pk=c.pk).exists()
                raise _Rollback()   # leave the database exactly as it was
        except _Rollback:
            pass
        except Exception as e:
            raise CommandError(f"Save/read/update/delete test failed: {e}")

        self.stdout.write(ok("\n✅ Save, read, update and delete all work (test row removed)"))

        admins = list(User.objects.filter(is_superuser=True, is_active=True).values_list('username', flat=True))
        if admins:
            self.stdout.write(ok(f"✅ Admin panel users: {', '.join(admins)}"))
        else:
            self.stdout.write(self.style.WARNING(
                "⚠️  No admin user yet - run 'python manage.py create_default_users'"))
