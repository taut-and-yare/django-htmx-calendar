from http import HTTPStatus

import pytest
from django.contrib import admin
from django.contrib.auth.models import AnonymousUser
from django.contrib.auth.models import Group
from django.urls import reverse
from django.utils import translation

from htmx_calendar.admin import EventAdmin
from htmx_calendar.forms import AddEventForm
from htmx_calendar.models import Event
from tests.core.helpers import event_url
from tests.core.helpers import linked_event
from tests.core.helpers import one_off_data
from tests.core.helpers import post_add_event

CALENDAR_GROUPS = "tests.core.policies.CalendarGroupsPolicy"
FRAGMENT = {"HTTP_HX_REQUEST": "true"}


def _choices(form):
    return [value for value, _label in form.fields["audience"].choices]


def _month(client, calendar):
    url = reverse("htmx_calendar:monthly", kwargs={"calendar_slug": calendar.slug})
    return client.get(url, **FRAGMENT).content.decode()


@pytest.fixture
def members():
    return Group.objects.create(name="Members")


@pytest.fixture
def no_groups(db):
    """Remove any group (Wagtail's migrations create some), for this test only."""
    Group.objects.all().delete()


@pytest.mark.django_db
def test_without_groups_the_form_offers_two_audiences(calendar, no_groups):
    form = AddEventForm(calendar=calendar)

    assert _choices(form) == ["", "authenticated"]
    assert "audience_groups" not in form.fields


@pytest.mark.django_db
def test_with_groups_the_form_offers_chosen_groups(calendar, members):
    form = AddEventForm(calendar=calendar)

    assert _choices(form) == ["", "authenticated", "groups"]
    assert members in form.fields["audience_groups"].queryset


@pytest.mark.django_db
def test_audience_choices_are_translated(calendar, no_groups):
    with translation.override("fr"):
        form = AddEventForm(calendar=calendar)
        labels = [str(label) for _value, label in form.fields["audience"].choices]

    assert labels == ["Comme le calendrier", "Utilisateurs connectés"]


@pytest.mark.django_db
def test_adding_an_event_for_logged_in_users(client, staff_user, calendar):
    client.force_login(staff_user)

    post_add_event(client, calendar, {**one_off_data("Talk"), "audience": "authenticated"})

    assert Event.objects.get(title="Talk").audience == Event.Audience.AUTHENTICATED


@pytest.mark.django_db
def test_adding_an_event_for_chosen_groups(client, staff_user, calendar, members):
    client.force_login(staff_user)
    data = {
        **one_off_data("Meeting"),
        "audience": "groups",
        "audience_groups": [members.pk],
    }

    post_add_event(client, calendar, data)

    event = Event.objects.get(title="Meeting")
    assert event.audience == Event.Audience.GROUPS
    assert list(event.audience_groups.all()) == [members]


@pytest.mark.django_db
def test_chosen_groups_need_a_group(client, staff_user, calendar, members):
    client.force_login(staff_user)

    response = post_add_event(
        client,
        calendar,
        {**one_off_data("Meeting"), "audience": "groups"},
    )

    assert response.status_code == HTTPStatus.OK
    assert not Event.objects.filter(title="Meeting").exists()


@pytest.mark.django_db
def test_a_group_the_policy_does_not_offer_is_refused(
    client,
    staff_user,
    calendar,
    members,
    settings,
):
    settings.CALENDAR_POLICY = CALENDAR_GROUPS
    Group.objects.create(name=f"{calendar.slug}-members")
    client.force_login(staff_user)
    data = {
        **one_off_data("Meeting"),
        "audience": "groups",
        "audience_groups": [members.pk],
    }

    response = post_add_event(client, calendar, data)

    assert response.status_code == HTTPStatus.OK
    assert not Event.objects.filter(title="Meeting").exists()


@pytest.mark.django_db
def test_editing_keeps_groups_the_form_does_not_offer(
    client,
    staff_user,
    calendar,
    members,
    event_factory,
    settings,
):
    settings.CALENDAR_POLICY = CALENDAR_GROUPS
    own = Group.objects.create(name=f"{calendar.slug}-members")
    event = linked_event(
        event_factory,
        calendar,
        title="Meeting",
        audience=Event.Audience.GROUPS,
    )
    event.audience_groups.add(members)
    client.force_login(staff_user)
    data = {**one_off_data("Meeting"), "audience": "groups", "audience_groups": [own.pk]}

    client.post(event_url("edit_event", calendar, event), data=data)

    assert set(event.audience_groups.all()) == {members, own}


@pytest.mark.django_db
def test_a_form_without_the_audience_field_keeps_the_audience(
    client,
    staff_user,
    calendar,
    event_factory,
):
    event = linked_event(
        event_factory,
        calendar,
        title="Talk",
        audience=Event.Audience.AUTHENTICATED,
    )
    client.force_login(staff_user)

    client.post(event_url("edit_event", calendar, event), data=one_off_data("Talk"))

    event.refresh_from_db()
    assert event.audience == Event.Audience.AUTHENTICATED


