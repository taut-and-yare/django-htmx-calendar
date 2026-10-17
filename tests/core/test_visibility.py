import pytest
from django.contrib.auth.models import AnonymousUser
from django.contrib.auth.models import Group

from htmx_calendar.models import Event
from htmx_calendar.models import EventInCalendar
from htmx_calendar.permissions import audience_groups
from htmx_calendar.permissions import visible_memberships
from tests.core.helpers import linked_event

ANONYMOUS = AnonymousUser()


def _titles(user, calendar):
    memberships = visible_memberships(user, calendar, calendar.event_memberships.all())
    return sorted(membership.event.title for membership in memberships)


@pytest.fixture
def members():
    return Group.objects.create(name="Members")


@pytest.fixture
def board():
    return Group.objects.create(name="Board")


@pytest.fixture
def events(calendar, event_factory, members, board):
    """Outing (as the calendar), Talk (logged-in users), Meeting (members, board)."""
    linked_event(event_factory, calendar, title="Outing")
    linked_event(
        event_factory,
        calendar,
        title="Talk",
        audience=Event.Audience.AUTHENTICATED,
    )
    meeting = linked_event(
        event_factory,
        calendar,
        title="Meeting",
        audience=Event.Audience.GROUPS,
    )
    meeting.audience_groups.add(members, board)
    return calendar


@pytest.mark.django_db
def test_events_default_to_the_calendars_visibility(calendar, event_factory):
    event = linked_event(event_factory, calendar, title="Outing")

    assert event.audience == Event.Audience.CALENDAR == ""


@pytest.mark.django_db
def test_anonymous_sees_only_events_without_an_audience(events):
    assert _titles(ANONYMOUS, events) == ["Outing"]


@pytest.mark.django_db
def test_logged_in_users_see_authenticated_events(events, regular_user):
    assert _titles(regular_user, events) == ["Outing", "Talk"]


@pytest.mark.django_db
def test_group_members_see_their_groups_events_once(events, regular_user, members, board):
    regular_user.groups.add(members, board)

    assert _titles(regular_user, events) == ["Meeting", "Outing", "Talk"]


@pytest.mark.django_db
def test_editors_see_every_event(events, staff_user):
    assert _titles(staff_user, events) == ["Meeting", "Outing", "Talk"]


@pytest.mark.django_db
def test_a_groups_event_without_groups_is_for_editors_only(
    calendar,
    event_factory,
    regular_user,
    staff_user,
    members,
):
    regular_user.groups.add(members)
    linked_event(event_factory, calendar, title="Secret", audience=Event.Audience.GROUPS)

    assert _titles(regular_user, calendar) == []
    assert _titles(staff_user, calendar) == ["Secret"]


@pytest.mark.django_db
def test_audience_and_status_both_apply(calendar, event_factory, regular_user):
    linked_event(
        event_factory,
        calendar,
        status=EventInCalendar.Status.PENDING,
        title="Draft talk",
        audience=Event.Audience.AUTHENTICATED,
    )

    assert _titles(regular_user, calendar) == []


@pytest.mark.django_db
def test_the_policy_decides(events, settings):
    settings.CALENDAR_POLICY = "tests.core.policies.HideAllPolicy"

    assert _titles(ANONYMOUS, events) == []


@pytest.mark.django_db
def test_every_group_is_offered_by_default(calendar, members, board):
    offered = set(audience_groups(calendar))

    assert {members, board} <= offered
    assert offered == set(Group.objects.all())


@pytest.mark.django_db
def test_a_policy_limits_the_groups_offered(calendar, members, settings):
    settings.CALENDAR_POLICY = "tests.core.policies.CalendarGroupsPolicy"
    own = Group.objects.create(name=f"{calendar.slug}-members")

    assert list(audience_groups(calendar)) == [own]
