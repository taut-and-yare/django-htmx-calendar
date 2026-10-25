"""The month grid's day cells: opening the day view, the dot, unavailability.

``populated_calendar`` holds three events on 10 March 2026 and an
unavailability on 12 March.
"""

import re
from http import HTTPStatus

import pytest
from django.urls import reverse

YEAR = 2026
MONTH = 3
BUSY_DAY = 10
UNAVAILABLE_DAY = 12
QUIET_DAY = 11
WEEK_OF_THE_UNAVAILABILITY = 11


def _grid(client, calendar, mode, **date):
    url = reverse(
        f"htmx_calendar:{mode}",
        kwargs={"calendar_slug": calendar.slug, "year": YEAR, **date},
    )
    response = client.get(url, HTTP_HX_REQUEST="true")
    assert response.status_code == HTTPStatus.OK
    return response.content.decode()


def _month(client, calendar):
    return _grid(client, calendar, "monthly", month=MONTH)


def _day_url(calendar, day):
    date = {"year": YEAR, "month": MONTH, "day": day}
    return reverse(
        "htmx_calendar:daily",
        kwargs={"calendar_slug": calendar.slug, **date},
    )


def _iso(day):
    return f"{YEAR}-{MONTH:02}-{day:02}"


def _phone_cell(body, day):
    """The whole phone cell (a button) of ``day``."""
    pattern = rf'<button[^>]*>\s*<time datetime="{_iso(day)}".*?</button>'
    return re.search(pattern, body, re.DOTALL).group(0)


def _desktop_cell_tag(body, day):
    """The opening tag of the desktop cell of ``day``."""
    pattern = rf'(<div[^>]*data-cal-day[^>]*>)\s*<time datetime="{_iso(day)}"'
    return re.search(pattern, body).group(1)


@pytest.mark.django_db
def test_a_day_opens_the_day_view(client, populated_calendar):
    body = _month(client, populated_calendar)

    day_url = _day_url(populated_calendar, BUSY_DAY)
    assert f'hx-get="{day_url}"' in _phone_cell(body, BUSY_DAY)
    desktop = _desktop_cell_tag(body, BUSY_DAY)
    assert f'hx-get="{day_url}"' in desktop
    assert 'role="button"' in desktop


@pytest.mark.django_db
def test_without_a_day_view_a_day_does_not_lead_to_one(client, populated_calendar):
    """A phone's day opens the day's events instead (see test_day_events)."""
    populated_calendar.views = ["monthly", "weekly"]
    populated_calendar.save()

    body = _month(client, populated_calendar)

    assert _day_url(populated_calendar, BUSY_DAY) not in body
    assert 'role="button"' not in _desktop_cell_tag(body, BUSY_DAY)


@pytest.mark.django_db
def test_a_phone_cell_dots_a_day_with_events(client, populated_calendar):
    body = _month(client, populated_calendar)

    assert "data-cal-day-dot" in _phone_cell(body, BUSY_DAY)
    assert "data-cal-day-dot" not in _phone_cell(body, QUIET_DAY)


@pytest.mark.django_db
def test_a_day_with_an_unavailability_is_marked(client, populated_calendar):
    body = _month(client, populated_calendar)

    assert "data-cal-unavailable" in _phone_cell(body, UNAVAILABLE_DAY)
    assert "data-cal-unavailable" in _desktop_cell_tag(body, UNAVAILABLE_DAY)
    assert "data-cal-unavailable" not in _phone_cell(body, BUSY_DAY)
    assert "data-cal-unavailable" not in _desktop_cell_tag(body, BUSY_DAY)


@pytest.mark.django_db
def test_an_unavailable_event_is_marked_in_the_month(client, populated_calendar):
    body = _month(client, populated_calendar)

    assert len(re.findall(r"<li[^>]*data-cal-unavailable", body)) == 1


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("mode", "date"),
    [
        ("weekly", {"week": WEEK_OF_THE_UNAVAILABILITY}),
        ("daily", {"month": MONTH, "day": UNAVAILABLE_DAY}),
    ],
)
def test_an_unavailable_event_is_marked_in_the_time_grids(
    client,
    populated_calendar,
    mode,
    date,
):
    assert "data-cal-unavailable" in _grid(client, populated_calendar, mode, **date)


@pytest.mark.django_db
def test_an_event_link_does_not_also_open_the_day(client, populated_calendar):
    body = _month(client, populated_calendar)

    links = re.findall(r'<a href="#"[^>]*event/[^>]*>', body)
    assert links
    assert all("event.stopPropagation()" in link for link in links)
