from datetime import datetime
from http import HTTPStatus

import pytest
from django.contrib.auth.models import Permission
from django.urls import reverse
from django.utils import timezone

from htmx_calendar.models import Event
from htmx_calendar.models import EventInCalendar
from htmx_calendar.permissions import ACTION_DELETE_EVENT
from htmx_calendar.permissions import ACTION_EDIT_EVENT
from tests.core.helpers import event_url
from tests.core.helpers import linked_event
from tests.core.helpers import one_off_data
from tests.core.helpers import post_add_event
from tests.core.policies import RecordingPolicy

PRIVATE = "tests.core.policies.PrivatePolicy"
NOBODY = "tests.core.policies.NobodyPolicy"
GRANT_ALL = "tests.core.policies.GrantAllPolicy"
RECORDING = "tests.core.policies.RecordingPolicy"
GRID_VIEWS = ["monthly", "weekly", "daily", "yearly"]


def _grid_url(calendar, mode):
    return reverse(f"htmx_calendar:{mode}", kwargs={"calendar_slug": calendar.slug})


def _march_10(hour):
    tz = timezone.get_current_timezone()
    return timezone.make_aware(datetime(2026, 3, 10, hour, 0), tz)  # noqa: DTZ001


def _march_fragment(client, calendar):
    url = reverse(
        "htmx_calendar:monthly",
        kwargs={"calendar_slug": calendar.slug, "year": 2026, "month": 3},
    )
    return client.get(url, HTTP_HX_REQUEST="true").content.decode()


@pytest.mark.django_db
@pytest.mark.parametrize("mode", GRID_VIEWS)
def test_private_grid_sends_anonymous_visitors_to_login(client, calendar, settings, mode):
    settings.CALENDAR_POLICY = PRIVATE

    resp = client.get(_grid_url(calendar, mode))

    assert resp.status_code == HTTPStatus.FOUND
    assert resp["Location"].startswith("/accounts/login/")


@pytest.mark.django_db
@pytest.mark.parametrize("mode", GRID_VIEWS)
def test_private_grid_redirects_htmx_requests_with_hx_redirect(
    client,
    calendar,
    settings,
    mode,
):
    settings.CALENDAR_POLICY = PRIVATE

    resp = client.get(
        _grid_url(calendar, mode),
        HTTP_HX_REQUEST="true",
        HTTP_HX_CURRENT_URL="http://testserver/agenda/",
    )

    assert resp.status_code == HTTPStatus.NO_CONTENT
    assert resp["HX-Redirect"].startswith("/accounts/login/")
    assert "agenda" in resp["HX-Redirect"]


@pytest.mark.django_db
@pytest.mark.parametrize("mode", GRID_VIEWS)
def test_private_grid_opens_for_logged_in_users(
    client,
    calendar,
    regular_user,
    settings,
    mode,
):
    settings.CALENDAR_POLICY = PRIVATE
    client.force_login(regular_user)

    assert client.get(_grid_url(calendar, mode)).status_code == HTTPStatus.OK


@pytest.mark.django_db
@pytest.mark.parametrize("mode", GRID_VIEWS)
def test_refused_logged_in_users_get_403(client, calendar, regular_user, settings, mode):
    settings.CALENDAR_POLICY = NOBODY
    client.force_login(regular_user)

    assert client.get(_grid_url(calendar, mode)).status_code == HTTPStatus.FORBIDDEN


@pytest.mark.django_db
def test_event_summary_checks_view(client, calendar, event_factory, settings):
    event = linked_event(event_factory, calendar)
    settings.CALENDAR_POLICY = PRIVATE

    resp = client.get(event_url("event_detail", calendar, event))

    assert resp.status_code == HTTPStatus.FOUND


@pytest.mark.django_db
def test_grids_show_unpublished_events_to_editors_marked(
    client,
    calendar,
    staff_user,
    event_factory,
):
    linked_event(
        event_factory,
        calendar,
        title="Draft concert",
        dtstart=_march_10(9),
        status=EventInCalendar.Status.PENDING,
    )

    anonymous_body = _march_fragment(client, calendar)
    client.force_login(staff_user)
    staff_body = _march_fragment(client, calendar)

    assert "Draft concert" not in anonymous_body
    assert "Draft concert" in staff_body
    assert 'data-cal-status="pending"' in staff_body


