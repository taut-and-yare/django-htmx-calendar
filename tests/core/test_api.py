from datetime import date
from datetime import datetime

import pytest
from django.contrib.auth.models import Group
from django.utils import timezone

from htmx_calendar.api import event_for
from htmx_calendar.api import remove_event
from htmx_calendar.api import save_event
from htmx_calendar.models import Calendar
from htmx_calendar.models import Event
from htmx_calendar.models import EventCategory
from htmx_calendar.models import EventInCalendar
from htmx_calendar.services import bounds_from_day_range
from htmx_calendar.services import occurrences_for_calendar_between
from tests.sourceapp.models import Article


def _start(day=10, hour=10):
    tz = timezone.get_current_timezone()
    return timezone.make_aware(datetime(2026, 3, day, hour, 0), tz)  # noqa: DTZ001


def _titles_on(calendar, day):
    start, end = bounds_from_day_range(date(2026, 3, day), date(2026, 3, day + 1))
    return [o.title for o in occurrences_for_calendar_between(calendar, start, end)]


@pytest.fixture
def article(db):
    return Article.objects.create(title="Fair")


@pytest.mark.django_db
def test_save_event_creates_a_published_one_off_event(calendar, article):
    event = save_event(
        article,
        calendars=[calendar],
        title="Fair",
        start=_start(),
        duration=90,
        location="Square",
    )

    assert event.source == article
    assert (event.title, event.dtstart, event.duration) == ("Fair", _start(), 90)
    assert (event.location, event.description) == ("Square", "")
    assert event.site == calendar.site
    membership = EventInCalendar.objects.get(event=event)
    assert membership.calendar == calendar
    assert membership.status == EventInCalendar.Status.PUBLISHED
    assert _titles_on(calendar, 10) == ["Fair"]
    assert _titles_on(calendar, 11) == []


@pytest.mark.django_db
def test_saving_again_updates_the_same_event(calendar, article):
    first = save_event(article, calendars=[calendar], title="Fair", start=_start())

    second = save_event(
        article,
        calendars=[calendar],
        title="Village fair",
        start=_start(day=11),
    )

    assert second.pk == first.pk
    assert Event.objects.count() == 1
    assert _titles_on(calendar, 11) == ["Village fair"]
    assert _titles_on(calendar, 10) == []


@pytest.mark.django_db
def test_the_event_follows_the_calendars_given(calendar, site, article):
    other = Calendar.objects.create(site=site, name="Other", slug="other")
    save_event(article, calendars=[calendar, other], title="Fair", start=_start())

    save_event(article, calendars=[other], title="Fair", start=_start())

    slugs = EventInCalendar.objects.filter(event=event_for(article)).values_list(
        "calendar__slug",
        flat=True,
    )
    assert list(slugs) == ["other"]


@pytest.mark.django_db
def test_calendars_of_two_sites_are_refused(calendar, other_site, article):
    elsewhere = Calendar.objects.create(site=other_site, name="Elsewhere", slug="elsewhere")

    with pytest.raises(ValueError, match="one site"):
        save_event(article, calendars=[calendar, elsewhere], title="Fair", start=_start())

    assert event_for(article) is None


@pytest.mark.django_db
def test_an_unsaved_source_is_refused(calendar):
    with pytest.raises(ValueError, match="saved source"):
        save_event(Article(title="Unsaved"), calendars=[calendar], title="Fair", start=_start())

    assert not Event.objects.exists()


@pytest.mark.django_db
def test_no_calendar_is_refused(article):
    with pytest.raises(ValueError, match="one site"):
        save_event(article, calendars=[], title="Fair", start=_start())


@pytest.mark.django_db
def test_categories_are_set_and_left_alone(calendar, article):
    concert = EventCategory.objects.create(calendar=calendar, name="Concert")
    EventCategory.objects.create(calendar=calendar, name="Talk")
    event = save_event(
        article,
        calendars=[calendar],
        title="Fair",
        start=_start(),
        categories=["concert", "unknown"],
    )
    membership = EventInCalendar.objects.get(event=event)
    assert list(membership.categories.all()) == [concert]

    save_event(article, calendars=[calendar], title="Fair", start=_start())

    assert list(membership.categories.all()) == [concert]


@pytest.mark.django_db
def test_the_audience_is_passed_through(calendar, article):
    members = Group.objects.create(name="Members")

    event = save_event(
        article,
        calendars=[calendar],
        title="Fair",
        start=_start(),
        audience=Event.Audience.GROUPS,
        audience_groups=[members],
    )

    assert event.audience == Event.Audience.GROUPS
    assert list(event.audience_groups.all()) == [members]


@pytest.mark.django_db
def test_remove_event(calendar, article):
    save_event(article, calendars=[calendar], title="Fair", start=_start())

    remove_event(article)
    remove_event(article)

    assert event_for(article) is None
    assert not EventInCalendar.objects.exists()


@pytest.mark.django_db
def test_event_for_another_source_is_none(calendar, article):
    save_event(article, calendars=[calendar], title="Fair", start=_start())

    assert event_for(Article.objects.create(title="Other")) is None
    assert event_for(Article(title="Unsaved")) is None


@pytest.mark.django_db
def test_a_failure_saves_nothing(calendar, article):
    unsaved_group = Group(name="Unsaved")

    with pytest.raises(ValueError):
        save_event(
            article,
            calendars=[calendar],
            title="Fair",
            start=_start(),
            audience=Event.Audience.GROUPS,
            audience_groups=[unsaved_group],
        )

    assert event_for(article) is None
    assert not EventInCalendar.objects.exists()
