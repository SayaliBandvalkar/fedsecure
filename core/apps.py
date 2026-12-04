from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'core'

    def ready(self):
        # Only connect signals here. Never query the database in ready():
        # it runs before migrations, so it crashes `migrate` on a fresh database.
        # Default users are created by `python manage.py create_default_users`
        # (or `seed_data`).
        from .signals import connect_training_signal
        connect_training_signal()
