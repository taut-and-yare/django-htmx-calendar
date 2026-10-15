from django.apps import AppConfig


class HtmxCalendarConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "htmx_calendar"
    verbose_name = "HTMX Calendar"

    def ready(self):
        # Importing the module registers the system checks. It waits for
        # ready() because the checks import models, which the app registry
        # must have loaded first.
        from . import checks  # noqa: F401, PLC0415
