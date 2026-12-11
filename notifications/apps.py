from django.apps import AppConfig
from django.conf import settings

class NotificationsConfig(AppConfig):
    default_auto_field = 'django_mongodb_backend.fields.ObjectIdAutoField' if getattr(settings, 'USE_MONGODB', False) else 'django.db.models.BigAutoField'
    name = 'notifications'
