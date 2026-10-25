from datetime import date
from datetime import datetime
from datetime import timedelta

import pytest
from dateutil.rrule import WEEKLY
from django.utils import timezone
from recurrence import Recurrence
from recurrence import Rule

from htmx_calendar.labels import Label
from htmx_calendar.models import Calendar
from htmx_calendar.models import EventCategory
from htmx_calendar.models import EventInCalendar
from htmx_calendar.models import EventOccurrenceOverride
from htmx_calendar.services import bounds_from_context
from htmx_calendar.services import bounds_from_day_range
from htmx_calendar.services import occurrences_for_calendar_between


@pytest.mark.django_db
def test_occurrences_one_off_event_attaches_categories_and_duration(
    django_site1,
    event_factory,
):
    tz = timezone.get_current_timezone()

    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")

    start_dt = timezone.make_aware(datetime(2026, 2, 10, 10, 0), tz)  # noqa: DTZ001
    event = event_factory(
        site=django_site1,
        title="Concert",
        duration=90,
        dtstart=start_dt,
        recurrences=Recurrence(rdates=[start_dt]),
        location="Main hall",
    )

    membership = EventInCalendar.objects.create(
        event=event,
        calendar=cal,
        status=EventInCalendar.Status.PUBLISHED,
    )

    cat = EventCategory.objects.create(calendar=cal, name="Concert", slug="concert")
    membership.categories.add(cat)

    window_start, window_end = bounds_from_day_range(
        date(2026, 2, 10),
        date(2026, 2, 11),
    )

    occs = occurrences_for_calendar_between(
        cal,
        window_start,
        window_end,
    )

    assert len(occs) == 1
    occ = occs[0]
    assert occ.event.id == event.id
    assert occ.membership.id == membership.id
    assert occ.start == start_dt
    assert occ.end == start_dt + timedelta(minutes=90)
    assert occ.status == EventInCalendar.Status.PUBLISHED
    assert occ.labels == (
        Label(key="category:concert", name="Concert", colour=None, group="Category"),
    )
    assert occ.title == "Concert"
    assert occ.location == "Main hall"


@pytest.mark.django_db
def test_occurrences_filter_by_membership_status(django_site1, event_factory):
    tz = timezone.get_current_timezone()

    cal = Calendar.objects.create(site=django_site1, name="Meetings", slug="meetings")

    start_dt = timezone.make_aware(datetime(2026, 2, 11, 9, 0), tz)  # noqa: DTZ001
    event = event_factory(
        site=django_site1,
        title="Standup",
        duration=30,
        dtstart=start_dt,
        recurrences=Recurrence(rdates=[start_dt]),
    )

    EventInCalendar.objects.create(
        event=event,
        calendar=cal,
        status=EventInCalendar.Status.PENDING,
    )

    window_start, window_end = bounds_from_day_range(
        date(2026, 2, 11),
        date(2026, 2, 12),
    )

    occs_public = occurrences_for_calendar_between(
        cal,
        window_start,
        window_end,
    )
    assert occs_public == []

    occs_admin = occurrences_for_calendar_between(
        cal,
        window_start,
        window_end,
        memberships=cal.event_memberships.filter(
            status__in=[
                EventInCalendar.Status.PENDING,
                EventInCalendar.Status.PUBLISHED,
            ],
        ),
    )
    assert len(occs_admin) == 1
    assert occs_admin[0].status == EventInCalendar.Status.PENDING


@pytest.mark.django_db
def test_occurrences_override_cancel_removes_instance(django_site1, event_factory):
    tz = timezone.get_current_timezone()

    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")

    start_dt = timezone.make_aware(datetime(2026, 2, 12, 20, 0), tz)  # noqa: DTZ001
    event = event_factory(
        site=django_site1,
        title="Show",
        duration=60,
        dtstart=start_dt,
        recurrences=Recurrence(rdates=[start_dt]),
    )

    EventInCalendar.objects.create(
        event=event,
        calendar=cal,
        status=EventInCalendar.Status.PUBLISHED,
    )

    EventOccurrenceOverride.objects.create(
        event=event,
        occurrence_start=start_dt,
        is_cancelled=True,
    )

    window_start, window_end = bounds_from_day_range(
        date(2026, 2, 12),
        date(2026, 2, 13),
    )

    occs = occurrences_for_calendar_between(
        cal,
        window_start,
        window_end,
    )

    assert occs == []


