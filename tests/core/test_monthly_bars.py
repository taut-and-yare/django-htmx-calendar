"""Events of a day or more in the month grid: one bar per week row.

The March 2026 grid runs from Monday 23 February to Sunday 5 April, six
week rows; 9 to 15 March is the third.
"""

import re
from datetime import datetime
from http import HTTPStatus

import pytest
from django.urls import reverse
from django.utils import timezone

from tests.core.helpers import linked_event


def _month(client, calendar):
    url = reverse(
        "htmx_calendar:monthly",
        kwargs={"calendar_slug": calendar.slug, "year": 2026, "month": 3},
    )
    response = client.get(url, HTTP_HX_REQUEST="true")
    assert response.status_code == HTTPStatus.OK
    return response.content.decode()


def _at(day, hour):
    return timezone.make_aware(datetime(2026, 3, day, hour, 0))  # noqa: DTZ001


def _add(event_factory, calendar, title, day, hour, hours):
    linked_event(
        event_factory,
        calendar,
        title=title,
        dtstart=_at(day, hour),
        duration=hours * 60,
    )


def _bars_of_week(body, row):
    """The bars of the ``row``-th week row (1-based), as their <li>."""
    starts = [m.start() for m in re.finditer(r"<div[^>]*data-cal-week[^>]*>", body)]
    assert len(starts) == 6  # noqa: PLR2004
    ends = [*starts[1:], len(body)]
    week = body[starts[row - 1] : ends[row - 1]]
    overlay = re.search(r"<ol[^>]*data-cal-bars.*?</ol>", week, re.DOTALL)
    return re.findall(r"<li.*?</li>", overlay.group(0), re.DOTALL) if overlay else []


def _desktop_cell(body, iso):
    """The desktop cell of ``iso``: from its <time> to the next day's cell."""
    times = [m.start() for m in re.finditer(rf'<time datetime="{iso}"', body)]
    start = times[1]  # the first one is the phone button's
    end = body.find("data-cal-day", start)
    return body[start:end]


@pytest.mark.django_db
def test_a_multi_day_event_is_a_bar_in_each_week_row_it_crosses(
    client,
    calendar,
    event_factory,
):
    # Friday 13 March 09:00 to Tuesday 17 March 09:00.
    _add(event_factory, calendar, "Fair", 13, 9, 96)

    body = _month(client, calendar)

    (friday_to_sunday,) = _bars_of_week(body, 3)
    (monday_to_tuesday,) = _bars_of_week(body, 4)
    assert "grid-column: 5 / span 3" in friday_to_sunday
    assert "grid-column: 1 / span 2" in monday_to_tuesday
    assert "rounded-l-md" in friday_to_sunday
    assert "rounded-r-md" not in friday_to_sunday
    # The two bars, and no line in the days' lists.
    assert len(re.findall(r">\s*Fair\s*<", body)) == 2  # noqa: PLR2004


@pytest.mark.django_db
def test_the_days_of_a_row_with_bars_list_their_events_below_them(
    client,
    calendar,
    event_factory,
):
    _add(event_factory, calendar, "Fair", 13, 9, 96)

    body = _month(client, calendar)

    assert "margin-top: calc(1 * 1.5rem + 0.5rem)" in _desktop_cell(body, "2026-03-11")
    assert "margin-top" not in _desktop_cell(body, "2026-03-04")


@pytest.mark.django_db
def test_a_bar_takes_a_line_of_its_days(client, calendar, event_factory):
    """A day shows two lines; under one bar, one event and "+1 more"."""
    _add(event_factory, calendar, "Fair", 13, 9, 96)
    _add(event_factory, calendar, "Talk", 14, 10, 1)
    _add(event_factory, calendar, "Dinner", 14, 19, 2)

    cell = _desktop_cell(_month(client, calendar), "2026-03-14")

    assert not re.search(r">\s*Fair\s*<", cell)
    assert re.search(r">\s*Talk\s*<", cell)
    assert not re.search(r">\s*Dinner\s*<", cell)
    assert "+1 more" in cell


@pytest.mark.django_db
def test_bars_beyond_two_lanes_count_under_more(client, calendar, event_factory):
    for title in ("Fair", "Camp", "Retreat"):
        _add(event_factory, calendar, title, 10, 9, 48)

    body = _month(client, calendar)

    assert len(_bars_of_week(body, 3)) == 2  # noqa: PLR2004
    assert "+1 more" in _desktop_cell(body, "2026-03-11")


@pytest.mark.django_db
def test_a_day_under_a_bar_still_has_its_phone_dot(client, calendar, event_factory):
    _add(event_factory, calendar, "Fair", 13, 9, 96)

    body = _month(client, calendar)
    phone_cell = re.search(
        r'<button[^>]*>\s*<time datetime="2026-03-14".*?</button>',
        body,
        re.DOTALL,
    ).group(0)

    assert "data-cal-day-dot" in phone_cell
