import re
from datetime import datetime

import pytest
from django.urls import reverse
from django.utils import timezone

from htmx_calendar.models import EventCategory
from htmx_calendar.models import EventInCalendar
from tests.core.helpers import event_url
from tests.core.helpers import linked_event

FRAGMENT = {"HTTP_HX_REQUEST": "true"}
GRID_KWARGS = {
    "monthly": {"year": 2026, "month": 3},
    "weekly": {"year": 2026, "week": 11},
    "daily": {"year": 2026, "month": 3, "day": 10},
    "yearly": {"year": 2026},
}


def _url(calendar, mode):
    return reverse(
        f"htmx_calendar:{mode}",
        kwargs={"calendar_slug": calendar.slug, **GRID_KWARGS[mode]},
    )


def _grid(client, calendar, mode, query=""):
    return client.get(_url(calendar, mode) + query, **FRAGMENT).content.decode()


def _march_10(event_factory, calendar, title):
    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime(2026, 3, 10, 10, 0), tz)  # noqa: DTZ001
    return linked_event(event_factory, calendar, title=title, dtstart=start)


@pytest.fixture
def concert(calendar):
    return EventCategory.objects.create(calendar=calendar, name="Concert", colour="#ff0000")


@pytest.fixture
def show(calendar, concert, event_factory):
    event = _march_10(event_factory, calendar, "Show")
    EventInCalendar.objects.get(calendar=calendar, event=event).categories.add(concert)
    return event


@pytest.mark.django_db
@pytest.mark.parametrize("mode", ["monthly", "weekly", "daily"])
def test_event_elements_carry_labels_and_colour(client, calendar, show, mode):
    body = _grid(client, calendar, mode)

    assert 'data-cal-labels="category:concert"' in body
    assert "--cal-event-colour: #ff0000" in body


@pytest.mark.django_db
def test_no_legend_without_labels(client, calendar):
    assert "data-cal-label-filter" not in _grid(client, calendar, "monthly")


@pytest.mark.django_db
def test_legend_lists_the_labels(client, calendar, show):
    body = _grid(client, calendar, "monthly")

    assert "data-cal-label-filter" in body
    assert 'value="category:concert"' in body
    assert 'data-cal-label="category:concert" style="--cal-event-colour: #ff0000"' in body


@pytest.mark.django_db
def test_legend_checks_the_selected_labels(client, calendar, show):
    body = _grid(client, calendar, "monthly", "?label=category:concert")

    assert 'value="category:concert" checked' in body


@pytest.mark.django_db
def test_legend_refetches_the_grid_it_belongs_to(client, calendar, show):
    body = _grid(client, calendar, "weekly")

    form = re.search(r"<form[^>]*data-cal-label-filter[^>]*>", body).group(0)
    assert f'id="{calendar.slug}-label-filter"' in form
    assert f'hx-get="{_url(calendar, "weekly")}"' in form
    assert f'hx-target="#{calendar.slug}-weekly-grid"' in form
    assert 'hx-trigger="change"' in form
    assert 'hx-sync="this:replace"' in form


@pytest.mark.django_db
@pytest.mark.parametrize("mode", ["monthly", "weekly", "daily", "yearly"])
def test_navigation_keeps_the_selected_labels(client, calendar, show, mode):
    body = _grid(client, calendar, mode)

    root = re.search(r'<div id="[^"]+-grid"[^>]*>', body).group(0)
    assert f'hx-include="#{calendar.slug}-{mode}-grid [data-cal-label-filter]"' in root


@pytest.mark.django_db
@pytest.mark.parametrize("mode", ["monthly", "weekly", "daily", "yearly"])
def test_no_hx_include_without_labels(client, calendar, mode):
    body = _grid(client, calendar, mode)

    root = re.search(r'<div id="[^"]+-grid"[^>]*>', body).group(0)
    assert "hx-include" not in root


@pytest.mark.django_db
def test_legend_checkboxes_have_ids_so_focus_survives_a_swap(client, calendar, show):
    body = _grid(client, calendar, "monthly")

    assert f'id="{calendar.slug}-monthly-label-1-1"' in body


@pytest.mark.django_db
def test_unsafe_colour_is_not_rendered(client, calendar, event_factory, settings):
    settings.CALENDAR_LABEL_PROVIDERS = {"unsafe": "tests.core.labels.UnsafeColourProvider"}
    calendar.label_providers = ["unsafe"]
    calendar.save()
    _march_10(event_factory, calendar, "Alpha")

    body = _grid(client, calendar, "monthly")

    assert 'data-cal-labels="initial:A"' in body
    assert "url(" not in body
    assert "--cal-event-colour" not in body


@pytest.mark.django_db
def test_event_summary_lists_labels(client, calendar, show):
    body = client.get(event_url("event_detail", calendar, show)).content.decode()

    assert 'data-cal-label="category:concert"' in body
    assert "Concert" in body
