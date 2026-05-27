from dateutil.rrule import MONTHLY, WEEKLY
from django.contrib.sites.models import Site
from django.core.management.base import BaseCommand
from django.utils import timezone
from recurrence import Recurrence, Rule

from htmx_calendar.models import Calendar, Event, EventInCalendar


class Command(BaseCommand):
    help = "Seeds sample Site, Calendar, and Events for sandbox manual testing."

    def handle(self, *args, **options):
        site, _ = Site.objects.update_or_create(
            id=1,
            defaults={"domain": "localhost:8000", "name": "Sandbox"},
        )
        self.stdout.write(f"  Site: {site}")

        calendar, created = Calendar.objects.get_or_create(
            site=site,
            slug="demo",
            defaults={"name": "Demo Calendar"},
        )
        action = "Created" if created else "Already exists"
        self.stdout.write(f"  {action} calendar: {calendar}")

        now = timezone.now().replace(minute=0, second=0, microsecond=0)

        events_data = [
            {
                "title": "Weekly standup",
                "duration": 30,
                "dtstart": now.replace(hour=9),
                "recurrences": Recurrence(rrules=[Rule(freq=WEEKLY)]),
            },
            {
                "title": "Monthly review",
                "duration": 60,
                "dtstart": now.replace(day=1, hour=14),
                "recurrences": Recurrence(rrules=[Rule(freq=MONTHLY)]),
            },
            {
                "title": "One-off workshop",
                "duration": 120,
                "dtstart": now.replace(hour=10),
                "recurrences": Recurrence(rdates=[now.replace(hour=10)]),
            },
        ]

        for data in events_data:
            event, created = Event.objects.get_or_create(
                site=site,
                title=data["title"],
                defaults={
                    "duration": data["duration"],
                    "dtstart": data["dtstart"],
                    "recurrences": data["recurrences"],
                },
            )
            action = "Created" if created else "Already exists"
            self.stdout.write(f"  {action} event: {event}")
            EventInCalendar.objects.get_or_create(
                event=event,
                calendar=calendar,
                defaults={"status": EventInCalendar.Status.PUBLISHED},
            )

        self.stdout.write(
            self.style.SUCCESS(
                "\nSample data ready.\n"
                "  Calendar URL: http://localhost:8000/cal/demo/monthly/\n"
                "  Django admin: http://localhost:8000/admin/\n"
            )
        )
