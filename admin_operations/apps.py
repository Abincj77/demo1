from django.apps import AppConfig


class AdminOperationsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'admin_operations'

def ready(self):
    import admin_operations.signals