@pytest.mark.django_db
def test_occurrences_override_move_into_window_includes_occurrence(
    django_site1,
    event_factory,
):
    """If an override moves an occurrence into the window, it should appear."""

    tz = timezone.get_current_timezone()

    cal = Calendar.objects.create(site=django_site1, name="Meetings", slug="meetings")

    # Weekly recurring event anchored on Jan 1.
    base_start = timezone.make_aware(datetime(2026, 1, 1, 10, 0), tz)  # noqa: DTZ001
    rec = Recurrence(rrules=[Rule(freq=WEEKLY)])

    event = event_factory(
        site=django_site1,
        title="Weekly",
        duration=45,
        dtstart=base_start,
        recurrences=rec,
    )

    EventInCalendar.objects.create(
        event=event,
        calendar=cal,
        status=EventInCalendar.Status.PUBLISHED,
    )

    # Move the Jan 1 occurrence to Jan 3.
    moved_start = timezone.make_aware(datetime(2026, 1, 3, 10, 0), tz)  # noqa: DTZ001
    EventOccurrenceOverride.objects.create(
        event=event,
        occurrence_start=base_start,
        new_start=moved_start,
    )

    window_start, window_end = bounds_from_day_range(date(2026, 1, 3), date(2026, 1, 4))

    occs = occurrences_for_calendar_between(
        cal,
        window_start,
        window_end,
    )

    assert len(occs) == 1
    occ = occs[0]
    assert occ.start == moved_start
    assert occ.end == moved_start + timedelta(minutes=45)
    assert occ.override is not None
    assert occ.override.occurrence_start == base_start


@pytest.mark.django_db
def test_occurrences_override_duration_changes_end(django_site1, event_factory):
    """new_duration on override should replace the event's default duration."""
    tz = timezone.get_current_timezone()
    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")

    start_dt = timezone.make_aware(datetime(2026, 2, 10, 10, 0), tz)  # noqa: DTZ001
    event = event_factory(
        site=django_site1,
        title="Concert",
        duration=60,
        dtstart=start_dt,
        recurrences=Recurrence(rdates=[start_dt]),
    )

    EventInCalendar.objects.create(
        event=event,
        calendar=cal,
        status=EventInCalendar.Status.PUBLISHED,
    )

    EventOccurrenceOverride.objects.create(
        event=event,
        occurrence_start=start_dt,
        new_duration=120,
    )

    window_start, window_end = bounds_from_day_range(
        date(2026, 2, 10),
        date(2026, 2, 11),
    )
    occs = occurrences_for_calendar_between(
        cal,
        window_start,
        window_end,
    )

    assert len(occs) == 1
    assert occs[0].end == start_dt + timedelta(minutes=120)


@pytest.mark.django_db
def test_occurrences_override_title_and_location(django_site1, event_factory):
    """title_override and location_override should replace base event fields."""
    tz = timezone.get_current_timezone()
    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")

    start_dt = timezone.make_aware(datetime(2026, 2, 10, 10, 0), tz)  # noqa: DTZ001
    event = event_factory(
        site=django_site1,
        title="Original Title",
        duration=60,
        dtstart=start_dt,
        recurrences=Recurrence(rdates=[start_dt]),
        location="Original Location",
    )

    EventInCalendar.objects.create(
        event=event,
        calendar=cal,
        status=EventInCalendar.Status.PUBLISHED,
    )

    EventOccurrenceOverride.objects.create(
        event=event,
        occurrence_start=start_dt,
        title_override="New Title",
        location_override="New Location",
    )

    window_start, window_end = bounds_from_day_range(
        date(2026, 2, 10),
        date(2026, 2, 11),
    )
    occs = occurrences_for_calendar_between(
        cal,
        window_start,
        window_end,
    )

    assert len(occs) == 1
    assert occs[0].title == "New Title"
    assert occs[0].location == "New Location"


@pytest.mark.django_db
def test_occurrences_override_move_outside_window_excludes_occurrence(
    django_site1,
    event_factory,
):
    """An occurrence moved outside the query window should not appear."""
    tz = timezone.get_current_timezone()
    cal = Calendar.objects.create(site=django_site1, name="Meetings", slug="meetings")

    base_start = timezone.make_aware(datetime(2026, 2, 10, 10, 0), tz)  # noqa: DTZ001
    event = event_factory(
        site=django_site1,
        title="Meeting",
        duration=60,
        dtstart=base_start,
        recurrences=Recurrence(rdates=[base_start]),
    )

    EventInCalendar.objects.create(
        event=event,
        calendar=cal,
        status=EventInCalendar.Status.PUBLISHED,
    )

    # Move the Feb occurrence to March — outside the window we'll query.
    moved_start = timezone.make_aware(datetime(2026, 3, 10, 10, 0), tz)  # noqa: DTZ001
    EventOccurrenceOverride.objects.create(
        event=event,
        occurrence_start=base_start,
        new_start=moved_start,
    )

    window_start, window_end = bounds_from_day_range(
        date(2026, 2, 10),
        date(2026, 2, 11),
    )
    occs = occurrences_for_calendar_between(
        cal,
        window_start,
        window_end,
    )

    assert occs == []


