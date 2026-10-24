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


@pytest.fixture
def filtering(calendar):
    calendar.label_display = "filter"
    calendar.save()


def _root(body):
    return re.search(r'<div id="[^"]+-grid"[^>]*>', body).group(0)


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
def test_legend_lists_the_labels(client, calendar, show, filtering):
    body = _grid(client, calendar, "monthly")

    assert "data-cal-label-filter" in body
    assert 'value="category:concert"' in body
    assert 'data-cal-label="category:concert" style="--cal-event-colour: #ff0000"' in body


@pytest.mark.django_db
def test_legend_checks_the_selected_labels(client, calendar, show, filtering):
    body = _grid(client, calendar, "monthly", "?label=category:concert")

    assert 'value="category:concert" checked' in body


@pytest.mark.django_db
def test_legend_refetches_the_grid_it_belongs_to(client, calendar, show, filtering):
    body = _grid(client, calendar, "weekly")

    form = re.search(r"<form[^>]*data-cal-label-filter[^>]*>", body).group(0)
    assert f'id="{calendar.slug}-label-filter"' in form
    assert f'hx-get="{_url(calendar, "weekly")}"' in form
    assert f'hx-target="#{calendar.slug}-weekly-grid"' in form
    assert 'hx-trigger="change"' in form
    assert 'hx-sync="this:replace"' in form


@pytest.mark.django_db
@pytest.mark.parametrize("mode", ["monthly", "weekly", "daily", "yearly"])
def test_navigation_keeps_the_selected_labels(client, calendar, show, filtering, mode):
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
def test_legend_checkboxes_have_ids_so_focus_survives_a_swap(
    client,
    calendar,
    show,
    filtering,
):
    body = _grid(client, calendar, "monthly")

    assert f'id="{calendar.slug}-monthly-label-1-1"' in body


@pytest.mark.django_db
@pytest.mark.parametrize("mode", ["monthly", "weekly", "daily", "yearly"])
def test_nothing_above_the_grid_by_default(client, calendar, show, mode):
    body = _grid(client, calendar, mode)

    assert f'id="{calendar.slug}-label-filter"' not in body
    assert "data-cal-label-legend" not in body
    assert 'data-cal-label="category:concert"' not in body
    assert "hx-include" not in _root(body)
    if mode != "yearly":
        assert 'data-cal-labels="category:concert"' in body


@pytest.mark.django_db
@pytest.mark.parametrize("mode", ["monthly", "weekly", "daily", "yearly"])
def test_legend_shows_the_labels_without_checkboxes(client, calendar, show, mode):
    calendar.label_display = "legend"
    calendar.save()

    body = _grid(client, calendar, mode)

    legend = re.search(r"<div data-cal-label-legend[^>]*>", body).group(0)
    assert "data-cal-label-filter" not in legend
    assert ">Category<" in body
    assert 'data-cal-label="category:concert" style="--cal-event-colour: #ff0000"' in body
    assert f'id="{calendar.slug}-label-filter"' not in body
    assert 'type="checkbox"' not in body


@pytest.mark.django_db
def test_legend_groups_are_named_for_screen_readers(client, calendar, show):
    calendar.label_display = "legend"
    calendar.save()

    body = _grid(client, calendar, "weekly")

    heading = f"{calendar.slug}-weekly-legend-group-1"
    group = re.search(r"<div data-cal-label-group[^>]*>", body).group(0)
    assert 'role="group"' in group
    assert f'aria-labelledby="{heading}"' in group
    assert re.search(rf'<span id="{heading}"[^>]*>Category</span>', body)


@pytest.mark.django_db
def test_legend_without_labels_renders_nothing(client, calendar):
    calendar.label_display = "legend"
    calendar.save()

    body = _grid(client, calendar, "monthly")

    assert "data-cal-label-legend" not in body
    assert "hx-include" not in _root(body)


@pytest.mark.django_db
@pytest.mark.parametrize("display", ["none", "legend"])
def test_label_in_the_request_only_narrows_with_the_filter(
    client,
    calendar,
    show,
    event_factory,
    display,
):
    calendar.label_display = display
    calendar.save()
    _march_10(event_factory, calendar, "Plain")

    response = client.get(_url(calendar, "monthly") + "?label=category:concert", **FRAGMENT)
    body = response.content.decode()

    assert "Show" in body
    assert "Plain" in body
    assert response.context["cal_selected_labels"] == set()


@pytest.mark.django_db
@pytest.mark.parametrize("display", ["none", "legend", "filter"])
def test_grid_queries_do_not_grow_with_events_for_each_display(
    client,
    calendar,
    concert,
    event_factory,
    django_assert_max_num_queries,
    display,
):
    calendar.label_display = display
    calendar.save()

    def add(title):
        event = _march_10(event_factory, calendar, title)
        EventInCalendar.objects.get(calendar=calendar, event=event).categories.add(concert)

    add("One")
    add("Two")
    _grid(client, calendar, "monthly")  # warm the Site cache, which the first request fills
    with django_assert_max_num_queries(100) as few:
        _grid(client, calendar, "monthly")
    for title in ("Three", "Four", "Five", "Six"):
        add(title)

    with django_assert_max_num_queries(100) as many:
        _grid(client, calendar, "monthly")

    assert len(many.captured_queries) == len(few.captured_queries)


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
