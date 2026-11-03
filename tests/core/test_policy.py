import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.contrib.auth.models import Permission
from django.contrib.sites.models import Site

from htmx_calendar.models import Calendar
from htmx_calendar.models import EventInCalendar
from htmx_calendar.permissions import ACTION_ADD_EVENT
from htmx_calendar.permissions import ACTION_APPROVE_EVENT
from htmx_calendar.permissions import ACTION_DELETE_EVENT
from htmx_calendar.permissions import ACTION_EDIT_EVENT
from htmx_calendar.permissions import ACTION_PUBLISH_EVENT
from htmx_calendar.permissions import ACTION_VIEW
from htmx_calendar.policy import DefaultPolicy
from htmx_calendar.policy import ModelPermissionsPolicy
from htmx_calendar.policy import get_policy

WRITE_ACTIONS = [
    ACTION_ADD_EVENT,
    ACTION_EDIT_EVENT,
    ACTION_DELETE_EVENT,
    ACTION_PUBLISH_EVENT,
    ACTION_APPROVE_EVENT,
]
ALL_STATUSES = set(EventInCalendar.Status.values)
PUBLISHED_ONLY = {EventInCalendar.Status.PUBLISHED}


@pytest.mark.django_db
def test_default_policy_lets_everyone_view(calendar, regular_user):
    policy = DefaultPolicy()

    assert policy.can(AnonymousUser(), ACTION_VIEW, calendar) is True
    assert policy.can(regular_user, ACTION_VIEW, calendar) is True


@pytest.mark.django_db
@pytest.mark.parametrize("action", WRITE_ACTIONS)
def test_default_policy_lets_active_staff_write(calendar, staff_user, regular_user, action):
    policy = DefaultPolicy()

    assert policy.can(staff_user, action, calendar) is True
    assert policy.can(regular_user, action, calendar) is False


@pytest.mark.django_db
def test_default_policy_refuses_inactive_staff(calendar, staff_user):
    staff_user.is_active = False

    assert DefaultPolicy().can(staff_user, ACTION_ADD_EVENT, calendar) is False


@pytest.mark.django_db
def test_default_policy_shows_unpublished_events_to_editors_only(
    calendar,
    staff_user,
    regular_user,
):
    policy = DefaultPolicy()

    assert policy.visible_statuses(staff_user, calendar) == ALL_STATUSES
    assert policy.visible_statuses(regular_user, calendar) == PUBLISHED_ONLY
    assert policy.visible_statuses(AnonymousUser(), calendar) == PUBLISHED_ONLY


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("action", "codename"),
    [
        (ACTION_ADD_EVENT, "add_event"),
        (ACTION_EDIT_EVENT, "change_event"),
        (ACTION_DELETE_EVENT, "delete_event"),
        (ACTION_PUBLISH_EVENT, "publish_event"),
        (ACTION_APPROVE_EVENT, "publish_event"),
    ],
)
def test_model_permissions_policy_follows_django_permissions(
    calendar,
    regular_user,
    action,
    codename,
):
    policy = ModelPermissionsPolicy()
    assert policy.can(regular_user, action, calendar) is False

    regular_user.user_permissions.add(
        Permission.objects.get(
            codename=codename,
            content_type__app_label="htmx_calendar",
        ),
    )
    reloaded = get_user_model().objects.get(pk=regular_user.pk)

    assert policy.can(reloaded, action, calendar) is True


@pytest.mark.django_db
def test_model_permissions_policy_lets_everyone_view(calendar):
    assert ModelPermissionsPolicy().can(AnonymousUser(), ACTION_VIEW, calendar) is True


@pytest.mark.django_db
def test_the_admin_manages_the_request_sites_calendars_by_default(
    calendar,
    other_site,
    rf,
):
    Calendar.objects.create(site=other_site, name="Elsewhere", slug="elsewhere")
    request = rf.get("/")
    request.site = calendar.site

    assert list(DefaultPolicy().admin_calendars(request)) == [calendar]


@pytest.mark.django_db
def test_an_admin_calendar_may_belong_to_any_site_by_default(site, other_site, rf):
    request = rf.get("/")
    request.site = site

    assert set(DefaultPolicy().admin_sites(request)) == set(Site.objects.all())
    assert other_site in DefaultPolicy().admin_sites(request)


def test_changing_the_setting_changes_the_policy(settings):
    settings.CALENDAR_POLICY = "htmx_calendar.policy.ModelPermissionsPolicy"
    assert isinstance(get_policy(), ModelPermissionsPolicy)

    settings.CALENDAR_POLICY = "htmx_calendar.policy.DefaultPolicy"
    assert isinstance(get_policy(), DefaultPolicy)
