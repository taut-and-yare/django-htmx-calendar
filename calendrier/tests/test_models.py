import pytest
from django.contrib.sites.models import Site

from calendrier.models import Calendar, EventCategory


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
