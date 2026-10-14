"""Check that this sandbox serves the calendar and a working add-event form."""

from http import HTTPStatus

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.core.management.base import CommandError
from django.test import Client

from htmx_calendar.models import Event

MONTHLY_URL = "/cal/demo/monthly/"
ADD_URL = "/cal/demo/add-event/"
EVENT_TITLE = "Sandbox check"


class Command(BaseCommand):
    help = "Requests the demo calendar and posts an event, with CSRF checks on."

    def handle(self, *args, **options):
        client = Client(enforce_csrf_checks=True, SERVER_NAME="localhost")

        page = client.get(MONTHLY_URL)
        self._expect(page.status_code == HTTPStatus.OK, "monthly page answers 200")
        body = page.content.decode()
        self._expect('id="demo-monthly-grid"' in body, "monthly grid is rendered")
        self._expect("<c-" not in body, "no unrendered component tags")
        self._expect('id="cal-dialog"' in body, "the dialog is in the page")
        self._expect(
            "htmx_calendar/htmx_calendar.css" in body,
            "the package stylesheet is linked",
        )
        self._expect(
            client.get("/jsi18n/").status_code == HTTPStatus.OK,
            "/jsi18n/ is served",
        )

        user, _ = get_user_model().objects.get_or_create(
            username="sandbox-check",
            defaults={"is_staff": True, "is_active": True},
        )
        client.force_login(user)

        form = client.get(ADD_URL)
        self._expect(form.status_code == HTTPStatus.OK, "add-event form answers 200")
        self._expect(
            "csrfmiddlewaretoken" in form.content.decode(),
            "the form carries a CSRF token",
        )

        data = {
            "event_type": "one_off",
            "title": EVENT_TITLE,
            "dtstart": "2026-03-02T10:00",
            "duration": "60",
        }
        refused = client.post(ADD_URL, data)
        self._expect(
            refused.status_code == HTTPStatus.FORBIDDEN,
            "a post without the token is refused",
        )
        token = client.cookies["csrftoken"].value
        accepted = client.post(ADD_URL, {**data, "csrfmiddlewaretoken": token})
        self._expect(
            accepted.status_code == HTTPStatus.NO_CONTENT,
            "a post with the token creates the event",
        )

        Event.objects.filter(title=EVENT_TITLE).delete()
        self.stdout.write(self.style.SUCCESS("Sandbox OK"))

    def _expect(self, condition, label):
        if not condition:
            msg = f"Sandbox check failed: {label}"
            raise CommandError(msg)
        self.stdout.write(f"  ok: {label}")
