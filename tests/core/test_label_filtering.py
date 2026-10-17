from datetime import date
from datetime import datetime

import pytest
from django.urls import reverse
from django.utils import timezone

from htmx_calendar.labels import Label
from htmx_calendar.models import EventCategory
from htmx_calendar.models import EventInCalendar
from htmx_calendar.services import bounds_from_day_range
from htmx_calendar.services import occurrences_for_calendar_between
from tests.core.helpers import linked_event

FRAGMENT = {"HTTP_HX_REQUEST": "true"}
INITIALS = {"initials": "tests.core.labels.InitialProvider"}


def _event(event_factory, calendar, title, hour, *categories):
    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime(2026, 3, 10, hour, 0), tz)  # noqa: DTZ001
    event = linked_event(event_factory, calendar, title=title, dtstart=start)
    EventInCalendar.objects.get(calendar=calendar, event=event).categories.add(*categories)
    return event


def _occurrences(calendar, label_keys=None):
    start, end = bounds_from_day_range(date(2026, 3, 10), date(2026, 3, 11))
    return occurrences_for_calendar_between(
        calendar,
        start,
        end,
        include_statuses={EventInCalendar.Status.PUBLISHED},
        label_keys=label_keys,
    )


def _titles(calendar, label_keys=None):
    return [occurrence.title for occurrence in _occurrences(calendar, label_keys)]


def _monthly(calendar, query=""):
    url = reverse(
        "htmx_calendar:monthly",
        kwargs={"calendar_slug": calendar.slug, "year": 2026, "month": 3},
    )
    return url + query


@pytest.fixture
def concert(calendar):
    return EventCategory.objects.create(calendar=calendar, name="Concert", colour="#ff0000")


@pytest.fixture
def talk(calendar):
    return EventCategory.objects.create(calendar=calendar, name="Talk")


@pytest.fixture
def day(calendar, concert, talk, event_factory, settings):
    """10 March 2026: Alpha (concert), Apple (talk), Beta (concert)."""
    settings.CALENDAR_LABEL_PROVIDERS = INITIALS
    calendar.label_providers = ["categories", "initials"]
    calendar.save()
    _event(event_factory, calendar, "Alpha", 9, concert)
    _event(event_factory, calendar, "Apple", 11, talk)
    _event(event_factory, calendar, "Beta", 14, concert)
    return calendar


@pytest.mark.django_db
def test_occurrences_carry_their_labels(day):
    alpha = _occurrences(day)[0]

    assert alpha.labels == (
        Label("category:concert", "Concert", "#ff0000", "Category"),
        Label("initial:A", "A", "#00aa00", "Initial"),
    )
    assert alpha.label_keys == "category:concert initial:A"
    assert alpha.colour == "#ff0000"


@pytest.mark.django_db
def test_occurrence_colour_skips_uncoloured_labels(day):
    apple = _occurrences(day)[1]

    assert apple.colour == "#00aa00"


@pytest.mark.django_db
def test_no_keys_no_filter(day):
    assert _titles(day) == ["Alpha", "Apple", "Beta"]


@pytest.mark.django_db
def test_keys_in_one_group_combine_with_or(day):
    keys = ["category:concert", "category:talk"]

    assert _titles(day, keys) == ["Alpha", "Apple", "Beta"]


@pytest.mark.django_db
def test_keys_across_groups_combine_with_and(day):
    assert _titles(day, ["category:concert", "initial:B"]) == ["Beta"]


@pytest.mark.django_db
def test_unknown_keys_do_not_filter(day):
    assert _titles(day, ["category:nope"]) == ["Alpha", "Apple", "Beta"]


@pytest.mark.django_db
@pytest.mark.parametrize("keys", [[], ["category:concert"]])
def test_label_queries_do_not_grow_with_events(
    day,
    concert,
    talk,
    event_factory,
    django_assert_max_num_queries,
    keys,
):
    with django_assert_max_num_queries(50) as few:
        _titles(day, keys)
    _event(event_factory, day, "Bravo", 15, concert)
    _event(event_factory, day, "Cello", 16, talk)
    _event(event_factory, day, "Delta", 17, concert)

    with django_assert_max_num_queries(50) as many:
        _titles(day, keys)

    assert len(many.captured_queries) == len(few.captured_queries)


@pytest.mark.django_db
def test_monthly_fragment_filters_by_label(client, day):
    body = client.get(_monthly(day, "?label=category:talk"), **FRAGMENT).content.decode()

    assert "Apple" in body
    assert "Alpha" not in body
    assert "Beta" not in body


@pytest.mark.django_db
def test_weekly_fragment_filters_by_label(client, day):
    url = reverse(
        "htmx_calendar:weekly",
        kwargs={"calendar_slug": day.slug, "year": 2026, "week": 11},
    )

    body = client.get(url + "?label=initial:B", **FRAGMENT).content.decode()

    assert "Beta" in body
    assert "Alpha" not in body


@pytest.mark.django_db
def test_context_lists_label_groups_and_selection(client, day):
    query = "?label=category:talk&label=bogus"

    response = client.get(_monthly(day, query), **FRAGMENT)

    groups = [
        (group, [label.key for label in labels])
        for group, labels in response.context["cal_label_groups"]
    ]
    assert groups == [
        ("Category", ["category:concert", "category:talk"]),
        ("Initial", ["initial:A", "initial:B"]),
    ]
    assert response.context["cal_selected_labels"] == {"category:talk"}
    assert response.context["cal_grid_url"] == _monthly(day)
