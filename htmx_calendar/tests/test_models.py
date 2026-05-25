import pytest
from django.contrib.sites.models import Site

from htmx_calendar.models import Calendar, EventCategory


@pytest.mark.django_db
def test_calendar_slug_set_from_name_on_save(site):
    cal = Calendar(site=site, name="Monthly Gigs")
    cal.save()
    assert cal.slug == "monthly-gigs"


@pytest.mark.django_db
def test_calendar_slug_not_overwritten_if_provided(site):
    cal = Calendar.objects.create(site=site, name="Monthly Gigs", slug="custom-slug")
    assert cal.slug == "custom-slug"


@pytest.mark.django_db
def test_event_category_slug_set_from_name_on_save(calendar):
    cat = EventCategory(calendar=calendar, name="Jazz Music")
    cat.save()
    assert cat.slug == "jazz-music"


@pytest.mark.django_db
def test_event_photo_field_is_optional():
    """photo field is optional — Event without photo passes validation."""
    from htmx_calendar.models import Calendar, Event

    site = Site.objects.get_current()
    Calendar.objects.create(site=site, name="Test")
    event = Event(
        site=site,
        title="No photo event",
        dtstart="2024-06-15T17:00:00+00:00",
        duration=60,
        recurrences="RDATE:20240615T170000Z",
    )
    event.full_clean()  # Must not raise ValidationError


def test_event_photo_upload_to():
    """photo field uses the correct upload directory."""
    from htmx_calendar.models import Event

    assert Event._meta.get_field("photo").upload_to == "events/"
