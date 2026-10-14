from datetime import datetime

import pytest
from django.contrib.auth import get_user_model
from django.contrib.sites.models import Site
from django.utils import timezone
from recurrence import WEEKLY
from recurrence import Recurrence
from recurrence import Rule

from htmx_calendar.models import EventInCalendar

User = get_user_model()


@pytest.fixture
def django_site1(db):
    return Site.objects.create(domain="site1.com", name="Site 1")


@pytest.fixture
def django_site2(db):
    return Site.objects.create(domain="site2.com", name="Site 2")


@pytest.fixture
def site_editor(db):
    """Return a factory that creates a staff user scoped to the given site."""

    def _make(site):  # noqa: ARG001
        return User.objects.create_user(
            username=f"editor_{site.id}",
            password="pass",
            is_staff=True,
            is_active=True,
        )

    return _make


@pytest.fixture
def site(db):
    site, _ = Site.objects.get_or_create(
        id=1, defaults={"domain": "testsite.com", "name": "Test Site"}
    )
    return site


@pytest.fixture
def other_site(db):
    return Site.objects.create(domain="other.com", name="Other Site")


@pytest.fixture
def calendar(db, site):
    from htmx_calendar.models import Calendar

    return Calendar.objects.create(site=site, name="Test Calendar", slug="test-calendar")


@pytest.fixture
def staff_user(db):
    return User.objects.create_user(
        username="staff",
        password="pass",
        is_staff=True,
        is_active=True,
    )


@pytest.fixture
def regular_user(db):
    return User.objects.create_user(
        username="regular",
        password="pass",
        is_staff=False,
        is_active=True,
    )


@pytest.fixture
def event_factory(db):
    def _make(
        *,
        site,
        title="Test event",
        dtstart=None,
        duration=60,
        recurrences=None,
        location="",
        description="",
        **kwargs,
    ):
        from recurrence import Recurrence

        from htmx_calendar.models import Event

        tz = timezone.get_current_timezone()
        if dtstart is None:
            dtstart = timezone.now().astimezone(tz)
        if recurrences is None:
            recurrences = Recurrence(rdates=[dtstart])
        return Event.objects.create(
            site=site,
            title=title,
            dtstart=dtstart,
            duration=duration,
            recurrences=recurrences,
            location=location,
            description=description,
            **kwargs,
        )

    return _make


@pytest.fixture
def populated_calendar(calendar, event_factory):
    """The test calendar with a busy day, a timed event, an unavailability
    and a weekly series, all in March 2026."""
    tz = timezone.get_current_timezone()

    def add(day, hour, **kwargs):
        start = timezone.make_aware(datetime(2026, 3, day, hour, 0), tz)  # noqa: DTZ001
        event = event_factory(site=calendar.site, dtstart=start, **kwargs)
        EventInCalendar.objects.create(
            event=event,
            calendar=calendar,
            status=EventInCalendar.Status.PUBLISHED,
        )

    add(10, 9, title="Alpha")
    add(10, 11, title="Beta", show_time=True)
    add(10, 14, title="Gamma")
    add(12, 9, title="Closed", unavailability=True)
    add(3, 10, title="Weekly", recurrences=Recurrence(rrules=[Rule(WEEKLY)]))
    return calendar
