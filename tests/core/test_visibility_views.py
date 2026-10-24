from datetime import datetime
from http import HTTPStatus

import pytest
from django.contrib.auth.models import AnonymousUser
from django.http import Http404
from django.template import Context
from django.template import Template
from django.urls import reverse
from django.utils import timezone

from htmx_calendar.models import Calendar
from htmx_calendar.models import Event
from htmx_calendar.models import EventCategory
from htmx_calendar.models import EventInCalendar
from htmx_calendar.permissions import visible_membership_or_404
from htmx_calendar.services import get_monthly_context
from tests.core.helpers import event_url
from tests.core.helpers import linked_event

FRAGMENT = {"HTTP_HX_REQUEST": "true"}
GRID_KWARGS = {
    "monthly": {"year": 2026, "month": 3},
    "weekly": {"year": 2026, "week": 11},
    "daily": {"year": 2026, "month": 3, "day": 10},
}


def _march_10(event_factory, calendar, title, hour, **kwargs):
    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime(2026, 3, 10, hour, 0), tz)  # noqa: DTZ001
    return linked_event(event_factory, calendar, title=title, dtstart=start, **kwargs)


def _grid(client, calendar, mode="monthly", query=""):
    url = reverse(
        f"htmx_calendar:{mode}",
        kwargs={"calendar_slug": calendar.slug, **GRID_KWARGS[mode]},
    )
    return client.get(url + query, **FRAGMENT)


def _legend_keys(response):
    return [
        label.key
        for _group, labels in response.context["cal_label_groups"]
        for label in labels
    ]


@pytest.fixture
def day(calendar, event_factory):
    """10 March 2026: Outing 9:00, Board meeting 10:00 (logged-in users), Walk 11:00."""
    _march_10(event_factory, calendar, "Outing", 9)
    _march_10(
        event_factory,
        calendar,
        "Board meeting",
        10,
        audience=Event.Audience.AUTHENTICATED,
    )
    _march_10(event_factory, calendar, "Walk", 11)
    return calendar


@pytest.fixture
def categorised(calendar, event_factory):
    """Outing (Nature) for everyone, Board meeting (Board) for logged-in users;
    the category Unused is on no event."""
    nature = EventCategory.objects.create(calendar=calendar, name="Nature")
    board = EventCategory.objects.create(calendar=calendar, name="Board")
    EventCategory.objects.create(calendar=calendar, name="Unused")
    outing = _march_10(event_factory, calendar, "Outing", 9)
    meeting = _march_10(
        event_factory,
        calendar,
        "Board meeting",
        10,
        audience=Event.Audience.AUTHENTICATED,
    )
    EventInCalendar.objects.get(calendar=calendar, event=outing).categories.add(nature)
    EventInCalendar.objects.get(calendar=calendar, event=meeting).categories.add(board)
    calendar.label_display = "filter"
    calendar.save()
    return calendar


@pytest.mark.django_db
def test_month_hides_restricted_events_and_their_count(client, day):
    body = _grid(client, day).content.decode()

    assert "Board meeting" not in body
    assert "Walk" in body
    assert "+1 more" not in body


@pytest.mark.django_db
def test_logged_in_users_see_it_and_the_count_includes_it(client, day, regular_user):
    client.force_login(regular_user)

    body = _grid(client, day).content.decode()

    assert "Board meeting" in body
    assert "+1 more" in body


@pytest.mark.django_db
@pytest.mark.parametrize("mode", ["weekly", "daily"])
def test_week_and_day_hide_restricted_events(client, day, mode):
    body = _grid(client, day, mode).content.decode()

    assert "Board meeting" not in body
    assert "Outing" in body


@pytest.mark.django_db
@pytest.mark.parametrize("name", ["event_detail", "edit_event"])
def test_restricted_event_urls_answer_404(client, calendar, event_factory, name):
    event = _march_10(
        event_factory,
        calendar,
        "Board meeting",
        10,
        audience=Event.Audience.AUTHENTICATED,
    )

    response = client.get(event_url(name, calendar, event))

    assert response.status_code == HTTPStatus.NOT_FOUND


@pytest.mark.django_db
def test_the_audience_may_open_the_summary(client, calendar, event_factory, regular_user):
    event = _march_10(
        event_factory,
        calendar,
        "Board meeting",
        10,
        audience=Event.Audience.AUTHENTICATED,
    )
    client.force_login(regular_user)

    response = client.get(event_url("event_detail", calendar, event))

    assert response.status_code == HTTPStatus.OK


@pytest.mark.django_db
def test_embedded_calendar_hides_restricted_events(rf, calendar, event_factory):
    linked_event(event_factory, calendar, title="Outing")
    linked_event(
        event_factory,
        calendar,
        title="Board meeting",
        audience=Event.Audience.AUTHENTICATED,
    )
    request = rf.get("/")
    request.user = AnonymousUser()
    request.site = calendar.site

    html = Template("{% load cal_tags %}{% render_calendar calendar %}").render(
        Context({"request": request, "calendar": calendar}),
    )

    assert "Outing" in html
    assert "Board meeting" not in html


