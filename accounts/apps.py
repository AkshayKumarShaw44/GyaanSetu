from django.apps import AppConfig
from django.conf import settings


class AccountsConfig(AppConfig):
    default_auto_field = 'django_mongodb_backend.fields.ObjectIdAutoField' if getattr(settings, 'USE_MONGODB', False) else 'django.db.models.BigAutoField'
    name = 'accounts'

    def ready(self):
        # When running with django_mongodb_backend, disconnect create_permissions
        # from post_migrate signal because ContentType in MongoDB uses ObjectId
        # whereas Permission.content_type integer PK lookups are incompatible.
        engine = settings.DATABASES.get('default', {}).get('ENGINE', '')
        if 'django_mongodb_backend' in engine:
            try:
                from django.db.models.signals import post_migrate
                from django.contrib.auth.management import create_permissions
                post_migrate.disconnect(
                    create_permissions,
                    dispatch_uid='django.contrib.auth.management.create_permissions'
                )
            except Exception:
                pass
