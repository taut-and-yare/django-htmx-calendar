"""Re-sync the calendar event of every page that uses CalendarEventPageMixin."""

from django.apps import apps
from django.core.management.base import BaseCommand
from django.core.management.base import CommandError

try:
    from htmx_calendar.wagtail_mixins import CalendarEventPageMixin
except (ImportError, RuntimeError):  # Wagtail is not installed
    CalendarEventPageMixin = None


class Command(BaseCommand):
    help = (
        "Re-sync the calendar event of every page using CalendarEventPageMixin "
        "(after privacy changes or bulk updates). Safe to run at any time."
    )

    def handle(self, *args, **options):
        if CalendarEventPageMixin is None:
            msg = "sync_calendar_events needs Wagtail."
            raise CommandError(msg)
        count = 0
        for model in apps.get_models():
            if issubclass(model, CalendarEventPageMixin):
                for page in model.objects.all():
                    page.sync_calendar_event()
                    count += 1
        self.stdout.write(f"Synced {count} pages.")
