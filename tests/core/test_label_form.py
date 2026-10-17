from http import HTTPStatus

import pytest
from django.urls import reverse

from htmx_calendar.forms import AddEventForm
from htmx_calendar.models import Calendar
from htmx_calendar.models import Event
from htmx_calendar.models import EventCategory
from htmx_calendar.models import EventInCalendar
from tests.core.helpers import event_url
from tests.core.helpers import linked_event
from tests.core.helpers import one_off_data
from tests.core.helpers import post_add_event
from tests.core.labels import NoteProvider


@pytest.fixture
def concert(calendar):
    return EventCategory.objects.create(calendar=calendar, name="Concert")


@pytest.fixture
def talk(calendar):
    return EventCategory.objects.create(calendar=calendar, name="Talk")


@pytest.fixture
def note_calendar(calendar, settings):
    settings.CALENDAR_LABEL_PROVIDERS = {"notes": "tests.core.labels.NoteProvider"}
    calendar.label_providers = ["notes"]
    calendar.save()
    NoteProvider.saved.clear()
    return calendar


@pytest.mark.django_db
def test_no_label_field_without_categories(calendar):
    assert "labels_categories" not in AddEventForm(calendar=calendar).fields


@pytest.mark.django_db
def test_form_offers_the_calendars_categories_by_name(calendar, concert, talk, site):
    other = Calendar.objects.create(site=site, name="Other", slug="other")
    EventCategory.objects.create(calendar=other, name="Fair")

    field = AddEventForm(calendar=calendar).fields["labels_categories"]

    assert [label for _value, label in field.choices] == ["Concert", "Talk"]


@pytest.mark.django_db
def test_adding_an_event_saves_its_categories(client, staff_user, calendar, concert, talk):
    client.force_login(staff_user)

    post_add_event(
        client,
        calendar,
        {**one_off_data("Show"), "labels_categories": [concert.pk], "labels_shown": ["labels_categories"]},
    )

    membership = EventInCalendar.objects.get(calendar=calendar, event__title="Show")
    assert list(membership.categories.all()) == [concert]


@pytest.mark.django_db
def test_a_category_of_another_calendar_is_refused(client, staff_user, calendar, concert, site):
    other = Calendar.objects.create(site=site, name="Other", slug="other")
    fair = EventCategory.objects.create(calendar=other, name="Fair")
    client.force_login(staff_user)

    response = post_add_event(
        client,
        calendar,
        {**one_off_data("Show"), "labels_categories": [fair.pk], "labels_shown": ["labels_categories"]},
    )

    assert response.status_code == HTTPStatus.OK
    assert not EventInCalendar.objects.filter(event__title="Show").exists()


@pytest.mark.django_db
def test_edit_form_starts_with_the_events_categories(calendar, concert, talk, event_factory):
    event = linked_event(event_factory, calendar, title="Show")
    EventInCalendar.objects.get(calendar=calendar, event=event).categories.add(talk)

    form = AddEventForm(instance=event, calendar=calendar)

    assert list(form["labels_categories"].value()) == [talk.pk]


@pytest.mark.django_db
def test_editing_an_event_replaces_its_categories(
    client,
    staff_user,
    calendar,
    concert,
    talk,
    event_factory,
):
    event = linked_event(event_factory, calendar, title="Show")
    membership = EventInCalendar.objects.get(calendar=calendar, event=event)
    membership.categories.add(talk)
    client.force_login(staff_user)

    client.post(
        event_url("edit_event", calendar, event),
        data={**one_off_data("Show"), "labels_categories": [concert.pk], "labels_shown": ["labels_categories"]},
    )

    assert list(membership.categories.all()) == [concert]


@pytest.mark.django_db
def test_the_form_renders_the_category_checkboxes(client, staff_user, calendar, concert):
    client.force_login(staff_user)
    url = reverse("htmx_calendar:add_event", kwargs={"calendar_slug": calendar.slug})

    body = client.get(url).content.decode()

    assert 'name="labels_categories"' in body
    assert 'data-cal-field-type="checkboxes"' in body


@pytest.mark.django_db
def test_a_host_provider_edits_through_its_interface(
    client,
    staff_user,
    note_calendar,
    event_factory,
):
    event = linked_event(event_factory, note_calendar, title="Show")
    form = AddEventForm(instance=event, calendar=note_calendar)
    assert form["labels_notes"].value() == "initial note"
    client.force_login(staff_user)

    client.post(
        event_url("edit_event", note_calendar, event),
        data={**one_off_data("Show"), "labels_notes": "hello", "labels_shown": ["labels_notes"]},
    )

    assert NoteProvider.saved == [(note_calendar.pk, event.pk, "hello")]


@pytest.mark.django_db
def test_the_form_marks_the_label_fields_it_shows(client, staff_user, calendar, concert):
    client.force_login(staff_user)
    url = reverse("htmx_calendar:add_event", kwargs={"calendar_slug": calendar.slug})

    body = client.get(url).content.decode()

    assert 'name="labels_shown" value="labels_categories"' in body


@pytest.mark.django_db
def test_clearing_all_categories_empties_them(
    client,
    staff_user,
    calendar,
    concert,
    event_factory,
):
    event = linked_event(event_factory, calendar, title="Show")
    membership = EventInCalendar.objects.get(calendar=calendar, event=event)
    membership.categories.add(concert)
    client.force_login(staff_user)

    client.post(
        event_url("edit_event", calendar, event),
        data={**one_off_data("Show"), "labels_shown": ["labels_categories"]},
    )

    assert list(membership.categories.all()) == []


@pytest.mark.django_db
def test_a_form_without_the_label_fields_keeps_the_categories(
    client,
    staff_user,
    calendar,
    concert,
    event_factory,
):
    event = linked_event(event_factory, calendar, title="Show")
    membership = EventInCalendar.objects.get(calendar=calendar, event=event)
    membership.categories.add(concert)
    client.force_login(staff_user)

    client.post(
        event_url("edit_event", calendar, event),
        data=one_off_data("Show"),
    )

    assert list(membership.categories.all()) == [concert]


@pytest.mark.django_db
def test_a_failing_provider_saves_nothing(client, staff_user, calendar, settings):
    settings.CALENDAR_LABEL_PROVIDERS = {"failing": "tests.core.labels.FailingProvider"}
    calendar.label_providers = ["failing"]
    calendar.save()
    client.force_login(staff_user)

    with pytest.raises(RuntimeError, match="provider failed"):
        post_add_event(
            client,
            calendar,
            {**one_off_data("Doomed"), "labels_shown": ["labels_failing"]},
        )

    assert not Event.objects.filter(title="Doomed").exists()
