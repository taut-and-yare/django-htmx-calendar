from django.apps import AppConfig


class SourceAppConfig(AppConfig):
    name = "tests.sourceapp"
    label = "sourceapp"
    default_auto_field = "django.db.models.BigAutoField"
