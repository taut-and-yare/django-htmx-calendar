"""Re-sync the calendar event of every page that uses CalendarEventPageMixin."""

from django.core.management.base import BaseCommand
from django.core.management.base import CommandError

try:
    from wagtail.models import Page

    from htmx_calendar.wagtail_mixins import CalendarEventPageMixin
except (ImportError, RuntimeError) as exc:  # Wagtail not installed, or not in INSTALLED_APPS
    if isinstance(exc, ImportError) and not (exc.name or "").startswith("wagtail"):
        raise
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
        for page in Page.objects.type(CalendarEventPageMixin).specific().iterator():
            page.sync_calendar_event()
            count += 1
        self.stdout.write(f"Synced {count} pages.")
