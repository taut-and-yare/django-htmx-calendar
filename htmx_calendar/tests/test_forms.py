import pytest
from django.utils import timezone

from htmx_calendar.forms import EVENT_TYPE_ONE_OFF
from htmx_calendar.forms import EVENT_TYPE_RECURRENT
from htmx_calendar.forms import AddEventForm
from htmx_calendar.models import Calendar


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