@pytest.mark.django_db
def test_the_form_shows_the_audience_and_the_groups(client, staff_user, calendar, members):
    client.force_login(staff_user)
    url = reverse("htmx_calendar:add_event", kwargs={"calendar_slug": calendar.slug})

    body = client.get(url).content.decode()

    assert 'name="audience"' in body
    assert "data-cal-show-if-groups" in body
    assert 'name="audience_groups"' in body


@pytest.mark.django_db
def test_editors_see_the_audience_marker(client, staff_user, calendar, event_factory):
    linked_event(event_factory, calendar, title="Talk", audience=Event.Audience.AUTHENTICATED)
    client.force_login(staff_user)

    assert 'data-cal-audience="authenticated"' in _month(client, calendar)


@pytest.mark.django_db
def test_the_audience_does_not_see_the_marker(client, regular_user, calendar, event_factory):
    linked_event(event_factory, calendar, title="Talk", audience=Event.Audience.AUTHENTICATED)
    client.force_login(regular_user)

    body = _month(client, calendar)

    assert "Talk" in body
    assert "data-cal-audience" not in body


@pytest.mark.django_db
def test_editors_see_who_can_see_the_event(
    client,
    staff_user,
    calendar,
    members,
    event_factory,
):
    event = linked_event(
        event_factory,
        calendar,
        title="Meeting",
        audience=Event.Audience.GROUPS,
    )
    event.audience_groups.add(members)
    client.force_login(staff_user)

    body = client.get(event_url("event_detail", calendar, event)).content.decode()

    assert "Visible to:" in body
    assert "Members" in body


@pytest.mark.django_db
def test_non_editors_do_not_see_the_audience_or_the_groups(client, calendar, members, event_factory):
    event = linked_event(event_factory, calendar, title="Talk", audience="")

    response = client.get(event_url("edit_event", calendar, event))

    body = response.content.decode()
    assert response.status_code == HTTPStatus.OK
    assert 'name="audience"' not in body
    assert 'name="audience_groups"' not in body
    assert "Members" not in body


@pytest.mark.django_db
def test_a_member_does_not_see_the_events_groups_in_the_form(
    client,
    regular_user,
    calendar,
    members,
    event_factory,
):
    regular_user.groups.add(members)
    event = linked_event(
        event_factory,
        calendar,
        title="Meeting",
        audience=Event.Audience.GROUPS,
    )
    event.audience_groups.add(members)
    client.force_login(regular_user)

    body = client.get(event_url("edit_event", calendar, event)).content.decode()

    assert 'name="audience"' not in body


@pytest.mark.django_db
def test_a_groups_event_without_groups_says_editors_only(
    client,
    staff_user,
    calendar,
    event_factory,
):
    event = linked_event(
        event_factory,
        calendar,
        title="Meeting",
        audience=Event.Audience.GROUPS,
    )
    client.force_login(staff_user)

    body = client.get(event_url("event_detail", calendar, event)).content.decode()

    assert "editors only" in body


@pytest.mark.django_db
def test_an_invalid_group_shows_one_error(client, staff_user, calendar, members, settings):
    settings.CALENDAR_POLICY = CALENDAR_GROUPS
    Group.objects.create(name=f"{calendar.slug}-members")
    client.force_login(staff_user)
    data = {
        **one_off_data("Meeting"),
        "audience": "groups",
        "audience_groups": [members.pk],
    }

    response = post_add_event(client, calendar, data)

    assert response.status_code == HTTPStatus.OK
    assert "Choose at least one group." not in response.content.decode()


@pytest.mark.django_db
def test_unchecking_the_offered_groups_keeps_the_others(
    client,
    staff_user,
    calendar,
    members,
    event_factory,
    settings,
):
    settings.CALENDAR_POLICY = CALENDAR_GROUPS
    own = Group.objects.create(name=f"{calendar.slug}-members")
    event = linked_event(
        event_factory,
        calendar,
        title="Meeting",
        audience=Event.Audience.GROUPS,
    )
    event.audience_groups.add(members, own)
    client.force_login(staff_user)
    data = {**one_off_data("Meeting"), "audience": "groups"}

    response = client.post(event_url("edit_event", calendar, event), data=data)

    assert response.status_code != HTTPStatus.OK
    assert set(event.audience_groups.all()) == {members}


def test_the_admin_edits_the_audience(rf):
    request = rf.get("/")
    request.user = AnonymousUser()

    form_class = EventAdmin(Event, admin.site).get_form(request)

    assert {"audience", "audience_groups"} <= set(form_class.base_fields)
    assert EventAdmin.filter_horizontal == ("audience_groups",)
