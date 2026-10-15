from datetime import datetime

import pytest
from django.utils import timezone
from django.utils import translation

from htmx_calendar.forms import EVENT_TYPE_ONE_OFF
from htmx_calendar.forms import EVENT_TYPE_RECURRENT
from htmx_calendar.forms import AddEventForm
from htmx_calendar.models import Calendar
from htmx_calendar.models import Event
from htmx_calendar.models import EventInCalendar

DATETIME_LOCAL_VALUE = 'value="2026-09-10T10:00"'


@pytest.mark.django_db
def test_add_event_form_valid_one_off(django_site1):
    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
    data = {
        "event_type": EVENT_TYPE_ONE_OFF,
        "title": "My Event",
        "dtstart": "2026-02-10T10:00",
        "duration": 60,
    }
    form = AddEventForm(data, calendar=cal)
    assert form.is_valid(), form.errors


@pytest.mark.django_db
def test_add_event_form_missing_title_is_invalid(django_site1):
    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
    data = {
        "event_type": EVENT_TYPE_ONE_OFF,
        "dtstart": "2026-02-10T10:00",
        "duration": 60,
    }
    form = AddEventForm(data, calendar=cal)
    assert not form.is_valid()
    assert "title" in form.errors


@pytest.mark.django_db
def test_add_event_form_missing_dtstart_is_invalid(django_site1):
    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
    data = {
        "event_type": EVENT_TYPE_ONE_OFF,
        "title": "My Event",
        "duration": 60,
    }
    form = AddEventForm(data, calendar=cal)
    assert not form.is_valid()
    assert "dtstart" in form.errors


@pytest.mark.django_db
def test_add_event_form_invalid_event_type_is_invalid(django_site1):
    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
    data = {
        "event_type": "not_a_valid_type",
        "title": "My Event",
        "dtstart": "2026-02-10T10:00",
        "duration": 60,
    }
    form = AddEventForm(data, calendar=cal)
    assert not form.is_valid()
    assert "event_type" in form.errors


@pytest.mark.django_db
def test_add_event_form_clean_dtstart_makes_naive_aware(django_site1):
    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
    data = {
        "event_type": EVENT_TYPE_ONE_OFF,
        "title": "My Event",
        "dtstart": "2026-02-10T10:00",
        "duration": 60,
    }
    form = AddEventForm(data, calendar=cal)
    assert form.is_valid(), form.errors
    assert timezone.is_aware(form.cleaned_data["dtstart"])


@pytest.mark.django_db
def test_add_event_form_media_prepends_jsi18n(django_site1):
    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
    form = AddEventForm(calendar=cal)
    assert form.media._js[0] == "/jsi18n/"  # noqa: SLF001


@pytest.mark.django_db
def test_add_event_form_recurrent_type_is_valid(django_site1):
    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
    data = {
        "event_type": EVENT_TYPE_RECURRENT,
        "title": "Weekly Workshop",
        "dtstart": "2026-02-10T10:00",
        "duration": 90,
    }
    form = AddEventForm(data, calendar=cal)
    assert form.is_valid(), form.errors
    assert form.cleaned_data["event_type"] == EVENT_TYPE_RECURRENT


@pytest.mark.django_db
def test_add_event_form_unavailability_valid(django_site1):
    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
    data = {
        "event_type": EVENT_TYPE_ONE_OFF,
        "title": "Non-disponible",
        "dtstart": "2026-02-10T10:00",
        "duration": 60,
        "unavailability": True,
    }
    form = AddEventForm(data, calendar=cal)
    assert form.is_valid(), form.errors
    assert form.cleaned_data["unavailability"] is True


@pytest.mark.django_db
def test_add_event_form_save_persists_unavailability(django_site1):
    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
    data = {
        "event_type": EVENT_TYPE_ONE_OFF,
        "title": "Non-disponible",
        "dtstart": "2026-02-10T10:00",
        "duration": 60,
        "unavailability": True,
    }
    form = AddEventForm(data, calendar=cal)
    assert form.is_valid(), form.errors
    event = form.save()
    assert event.pk is not None
    assert event.unavailability is True


@pytest.mark.django_db
@pytest.mark.parametrize("language", ["en", "fr"])
def test_add_event_form_renders_dtstart_for_datetime_local_input(
    django_site1,
    language,
):
    """The value must use the only format <input type="datetime-local"> accepts.

    Any other format (e.g. the French locale's day-first default) shows as an
    empty field, and the required attribute then blocks the form's submit.
    """
    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
    event = Event(
        site=django_site1,
        title="Workshop",
        duration=60,
        dtstart=timezone.make_aware(datetime(2026, 9, 10, 10, 0)),  # noqa: DTZ001
    )

    with translation.override(language):
        html = str(AddEventForm(instance=event, calendar=cal)["dtstart"])

    assert DATETIME_LOCAL_VALUE in html


@pytest.mark.django_db
def test_add_event_form_save_sets_status_on_new_membership(django_site1):
    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
    data = {
        "event_type": EVENT_TYPE_ONE_OFF,
        "title": "Published",
        "dtstart": "2026-02-10T10:00",
        "duration": 60,
    }
    form = AddEventForm(data, calendar=cal)
    assert form.is_valid(), form.errors

    event = form.save(status=EventInCalendar.Status.PUBLISHED)

    membership = EventInCalendar.objects.get(event=event, calendar=cal)
    assert membership.status == EventInCalendar.Status.PUBLISHED


@pytest.mark.django_db
def test_add_event_form_save_keeps_status_when_editing(django_site1):
    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
    data = {
        "event_type": EVENT_TYPE_ONE_OFF,
        "title": "Original",
        "dtstart": "2026-02-10T10:00",
        "duration": 60,
    }
    form = AddEventForm(data, calendar=cal)
    assert form.is_valid(), form.errors
    event = form.save(status=EventInCalendar.Status.PUBLISHED)

    edit = AddEventForm({**data, "title": "Renamed"}, instance=event, calendar=cal)
    assert edit.is_valid(), edit.errors
    edit.save(status=EventInCalendar.Status.PENDING)

    membership = EventInCalendar.objects.get(event=event, calendar=cal)
    assert membership.status == EventInCalendar.Status.PUBLISHED


@pytest.mark.django_db
def test_add_event_form_records_the_author_of_a_new_event(django_site1, staff_user):
    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
    data = {
        "event_type": EVENT_TYPE_ONE_OFF,
        "title": "Authored",
        "dtstart": "2026-02-10T10:00",
        "duration": 60,
    }
    form = AddEventForm(data, calendar=cal)
    assert form.is_valid(), form.errors

    event = form.save(created_by=staff_user)

    assert event.created_by == staff_user


@pytest.mark.django_db
def test_add_event_form_keeps_the_author_when_editing(
    django_site1,
    staff_user,
    regular_user,
):
    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
    data = {
        "event_type": EVENT_TYPE_ONE_OFF,
        "title": "Authored",
        "dtstart": "2026-02-10T10:00",
        "duration": 60,
    }
    form = AddEventForm(data, calendar=cal)
    assert form.is_valid(), form.errors
    event = form.save(created_by=staff_user)

    edit = AddEventForm({**data, "title": "Renamed"}, instance=event, calendar=cal)
    assert edit.is_valid(), edit.errors
    edit.save(created_by=regular_user)
    event.refresh_from_db()

    assert event.created_by == staff_user
