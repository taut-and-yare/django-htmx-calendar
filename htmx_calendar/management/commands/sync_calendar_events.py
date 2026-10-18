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
            msg = "sync_calendar_events needs Wagtail in INSTALLED_APPS."
            raise CommandError(msg)
        count = 0
        failures = 0
        for page in Page.objects.type(CalendarEventPageMixin).specific().iterator():
            try:
                page.sync_calendar_event()
            except Exception as exc:  # noqa: BLE001 - one bad page must not stop the rest
                failures += 1
                self.stderr.write(f"Page {page.pk} ({page.title}): {exc}")
            else:
                count += 1
        self.stdout.write(f"Synced {count} pages.")
        if failures:
            msg = f"{failures} pages could not be synced."
            raise CommandError(msg)