@pytest.mark.django_db
def test_an_event_follows_each_of_its_calendars(
    client,
    calendar,
    site,
    event_factory,
    settings,
):
    settings.CALENDAR_POLICY = "tests.core.policies.PrivateSlugPolicy"
    private = Calendar.objects.create(site=site, name="Members", slug="private-members")
    outing = _march_10(event_factory, calendar, "Outing", 9)
    EventInCalendar.objects.create(
        event=outing,
        calendar=private,
        status=EventInCalendar.Status.PUBLISHED,
    )

    public_body = _grid(client, calendar).content.decode()
    private_response = _grid(client, private)

    assert "Outing" in public_body
    assert private_response.status_code == HTTPStatus.NO_CONTENT
    assert "Outing" not in private_response.content.decode()


@pytest.mark.django_db
def test_legend_lists_only_labels_of_visible_events(client, categorised):
    assert _legend_keys(_grid(client, categorised)) == ["category:nature"]


@pytest.mark.django_db
def test_legend_for_the_audience(client, categorised, regular_user):
    client.force_login(regular_user)

    keys = _legend_keys(_grid(client, categorised))

    assert keys == ["category:board", "category:nature"]


@pytest.mark.django_db
def test_legend_is_the_same_in_every_period(client, categorised):
    url = reverse(
        "htmx_calendar:monthly",
        kwargs={"calendar_slug": categorised.slug, "year": 2026, "month": 4},
    )

    assert _legend_keys(client.get(url, **FRAGMENT)) == ["category:nature"]


@pytest.mark.django_db
def test_a_selected_hidden_label_is_dropped(client, categorised):
    response = _grid(client, categorised, query="?label=category:board")

    assert response.context["cal_selected_labels"] == set()
    assert "Outing" in response.content.decode()


@pytest.mark.django_db
def test_builders_without_memberships_show_published_events_without_an_audience(
    day,
    event_factory,
):
    _march_10(event_factory, day, "Draft", 12, status=EventInCalendar.Status.PENDING)

    ctx = get_monthly_context(day, year=2026, month=3)

    titles = sorted(e.title for d in ctx["days"] for e in d.get("events", []))
    assert titles == ["Outing", "Walk"]


@pytest.mark.django_db
def test_a_host_policy_decides_what_grids_and_summaries_show(client, day, settings):
    settings.CALENDAR_POLICY = "tests.core.policies.HideAllPolicy"
    outing = Event.objects.get(title="Outing")

    body = _grid(client, day).content.decode()
    summary = client.get(event_url("event_detail", day, outing))

    assert "Outing" not in body
    assert summary.status_code == HTTPStatus.NOT_FOUND


@pytest.mark.django_db
def test_grid_queries_do_not_grow_with_events(
    client,
    calendar,
    event_factory,
    django_assert_max_num_queries,
):
    for hour in (9, 10):
        _march_10(event_factory, calendar, f"E{hour}", hour)
    _grid(client, calendar)  # warm the Site cache, which the first request fills
    with django_assert_max_num_queries(100) as few:
        _grid(client, calendar)
    for hour in (11, 12, 13, 14):
        _march_10(event_factory, calendar, f"E{hour}", hour)

    with django_assert_max_num_queries(100) as many:
        _grid(client, calendar)

    assert len(many.captured_queries) == len(few.captured_queries)


@pytest.mark.django_db
def test_a_provider_that_iterates_event_ids_renders(
    client,
    calendar,
    event_factory,
    settings,
):
    settings.CALENDAR_LABEL_PROVIDERS = {"iterating": "tests.core.labels.IteratingProvider"}
    calendar.label_providers = ["iterating"]
    calendar.label_display = "legend"
    calendar.save()
    _march_10(event_factory, calendar, "Alpha", 9)

    response = _grid(client, calendar)

    assert response.status_code == HTTPStatus.OK
    assert _legend_keys(response) == ["initial:A"]


@pytest.mark.django_db
def test_deleting_a_hidden_event_answers_404(client, calendar, event_factory):
    event = _march_10(
        event_factory,
        calendar,
        "Board meeting",
        10,
        audience=Event.Audience.AUTHENTICATED,
    )

    response = client.post(event_url("delete_event", calendar, event))

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert Event.objects.filter(pk=event.pk).exists()


def _request(rf, calendar, user):
    request = rf.get("/")
    request.user = user
    request.site = calendar.site
    return request


@pytest.mark.django_db
def test_a_visible_event_is_found_in_one_query(
    rf,
    calendar,
    event_factory,
    regular_user,
    django_assert_num_queries,
):
    event = linked_event(
        event_factory,
        calendar,
        title="Talk",
        audience=Event.Audience.AUTHENTICATED,
    )
    request = _request(rf, calendar, regular_user)

    with django_assert_num_queries(1):
        membership = visible_membership_or_404(request, calendar, event.pk)
        title = membership.event.title

    assert title == "Talk"


@pytest.mark.django_db
def test_hidden_and_missing_events_both_answer_404_in_one_query(
    rf,
    calendar,
    event_factory,
    django_assert_num_queries,
):
    event = linked_event(
        event_factory,
        calendar,
        title="Talk",
        audience=Event.Audience.AUTHENTICATED,
    )
    request = _request(rf, calendar, AnonymousUser())

    for event_pk in (event.pk, event.pk + 1000):
        with django_assert_num_queries(1), pytest.raises(Http404):
            visible_membership_or_404(request, calendar, event_pk)
