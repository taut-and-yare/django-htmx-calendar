from importlib import import_module

from django.apps import AppConfig
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


class HtmxCalendarConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "htmx_calendar"
    verbose_name = "HTMX Calendar"

    def ready(self):
        setting = getattr(settings, "CALENDRIER_PERMISSION_CHECK", None)
        if not setting:
            return
        module_path, attr = setting.rsplit(".", 1)
        try:
            module = import_module(module_path)
            fn = getattr(module, attr)
        except (ImportError, AttributeError) as exc:
            msg = (
                f"CALENDRIER_PERMISSION_CHECK '{setting}' could not be imported: {exc}"
            )
            raise ImproperlyConfigured(msg) from exc
        if not callable(fn):
            msg = f"CALENDRIER_PERMISSION_CHECK '{setting}' is not callable."
            raise ImproperlyConfigured(msg)
