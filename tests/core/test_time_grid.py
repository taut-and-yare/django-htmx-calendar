"""The events of the week and day views' time grid."""

import re
from datetime import datetime
from http import HTTPStatus

import pytest
from django.urls import reverse
from django.utils import timezone

from tests.core.helpers import linked_event

DAY = {"year": 2026, "month": 3, "day": 10}
WEEK = {"year": 2026, "week": 11}  # 9 to 15 March 2026


def _grid(client, calendar, mode, date):
    url = reverse(
        f"htmx_calendar:{mode}",
        kwargs={"calendar_slug": calendar.slug, **date},
    )
    response = client.get(url, HTTP_HX_REQUEST="true")
    assert response.status_code == HTTPStatus.OK
    return response.content.decode()


def _blocks(body, title):
    """The event links of the grid whose title is ``title``."""
    return [
        block
        for block in re.findall(r"<a [^>]*event/.*?</a>", body, re.DOTALL)
        if re.search(rf">\s*{title}\s*<", block)
    ]


def _text(html):
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


def _at(day, hour, minute=0):
    return timezone.make_aware(datetime(2026, 3, day, hour, minute))  # noqa: DTZ001


@pytest.mark.django_db
@pytest.mark.parametrize(("mode", "date"), [("daily", DAY), ("weekly", WEEK)])
def test_an_event_shows_its_hours_and_location(  # noqa: PLR0913
    client,
    calendar,
    event_factory,
    mode,
    date,
):
    linked_event(
        event_factory,
        calendar,
        title="Rehearsal",
        dtstart=_at(10, 10),
        duration=90,
        location="Main hall",
    )

    (block,) = _blocks(_grid(client, calendar, mode, date), "Rehearsal")

    assert "10:00 – 11:30" in _text(block)
    assert "Main hall" in _text(block)


@pytest.mark.django_db
def test_an_overnight_event_shows_its_real_hours_on_its_second_day(
    client,
    calendar,
    event_factory,
):
    linked_event(
        event_factory,
        calendar,
        title="Vigil",
        dtstart=_at(10, 23),
        duration=120,
    )

    (block,) = _blocks(_grid(client, calendar, "daily", {**DAY, "day": 11}), "Vigil")

    assert "23:00 – 01:00" in _text(block)


def _all_day_row(body):
    found = re.search(r"<div[^>]*data-cal-allday.*?</ol>", body, re.DOTALL)
    return found.group(0) if found else None


@pytest.mark.django_db
def test_a_multi_day_event_is_a_bar_in_the_week_s_all_day_row(
    client,
    calendar,
    event_factory,
):
    event = linked_event(
        event_factory,
        calendar,
        title="Fair",
        dtstart=_at(10, 9),
        duration=50 * 60,
    )

    body = _grid(client, calendar, "weekly", WEEK)
    row = _all_day_row(body)

    (bar,) = re.findall(r"<li[^>]*>.*?</li>", row, re.DOTALL)
    assert "grid-column: 2 / span 3" in bar
    assert f"/event/{event.pk}/?start=" in bar
    assert "Fair" in _text(bar)
    assert "Fair" not in body.replace(row, "")


@pytest.mark.django_db
def test_the_day_view_puts_a_day_long_event_in_its_all_day_row(
    client,
    calendar,
    event_factory,
):
    linked_event(
        event_factory,
        calendar,
        title="Fair",
        dtstart=_at(9, 9),
        duration=72 * 60,
    )

    body = _grid(client, calendar, "daily", {**DAY, "day": 11})
    row = _all_day_row(body)

    assert "Fair" in _text(row)
    assert "Fair" not in body.replace(row, "")


@pytest.mark.django_db
def test_without_events_of_a_day_or_more_there_is_no_all_day_row(
    client,
    calendar,
    event_factory,
):
    linked_event(
        event_factory,
        calendar,
        title="Vigil",
        dtstart=_at(10, 23),
        duration=120,
    )

    body = _grid(client, calendar, "weekly", WEEK)

    assert _all_day_row(body) is None
    assert len(_blocks(body, "Vigil")) == 2  # noqa: PLR2004  # Tuesday and Wednesday


def _day_columns(body):
    """Whether each day column of the grid is marked unavailable."""
    columns = re.findall(r"<div [^>]*data-cal-day[^>]*>", body)
    return ["data-cal-unavailable" in column for column in columns]


@pytest.mark.django_db
def test_the_week_marks_its_unavailable_day(client, populated_calendar):
    """``populated_calendar`` has an unavailability on Thursday 12 March."""
    body = _grid(client, populated_calendar, "weekly", WEEK)

    assert _day_columns(body) == [False, False, False, True, False, False, False]


@pytest.mark.django_db
@pytest.mark.parametrize(("day", "unavailable"), [(12, True), (11, False)])
def test_the_day_view_marks_an_unavailable_day(
    client,
    populated_calendar,
    day,
    unavailable,
):
    body = _grid(client, populated_calendar, "daily", {**DAY, "day": day})

    assert _day_columns(body) == [unavailable]


@pytest.mark.django_db
def test_an_event_without_a_location_shows_none(client, calendar, event_factory):
    linked_event(event_factory, calendar, title="Rehearsal", dtstart=_at(10, 10))

    (block,) = _blocks(_grid(client, calendar, "daily", DAY), "Rehearsal")

    assert _text(block) == "10:00 – 11:00 Rehearsal"
