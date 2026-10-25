"""The hours the week and day views show: all of them unless the options say not."""

import re
from datetime import datetime
from http import HTTPStatus

import pytest
from django.urls import reverse
from django.utils import timezone

from htmx_calendar.models import EventInCalendar
from htmx_calendar.services import get_daily_context
from htmx_calendar.services import get_weekly_context

DAY = {"year": 2026, "month": 3, "day": 10}
WEEK = {"year": 2026, "week": 11}  # 9 to 15 March 2026
EVERY_HOUR = [f"{hour:02}:00" for hour in range(24)]


@pytest.fixture
def early_swim(calendar, event_factory):
    """A published 06:30 event on 10 March 2026."""
    start = timezone.make_aware(datetime(2026, 3, 10, 6, 30))  # noqa: DTZ001
    event = event_factory(site=calendar.site, title="Early swim", dtstart=start)
    EventInCalendar.objects.create(
        event=event,
        calendar=calendar,
        status=EventInCalendar.Status.PUBLISHED,
    )
    return event


def _grid(client, calendar, mode, date):
    url = reverse(
        f"htmx_calendar:{mode}",
        kwargs={"calendar_slug": calendar.slug, **date},
    )
    response = client.get(url, HTTP_HX_REQUEST="true")
    assert response.status_code == HTTPStatus.OK
    return response.content.decode()


def _hour_labels(body):
    return re.findall(r">\s*(\d\d:00)\s*<", body)


@pytest.mark.django_db
@pytest.mark.usefixtures("early_swim")
@pytest.mark.parametrize(("mode", "date"), [("daily", DAY), ("weekly", WEEK)])
def test_every_hour_is_shown_by_default(client, calendar, mode, date):
    body = _grid(client, calendar, mode, date)

    assert _hour_labels(body) == EVERY_HOUR
    assert "Early swim" in body


@pytest.mark.django_db
@pytest.mark.usefixtures("early_swim")
@pytest.mark.parametrize(("mode", "date"), [("daily", DAY), ("weekly", WEEK)])
def test_a_calendar_shows_only_its_hours(client, calendar, mode, date):
    calendar.visible_start_hour = 8
    calendar.visible_end_hour = 20
    calendar.save()

    body = _grid(client, calendar, mode, date)

    assert _hour_labels(body) == EVERY_HOUR[8:20]
    assert "Early swim" not in body


@pytest.mark.django_db
def test_the_project_default_sets_the_hours(client, calendar, settings):
    settings.CALENDAR_DEFAULTS = {"visible_start_hour": 8}

    body = _grid(client, calendar, "weekly", WEEK)

    assert _hour_labels(body) == EVERY_HOUR[8:]


@pytest.mark.django_db
def test_an_event_that_starts_before_the_hours_shows_from_the_first_hour(
    client,
    calendar,
    event_factory,
):
    calendar.visible_start_hour = 8
    calendar.save()
    start = timezone.make_aware(datetime(2026, 3, 10, 7, 0))  # noqa: DTZ001
    event = event_factory(
        site=calendar.site,
        title="Breakfast talk",
        dtstart=start,
        duration=120,
    )
    EventInCalendar.objects.create(
        event=event,
        calendar=calendar,
        status=EventInCalendar.Status.PUBLISHED,
    )

    body = _grid(client, calendar, "daily", DAY)

    assert "Breakfast talk" in body


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("build", "date"),
    [(get_daily_context, DAY), (get_weekly_context, WEEK)],
)
def test_the_context_builders_use_the_calendar_hours(calendar, build, date):
    calendar.visible_start_hour = 8
    calendar.visible_end_hour = 20

    ctx = build(calendar, **date)

    assert [label for label in ctx["timegrid_slot_labels"] if label] == EVERY_HOUR[8:20]
