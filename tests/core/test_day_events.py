"""A day's events in the modal, for a calendar without a day view.

``populated_calendar`` holds Alpha (09:00), Beta (11:00) and Gamma (14:00) on
10 March 2026, and a weekly series on Tuesdays at 10:00 from 3 March.
"""

import re
from datetime import datetime
from http import HTTPStatus

import pytest
from django.urls import reverse
from django.utils import timezone

from htmx_calendar.models import EventInCalendar
from tests.core.helpers import linked_event


def _month_only(calendar):
    calendar.views = ["monthly"]
    calendar.save()


def _month(client, calendar):
    url = reverse(
        "htmx_calendar:monthly",
        kwargs={"calendar_slug": calendar.slug, "year": 2026, "month": 3},
    )
    response = client.get(url, HTTP_HX_REQUEST="true")
    assert response.status_code == HTTPStatus.OK
    return response.content.decode()


def _day_events_url(calendar, day):
    return reverse(
        "htmx_calendar:day_events",
        kwargs={"calendar_slug": calendar.slug, "year": 2026, "month": 3, "day": day},
    )


def _day_events(client, calendar, day):
    response = client.get(_day_events_url(calendar, day), HTTP_HX_REQUEST="true")
    assert response.status_code == HTTPStatus.OK
    return response.content.decode()


def _more_line(body):
    pattern = r"<(?:p|button)[^>]*>\s*\+\d+ more\s*</(?:p|button)>"
    return re.search(pattern, body).group(0)


def _phone_cell(body, day):
    pattern = rf'<button[^>]*>\s*<time datetime="2026-03-{day:02}".*?</button>'
    return re.search(pattern, body, re.DOTALL).group(0)


def _items(body):
    """Each listed event's text, in order."""
    items = re.findall(r"<li[^>]*>.*?</li>", body, re.DOTALL)
    return [" ".join(re.sub(r"<[^>]+>", " ", item).split()) for item in items]


@pytest.mark.django_db
def test_without_a_day_view_more_opens_the_day_s_events(client, populated_calendar):
    _month_only(populated_calendar)

    more = _more_line(_month(client, populated_calendar))

    assert f'hx-get="{_day_events_url(populated_calendar, 10)}"' in more
    assert 'hx-target="#dialog"' in more


@pytest.mark.django_db
def test_with_a_day_view_more_leaves_the_click_to_its_day(client, populated_calendar):
    assert "hx-get" not in _more_line(_month(client, populated_calendar))


@pytest.mark.django_db
def test_without_a_day_view_a_phone_day_opens_its_events(client, populated_calendar):
    _month_only(populated_calendar)

    body = _month(client, populated_calendar)

    url = _day_events_url(populated_calendar, 10)
    assert f'hx-get="{url}"' in _phone_cell(body, 10)
    assert "hx-get" not in _phone_cell(body, 11)


@pytest.mark.django_db
def test_the_list_holds_every_event_of_the_day_in_order(client, populated_calendar):
    _month_only(populated_calendar)

    body = _day_events(client, populated_calendar, 10)

    assert _items(body) == [
        "09:00 – 10:00 Alpha",
        "10:00 – 11:00 Weekly",
        "11:00 – 12:00 Beta",
        "14:00 – 15:00 Gamma",
    ]
    assert "Tuesday 10 March 2026" in body
    assert body.count("/event/") == 4  # noqa: PLR2004  # each opens its summary


@pytest.mark.django_db
def test_the_list_gives_the_dates_of_an_event_of_a_day_or_more(
    client,
    calendar,
    event_factory,
):
    start = timezone.make_aware(datetime(2026, 3, 13, 9, 0))  # noqa: DTZ001
    linked_event(event_factory, calendar, title="Fair", dtstart=start, duration=96 * 60)

    assert _items(_day_events(client, calendar, 14)) == ["13 – 17 March 2026 Fair"]


@pytest.mark.django_db
def test_a_day_that_does_not_exist_answers_404(client, calendar):
    url = reverse(
        "htmx_calendar:day_events",
        kwargs={"calendar_slug": calendar.slug, "year": 2026, "month": 2, "day": 30},
    )

    assert client.get(url).status_code == HTTPStatus.NOT_FOUND


@pytest.mark.django_db
def test_the_list_leaves_out_what_the_visitor_may_not_see(
    client,
    calendar,
    event_factory,
):
    start = timezone.make_aware(datetime(2026, 3, 10, 9, 0))  # noqa: DTZ001
    linked_event(
        event_factory,
        calendar,
        title="Draft",
        dtstart=start,
        status=EventInCalendar.Status.PENDING,
    )

    assert "Draft" not in _day_events(client, calendar, 10)