@pytest.mark.django_db
def test_published_events_carry_no_status_mark(client, calendar, staff_user, event_factory):
    linked_event(event_factory, calendar, title="Concert", dtstart=_march_10(9))
    client.force_login(staff_user)

    body = _march_fragment(client, calendar)

    assert "Concert" in body
    assert "data-cal-status" not in body


@pytest.mark.django_db
def test_add_event_records_the_author(client, calendar, staff_user):
    client.force_login(staff_user)

    resp = post_add_event(client, calendar, one_off_data("Authored"))

    assert resp.status_code == HTTPStatus.NO_CONTENT
    assert Event.objects.get(title="Authored").created_by == staff_user


@pytest.mark.django_db
def test_anonymous_add_under_a_permissive_policy_has_no_author(
    client,
    calendar,
    settings,
):
    settings.CALENDAR_POLICY = GRANT_ALL

    resp = post_add_event(client, calendar, one_off_data("Anonymous"))

    assert resp.status_code == HTTPStatus.NO_CONTENT
    assert Event.objects.get(title="Anonymous").created_by is None


@pytest.mark.django_db
def test_edit_passes_the_event_to_the_policy(
    client,
    calendar,
    staff_user,
    event_factory,
    settings,
):
    settings.CALENDAR_POLICY = RECORDING
    RecordingPolicy.calls.clear()
    event = linked_event(event_factory, calendar, title="Original")
    client.force_login(staff_user)

    client.post(event_url("edit_event", calendar, event), data=one_off_data("Renamed"))

    assert (ACTION_EDIT_EVENT, event) in RecordingPolicy.calls


@pytest.mark.django_db
def test_delete_passes_the_event_to_the_policy(
    client,
    calendar,
    staff_user,
    event_factory,
    settings,
):
    settings.CALENDAR_POLICY = RECORDING
    RecordingPolicy.calls.clear()
    event = linked_event(event_factory, calendar)
    client.force_login(staff_user)

    client.post(event_url("delete_event", calendar, event))

    assert (ACTION_DELETE_EVENT, event) in RecordingPolicy.calls


@pytest.mark.django_db
def test_edit_form_hides_events_the_user_may_not_see(client, calendar, event_factory):
    event = linked_event(
        event_factory,
        calendar,
        title="Secret draft",
        status=EventInCalendar.Status.PENDING,
    )

    resp = client.get(event_url("edit_event", calendar, event))

    assert resp.status_code == HTTPStatus.NOT_FOUND


@pytest.mark.django_db
def test_edit_form_shows_unpublished_events_to_editors(
    client,
    calendar,
    staff_user,
    event_factory,
):
    event = linked_event(
        event_factory,
        calendar,
        title="Secret draft",
        status=EventInCalendar.Status.PENDING,
    )
    client.force_login(staff_user)

    resp = client.get(event_url("edit_event", calendar, event))

    assert resp.status_code == HTTPStatus.OK
    assert "Secret draft" in resp.content.decode()


@pytest.mark.parametrize(
    ("codenames", "shows_delete"),
    [
        (["change_event"], False),
        (["change_event", "delete_event"], True),
    ],
)
def test_edit_form_shows_delete_only_with_the_delete_permission(
    client,
    calendar,
    regular_user,
    event_factory,
    settings,
    codenames,
    shows_delete,
):
    settings.CALENDAR_POLICY = "htmx_calendar.policy.ModelPermissionsPolicy"
    regular_user.user_permissions.add(
        *Permission.objects.filter(
            content_type__app_label="htmx_calendar",
            codename__in=codenames,
        ),
    )
    event = linked_event(event_factory, calendar)
    client.force_login(regular_user)

    resp = client.get(event_url("edit_event", calendar, event))

    assert resp.status_code == HTTPStatus.OK
    delete_url = event_url("delete_event", calendar, event)
    assert (delete_url in resp.content.decode()) is shows_delete