# ---------------------------------------------------------------------------
# Occurrences that start before the window and run into it
# ---------------------------------------------------------------------------


def _published(cal, event):
    EventInCalendar.objects.create(
        event=event,
        calendar=cal,
        status=EventInCalendar.Status.PUBLISHED,
    )


def _day(day):
    return bounds_from_day_range(date(2026, 2, day), date(2026, 2, day + 1))


@pytest.mark.django_db
def test_an_overnight_event_shows_on_the_next_day(django_site1, event_factory):
    tz = timezone.get_current_timezone()
    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
    start_dt = timezone.make_aware(datetime(2026, 2, 10, 23, 0), tz)  # noqa: DTZ001
    _published(cal, event_factory(site=django_site1, dtstart=start_dt, duration=120))

    occs = occurrences_for_calendar_between(cal, *_day(11))

    assert [occ.start for occ in occs] == [start_dt]


@pytest.mark.django_db
def test_a_multi_day_event_shows_on_its_last_day(django_site1, event_factory):
    tz = timezone.get_current_timezone()
    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
    start_dt = timezone.make_aware(datetime(2026, 2, 9, 9, 0), tz)  # noqa: DTZ001
    three_days = 3 * 24 * 60
    _published(cal, event_factory(site=django_site1, dtstart=start_dt, duration=three_days))

    occs = occurrences_for_calendar_between(cal, *_day(12))

    assert [occ.start for occ in occs] == [start_dt]


@pytest.mark.django_db
def test_a_recurring_overnight_event_shows_the_occurrence_that_spills_over(
    django_site1,
    event_factory,
):
    tz = timezone.get_current_timezone()
    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
    first = timezone.make_aware(datetime(2026, 2, 3, 23, 0), tz)  # noqa: DTZ001
    _published(
        cal,
        event_factory(
            site=django_site1,
            dtstart=first,
            duration=120,
            recurrences=Recurrence(rrules=[Rule(freq=WEEKLY)]),
        ),
    )

    occs = occurrences_for_calendar_between(cal, *_day(11))

    second = timezone.make_aware(datetime(2026, 2, 10, 23, 0), tz)  # noqa: DTZ001
    assert [occ.start for occ in occs] == [second]


@pytest.mark.django_db
def test_an_event_ending_at_the_window_start_is_left_out(django_site1, event_factory):
    tz = timezone.get_current_timezone()
    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
    start_dt = timezone.make_aware(datetime(2026, 2, 10, 22, 0), tz)  # noqa: DTZ001
    _published(cal, event_factory(site=django_site1, dtstart=start_dt, duration=120))

    assert occurrences_for_calendar_between(cal, *_day(11)) == []


@pytest.mark.django_db
def test_an_occurrence_moved_to_run_into_the_window_shows(django_site1, event_factory):
    tz = timezone.get_current_timezone()
    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
    base_start = timezone.make_aware(datetime(2026, 2, 13, 10, 0), tz)  # noqa: DTZ001
    event = event_factory(site=django_site1, dtstart=base_start, duration=120)
    _published(cal, event)
    moved_start = timezone.make_aware(datetime(2026, 2, 10, 23, 0), tz)  # noqa: DTZ001
    EventOccurrenceOverride.objects.create(
        event=event,
        occurrence_start=base_start,
        new_start=moved_start,
    )

    occs = occurrences_for_calendar_between(cal, *_day(11))

    assert [occ.start for occ in occs] == [moved_start]


# ---------------------------------------------------------------------------
# bounds_from_context error paths
# ---------------------------------------------------------------------------


def test_bounds_from_context_empty_raises():
    with pytest.raises(ValueError, match="context must not be empty"):
        bounds_from_context({})


def test_bounds_from_context_unsupported_shape_raises():
    with pytest.raises(ValueError, match="Unsupported context shape"):
        bounds_from_context({"other_key": "value"})


def test_bounds_from_context_yearly_empty_days_raises():
    ctx = {"months": [{"month": 1}, {"month": 12}]}
    with pytest.raises(
        ValueError,
        match="yearly context months must include day grids",
    ):
        bounds_from_context(ctx)
