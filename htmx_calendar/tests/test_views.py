from datetime import date
from datetime import datetime
from datetime import timedelta
from http import HTTPStatus
from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.utils import override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from recurrence import Recurrence
from recurrence import Rule
from recurrence import WEEKLY

from htmx_calendar.forms import EVENT_TYPE_ONE_OFF
from htmx_calendar.forms import EVENT_TYPE_RECURRENT
from htmx_calendar.models import Calendar
from htmx_calendar.models import Event
from htmx_calendar.models import EventCategory
from htmx_calendar.models import EventInCalendar
from htmx_calendar.services import occurrences_for_calendar_between

FEBRUARY = 2
WEEKS_IN_WINDOW = 3
GRANT_ALL = "htmx_calendar.tests.permission_checks.grant_all"
GRANT_ADD_ONLY = "htmx_calendar.tests.permission_checks.grant_add_only"


@pytest.mark.django_db
@override_settings(SITE_ID=1)
def test_daily_view_renders_page_template_for_non_htmx(client, django_site1):
    with override_settings(SITE_ID=django_site1.id):
        cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")

        url = reverse(
            "htmx_calendar:daily",
            kwargs={"calendar_slug": cal.slug, "year": 2026, "month": 2, "day": 10},
        )
        resp = client.get(url)

    assert resp.status_code == HTTPStatus.OK
    assert any(t.name == "htmx_calendar/daily_calendar.html" for t in resp.templates)


@pytest.mark.django_db
@override_settings(SITE_ID=1)
def test_daily_view_renders_grid_template_for_htmx(client, django_site1):
    with override_settings(SITE_ID=django_site1.id):
        cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")

        url = reverse(
            "htmx_calendar:daily",
            kwargs={"calendar_slug": cal.slug, "year": 2026, "month": 2, "day": 10},
        )
        resp = client.get(url, HTTP_HX_REQUEST="true")

    assert resp.status_code == HTTPStatus.OK
    assert any(t.name == "components/daily_grid.html" for t in resp.templates)


@pytest.mark.django_db
@override_settings(SITE_ID=1)
def test_daily_view_enriches_day_with_occurrences(client, django_site1, event_factory):
    tz = timezone.get_current_timezone()

    with override_settings(SITE_ID=django_site1.id):
        cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")

        start_dt = timezone.make_aware(datetime(2026, 2, 10, 10, 0), tz)  # noqa: DTZ001
        event = event_factory(
            site=django_site1,
            title="Concert",
            duration=90,
            dtstart=start_dt,
            recurrences=Recurrence(rdates=[start_dt]),
        )

        membership = EventInCalendar.objects.create(
            event=event,
            calendar=cal,
            status=EventInCalendar.Status.PUBLISHED,
        )

        url = reverse(
            "htmx_calendar:daily",
            kwargs={"calendar_slug": cal.slug, "year": 2026, "month": 2, "day": 10},
        )
        resp = client.get(url)

    assert resp.status_code == HTTPStatus.OK

    ctx = resp.context
    if hasattr(ctx, "flatten"):
        ctx = ctx.flatten()

    days = ctx["days"]
    assert len(days) == 1
    assert days[0]["date"].isoformat() == "2026-02-10"
    assert "events" in days[0]
    assert len(days[0]["events"]) == 1

    occ = days[0]["events"][0]
    assert occ.event.id == event.id
    assert occ.membership.id == membership.id
    assert occ.title == "Concert"


@pytest.mark.django_db
@override_settings(SITE_ID=1)
def test_monthly_view_renders_page_template_for_non_htmx(client, django_site1):
    # Ensure get_current_site() resolves to django_site1
    with override_settings(SITE_ID=django_site1.id):
        cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")

        url = reverse(
            "htmx_calendar:monthly",
            kwargs={"calendar_slug": cal.slug, "year": 2026, "month": 2},
        )
        resp = client.get(url)

    assert resp.status_code == HTTPStatus.OK
    # Non-HTMX should render the full page template
    assert any(t.name == "htmx_calendar/monthly_calendar.html" for t in resp.templates)


@pytest.mark.django_db
@override_settings(SITE_ID=1)
def test_monthly_view_renders_grid_template_for_htmx(client, django_site1):
    with override_settings(SITE_ID=django_site1.id):
        cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")

        url = reverse(
            "htmx_calendar:monthly",
            kwargs={"calendar_slug": cal.slug, "year": 2026, "month": 2},
        )
        resp = client.get(url, HTTP_HX_REQUEST="true")

    assert resp.status_code == HTTPStatus.OK

    # With django-htmx middleware installed, request.htmx should be True and we should
    # render the grid fragment.
    assert any(t.name == "components/monthly_grid.html" for t in resp.templates)


@pytest.mark.django_db
@override_settings(SITE_ID=1)
def test_monthly_view_enriches_days_with_occurrences(
    client,
    django_site1,
    event_factory,
):
    tz = timezone.get_current_timezone()

    with override_settings(SITE_ID=django_site1.id):
        cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")

        start_dt = timezone.make_aware(datetime(2026, 2, 10, 10, 0), tz)  # noqa: DTZ001
        event = event_factory(
            site=django_site1,
            title="Concert",
            duration=90,
            dtstart=start_dt,
            recurrences=Recurrence(rdates=[start_dt]),
        )

        membership = EventInCalendar.objects.create(
            event=event,
            calendar=cal,
            status=EventInCalendar.Status.PUBLISHED,
        )

        cat = EventCategory.objects.create(calendar=cal, name="Concert", slug="concert")
        membership.categories.add(cat)

        url = reverse(
            "htmx_calendar:monthly",
            kwargs={"calendar_slug": cal.slug, "year": 2026, "month": 2},
        )
        resp = client.get(url)

    assert resp.status_code == HTTPStatus.OK

    # The view should provide days in context and attach occurrences under day["events"]
    ctx = resp.context
    # Django test client can provide a list-like context; normalize to dict
    if hasattr(ctx, "flatten"):
        ctx = ctx.flatten()

    days = ctx["days"]
    day_2026_02_10 = next(d for d in days if d["date"].isoformat() == "2026-02-10")

    assert "events" in day_2026_02_10
    assert len(day_2026_02_10["events"]) == 1

    occ = day_2026_02_10["events"][0]
    assert occ.event.id == event.id
    assert occ.membership.id == membership.id
    assert occ.title == "Concert"
    assert occ.status == EventInCalendar.Status.PUBLISHED


@pytest.mark.django_db
@override_settings(SITE_ID=1)
def test_weekly_view_renders_page_template_for_non_htmx(client, django_site1):
    with override_settings(SITE_ID=django_site1.id):
        cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")

        # ISO week for 2026-02-10
        week = date(2026, 2, 10).isocalendar().week

        url = reverse(
            "htmx_calendar:weekly",
            kwargs={"calendar_slug": cal.slug, "year": 2026, "week": week},
        )
        resp = client.get(url)

    assert resp.status_code == HTTPStatus.OK
    assert any(t.name == "htmx_calendar/weekly_calendar.html" for t in resp.templates)


@pytest.mark.django_db
@override_settings(SITE_ID=1)
def test_weekly_view_renders_grid_template_for_htmx(client, django_site1):
    with override_settings(SITE_ID=django_site1.id):
        cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")

        week = date(2026, 2, 10).isocalendar().week

        url = reverse(
            "htmx_calendar:weekly",
            kwargs={"calendar_slug": cal.slug, "year": 2026, "week": week},
        )
        resp = client.get(url, HTTP_HX_REQUEST="true")

    assert resp.status_code == HTTPStatus.OK
    assert any(t.name == "components/weekly_grid.html" for t in resp.templates)


@pytest.mark.django_db
@override_settings(SITE_ID=1)
def test_weekly_view_enriches_days_with_occurrences(
    client,
    django_site1,
    event_factory,
):
    tz = timezone.get_current_timezone()

    with override_settings(SITE_ID=django_site1.id):
        cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")

        start_dt = timezone.make_aware(datetime(2026, 2, 10, 10, 0), tz)  # noqa: DTZ001
        event = event_factory(
            site=django_site1,
            title="Concert",
            duration=90,
            dtstart=start_dt,
            recurrences=Recurrence(rdates=[start_dt]),
        )

        membership = EventInCalendar.objects.create(
            event=event,
            calendar=cal,
            status=EventInCalendar.Status.PUBLISHED,
        )

        iso = start_dt.date().isocalendar()
        url = reverse(
            "htmx_calendar:weekly",
            kwargs={"calendar_slug": cal.slug, "year": iso.year, "week": iso.week},
        )
        resp = client.get(url)

    assert resp.status_code == HTTPStatus.OK

    ctx = resp.context
    if hasattr(ctx, "flatten"):
        ctx = ctx.flatten()

    days = ctx["days"]
    day_2026_02_10 = next(d for d in days if d["date"].isoformat() == "2026-02-10")

    assert "events" in day_2026_02_10
    assert len(day_2026_02_10["events"]) == 1

    occ = day_2026_02_10["events"][0]
    assert occ.event.id == event.id
    assert occ.membership.id == membership.id
    assert occ.title == "Concert"


@pytest.mark.django_db
@override_settings(SITE_ID=1)
def test_yearly_view_renders_page_template_for_non_htmx(client, django_site1):
    with override_settings(SITE_ID=django_site1.id):
        cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")

        url = reverse(
            "htmx_calendar:yearly",
            kwargs={"calendar_slug": cal.slug, "year": 2026},
        )
        resp = client.get(url)

    assert resp.status_code == HTTPStatus.OK
    assert any(t.name == "htmx_calendar/yearly_calendar.html" for t in resp.templates)


@pytest.mark.django_db
@override_settings(SITE_ID=1)
def test_yearly_view_renders_grid_template_for_htmx(client, django_site1):
    with override_settings(SITE_ID=django_site1.id):
        cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")

        url = reverse(
            "htmx_calendar:yearly",
            kwargs={"calendar_slug": cal.slug, "year": 2026},
        )
        resp = client.get(url, HTTP_HX_REQUEST="true")

    assert resp.status_code == HTTPStatus.OK
    assert any(t.name == "components/yearly_grid.html" for t in resp.templates)


@pytest.mark.django_db
@override_settings(SITE_ID=1)
def test_yearly_view_enriches_month_grids_with_occurrences(
    client,
    django_site1,
    event_factory,
):
    tz = timezone.get_current_timezone()

    with override_settings(SITE_ID=django_site1.id):
        cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")

        start_dt = timezone.make_aware(datetime(2026, 2, 10, 10, 0), tz)  # noqa: DTZ001
        event = event_factory(
            site=django_site1,
            title="Concert",
            duration=90,
            dtstart=start_dt,
            recurrences=Recurrence(rdates=[start_dt]),
        )

        membership = EventInCalendar.objects.create(
            event=event,
            calendar=cal,
            status=EventInCalendar.Status.PUBLISHED,
        )

        url = reverse(
            "htmx_calendar:yearly",
            kwargs={"calendar_slug": cal.slug, "year": 2026},
        )
        resp = client.get(url)

    assert resp.status_code == HTTPStatus.OK

    ctx = resp.context
    if hasattr(ctx, "flatten"):
        ctx = ctx.flatten()

    months = ctx["months"]
    feb = next(m for m in months if m["month"] == FEBRUARY)
    day_2026_02_10 = next(
        d for d in feb["days"] if d["date"].isoformat() == "2026-02-10"
    )

    assert "events" in day_2026_02_10
    assert len(day_2026_02_10["events"]) == 1

    occ = day_2026_02_10["events"][0]
    assert occ.event.id == event.id
    assert occ.membership.id == membership.id
    assert occ.title == "Concert"


# ---------------------------------------------------------------------------
# add_event_view
# ---------------------------------------------------------------------------


@pytest.mark.django_db
@override_settings(SITE_ID=1)
def test_add_event_view_get_returns_modal_form(client, site_editor, django_site1):
    client.force_login(site_editor(django_site1))
    with override_settings(SITE_ID=django_site1.id):
        cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
        url = reverse("htmx_calendar:add_event", kwargs={"calendar_slug": cal.slug})
        resp = client.get(url)

    assert resp.status_code == HTTPStatus.OK
    assert any(t.name == "htmx_calendar/modal_form.html" for t in resp.templates)


@pytest.mark.django_db
@override_settings(SITE_ID=1)
def test_add_event_view_post_creates_event(client, site_editor, django_site1):
    client.force_login(site_editor(django_site1))
    with override_settings(SITE_ID=django_site1.id):
        cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
        url = reverse("htmx_calendar:add_event", kwargs={"calendar_slug": cal.slug})
        resp = client.post(
            url,
            data={
                "event_type": EVENT_TYPE_ONE_OFF,
                "title": "New Event",
                "dtstart": "2026-03-01T09:00",
                "duration": 60,
            },
        )

    assert resp.status_code == HTTPStatus.NO_CONTENT
    assert Event.objects.filter(title="New Event", site=django_site1).exists()


@pytest.mark.django_db
@override_settings(SITE_ID=1)
def test_add_event_view_post_invalid_rerenders_form(client, site_editor, django_site1):
    client.force_login(site_editor(django_site1))
    with override_settings(SITE_ID=django_site1.id):
        cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
        url = reverse("htmx_calendar:add_event", kwargs={"calendar_slug": cal.slug})
        resp = client.post(url, data={"event_type": EVENT_TYPE_ONE_OFF})

    assert resp.status_code == HTTPStatus.OK
    assert any(t.name == "htmx_calendar/modal_form.html" for t in resp.templates)
    assert not Event.objects.filter(site=django_site1).exists()


@pytest.mark.django_db
@override_settings(SITE_ID=1)
def test_add_event_view_post_unavailability_creates_event(
    client,
    site_editor,
    django_site1,
):
    client.force_login(site_editor(django_site1))
    with override_settings(SITE_ID=django_site1.id):
        cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
        url = reverse("htmx_calendar:add_event", kwargs={"calendar_slug": cal.slug})
        resp = client.post(
            url,
            data={
                "event_type": EVENT_TYPE_ONE_OFF,
                "title": "Non-disponible",
                "dtstart": "2026-03-01T09:00",
                "duration": 60,
                "unavailability": True,
            },
        )

    assert resp.status_code == HTTPStatus.NO_CONTENT
    event = Event.objects.get(site=django_site1)
    assert event.unavailability is True


@pytest.mark.django_db
@override_settings(SITE_ID=1)
def test_add_event_view_get_wrong_slug_returns_404(client, site_editor, django_site1):
    client.force_login(site_editor(django_site1))
    with override_settings(SITE_ID=django_site1.id):
        url = reverse(
            "htmx_calendar:add_event",
            kwargs={"calendar_slug": "no-such-calendar"},
        )
        resp = client.get(url)

    assert resp.status_code == HTTPStatus.NOT_FOUND


# ---------------------------------------------------------------------------
# Default / partial URL args
# ---------------------------------------------------------------------------


@pytest.mark.django_db
@override_settings(SITE_ID=1)
def test_monthly_view_default_args_returns_200(client, django_site1):
    """Monthly view without year/month args defaults to the current month."""
    with override_settings(SITE_ID=django_site1.id):
        cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
        url = reverse("htmx_calendar:monthly", kwargs={"calendar_slug": cal.slug})
        resp = client.get(url)

    assert resp.status_code == HTTPStatus.OK


@pytest.mark.django_db
@override_settings(SITE_ID=1)
def test_monthly_view_partial_url_returns_404(client, django_site1):
    """A URL with year but no month does not match any pattern → 404."""
    with override_settings(SITE_ID=django_site1.id):
        cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
        resp = client.get(f"/cal/{cal.slug}/monthly/2026/")

    assert resp.status_code == HTTPStatus.NOT_FOUND


# ---------------------------------------------------------------------------
# Site isolation
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_monthly_view_site_isolation_returns_404(client, django_site1, django_site2):
    """A calendar belonging to site1 must not be visible from site2."""
    with override_settings(SITE_ID=django_site1.id):
        cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")

    url = reverse(
        "htmx_calendar:monthly",
        kwargs={"calendar_slug": cal.slug, "year": 2026, "month": FEBRUARY},
    )
    with override_settings(SITE_ID=django_site2.id):
        resp = client.get(url)

    assert resp.status_code == HTTPStatus.NOT_FOUND


# ---------------------------------------------------------------------------
# Permission tests
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_add_event_view_redirects_anonymous(client, site):
    """Anonymous users are redirected to the login page."""
    with override_settings(SITE_ID=site.id):
        cal = Calendar.objects.create(site=site, name="Test Cal", slug="test-cal")
        url = reverse("htmx_calendar:add_event", kwargs={"calendar_slug": cal.slug})
        resp = client.get(url)
    assert resp.status_code == HTTPStatus.FOUND
    assert "/accounts/login/" in resp["Location"]


@pytest.mark.django_db
def test_add_event_view_returns_403_for_non_staff(client, site, regular_user):
    """Non-staff authenticated users receive a 403 Forbidden."""
    client.force_login(regular_user)
    with override_settings(SITE_ID=site.id):
        cal = Calendar.objects.create(site=site, name="Test Cal", slug="test-cal2")
        url = reverse("htmx_calendar:add_event", kwargs={"calendar_slug": cal.slug})
        resp = client.get(url)
    assert resp.status_code == HTTPStatus.FORBIDDEN


@pytest.mark.django_db
def test_add_event_view_allows_staff(client, site, staff_user):
    """Staff users can access the add event form."""
    client.force_login(staff_user)
    with override_settings(SITE_ID=site.id):
        cal = Calendar.objects.create(site=site, name="Test Cal", slug="test-cal3")
        url = reverse("htmx_calendar:add_event", kwargs={"calendar_slug": cal.slug})
        resp = client.get(url)
    assert resp.status_code == HTTPStatus.OK


# ---------------------------------------------------------------------------
# add_event_view: recurrence, status, photo
# ---------------------------------------------------------------------------


def _one_off_data(title):
    return {
        "event_type": EVENT_TYPE_ONE_OFF,
        "title": title,
        "dtstart": "2026-03-02T10:00",
        "duration": 60,
    }


def _png_upload(name="photo.png"):
    buffer = BytesIO()
    Image.new("RGB", (2, 2)).save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def _post_add_event(client, calendar, data):
    with override_settings(SITE_ID=calendar.site_id):
        url = reverse("htmx_calendar:add_event", kwargs={"calendar_slug": calendar.slug})
        return client.post(url, data=data)


@pytest.mark.django_db
def test_add_event_view_post_recurrent_stores_rule(client, calendar, staff_user):
    """A recurring event keeps its rule and expands to one occurrence a week."""
    client.force_login(staff_user)
    data = {
        **_one_off_data("Weekly workshop"),
        "event_type": EVENT_TYPE_RECURRENT,
        "recurrences": "RRULE:FREQ=WEEKLY",
    }

    resp = _post_add_event(client, calendar, data)

    assert resp.status_code == HTTPStatus.NO_CONTENT
    event = Event.objects.get(title="Weekly workshop")
    assert len(event.recurrences.rrules) == 1
    tz = timezone.get_current_timezone()
    window_start = timezone.make_aware(datetime(2026, 3, 1), tz)  # noqa: DTZ001
    window_end = window_start + timedelta(weeks=WEEKS_IN_WINDOW)
    occurrences = occurrences_for_calendar_between(calendar, window_start, window_end)
    assert len(occurrences) == WEEKS_IN_WINDOW


@pytest.mark.django_db
def test_add_event_view_publishes_when_user_may_publish(
    client,
    calendar,
    regular_user,
    settings,
):
    """Publishing follows the permission check, not the user's staff status."""
    settings.CALENDRIER_PERMISSION_CHECK = GRANT_ALL
    client.force_login(regular_user)

    resp = _post_add_event(client, calendar, _one_off_data("By an editor"))

    assert resp.status_code == HTTPStatus.NO_CONTENT
    membership = EventInCalendar.objects.get(event__title="By an editor")
    assert membership.status == EventInCalendar.Status.PUBLISHED


@pytest.mark.django_db
def test_add_event_view_is_pending_when_user_may_not_publish(
    client,
    calendar,
    regular_user,
    settings,
):
    settings.CALENDRIER_PERMISSION_CHECK = GRANT_ADD_ONLY
    client.force_login(regular_user)

    resp = _post_add_event(client, calendar, _one_off_data("Needs review"))

    assert resp.status_code == HTTPStatus.NO_CONTENT
    membership = EventInCalendar.objects.get(event__title="Needs review")
    assert membership.status == EventInCalendar.Status.PENDING


@pytest.mark.django_db
def test_add_event_view_post_stores_photo(
    client,
    calendar,
    staff_user,
    settings,
    tmp_path,
):
    settings.MEDIA_ROOT = str(tmp_path)
    client.force_login(staff_user)
    data = {**_one_off_data("With photo"), "photo": _png_upload()}

    resp = _post_add_event(client, calendar, data)

    assert resp.status_code == HTTPStatus.NO_CONTENT
    event = Event.objects.get(title="With photo")
    assert event.photo.name.startswith("events/")


# ---------------------------------------------------------------------------
# edit_event_view / delete_event_view
# ---------------------------------------------------------------------------


def _linked_event(
    event_factory,
    calendar,
    status=EventInCalendar.Status.PUBLISHED,
    **kwargs,
):
    event = event_factory(site=calendar.site, **kwargs)
    EventInCalendar.objects.create(event=event, calendar=calendar, status=status)
    return event


def _event_url(name, calendar, event):
    return reverse(
        f"htmx_calendar:{name}",
        kwargs={"calendar_slug": calendar.slug, "event_pk": event.pk},
    )


@pytest.mark.django_db
def test_edit_event_view_post_returns_403_without_permission(
    client,
    calendar,
    regular_user,
    event_factory,
):
    event = _linked_event(event_factory, calendar, title="Original")
    client.force_login(regular_user)

    with override_settings(SITE_ID=calendar.site_id):
        resp = client.post(
            _event_url("edit_event", calendar, event),
            data=_one_off_data("Hijacked"),
        )

    assert resp.status_code == HTTPStatus.FORBIDDEN
    event.refresh_from_db()
    assert event.title == "Original"


@pytest.mark.django_db
def test_delete_event_view_deletes_event(client, calendar, staff_user, event_factory):
    event = _linked_event(event_factory, calendar)
    client.force_login(staff_user)

    with override_settings(SITE_ID=calendar.site_id):
        resp = client.post(_event_url("delete_event", calendar, event))

    assert resp.status_code == HTTPStatus.NO_CONTENT
    assert not Event.objects.filter(pk=event.pk).exists()


@pytest.mark.django_db
def test_delete_event_view_returns_403_without_permission(
    client,
    calendar,
    regular_user,
    event_factory,
):
    event = _linked_event(event_factory, calendar)
    client.force_login(regular_user)

    with override_settings(SITE_ID=calendar.site_id):
        resp = client.post(_event_url("delete_event", calendar, event))

    assert resp.status_code == HTTPStatus.FORBIDDEN
    assert Event.objects.filter(pk=event.pk).exists()


@pytest.mark.django_db
def test_delete_event_view_returns_404_for_event_in_other_calendar(
    client,
    calendar,
    staff_user,
    event_factory,
):
    other = Calendar.objects.create(site=calendar.site, name="Other", slug="other")
    event = _linked_event(event_factory, other)
    client.force_login(staff_user)

    with override_settings(SITE_ID=calendar.site_id):
        resp = client.post(_event_url("delete_event", calendar, event))

    assert resp.status_code == HTTPStatus.NOT_FOUND
    assert Event.objects.filter(pk=event.pk).exists()


# ---------------------------------------------------------------------------
# event_detail_view
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_event_detail_view_shows_published_event_to_anonymous(
    client,
    calendar,
    event_factory,
):
    event = _linked_event(event_factory, calendar, title="Open workshop")

    with override_settings(SITE_ID=calendar.site_id):
        resp = client.get(_event_url("event_detail", calendar, event))

    assert resp.status_code == HTTPStatus.OK
    assert any(t.name == "htmx_calendar/event_detail.html" for t in resp.templates)
    assert resp.context["can_edit"] is False
    assert "Open workshop" in resp.content.decode()


@pytest.mark.django_db
def test_event_detail_view_hides_unpublished_event_from_anonymous(
    client,
    calendar,
    event_factory,
):
    event = _linked_event(
        event_factory,
        calendar,
        status=EventInCalendar.Status.PENDING,
    )

    with override_settings(SITE_ID=calendar.site_id):
        resp = client.get(_event_url("event_detail", calendar, event))

    assert resp.status_code == HTTPStatus.NOT_FOUND


@pytest.mark.django_db
def test_event_detail_view_shows_unpublished_event_to_editor(
    client,
    calendar,
    staff_user,
    event_factory,
):
    event = _linked_event(
        event_factory,
        calendar,
        status=EventInCalendar.Status.PENDING,
    )
    client.force_login(staff_user)

    with override_settings(SITE_ID=calendar.site_id):
        resp = client.get(_event_url("event_detail", calendar, event))

    assert resp.status_code == HTTPStatus.OK
    assert resp.context["can_edit"] is True


@pytest.mark.django_db
def test_event_detail_view_returns_404_from_other_site(
    client,
    calendar,
    other_site,
    event_factory,
):
    event = _linked_event(event_factory, calendar)

    with override_settings(SITE_ID=other_site.id):
        resp = client.get(_event_url("event_detail", calendar, event))

    assert resp.status_code == HTTPStatus.NOT_FOUND


@pytest.mark.django_db
def test_event_detail_view_uses_clicked_occurrence_start(
    client,
    calendar,
    event_factory,
):
    tz = timezone.get_current_timezone()
    first = timezone.make_aware(datetime(2026, 3, 2, 10, 0), tz)  # noqa: DTZ001
    second = first + timedelta(weeks=1)
    event = _linked_event(
        event_factory,
        calendar,
        dtstart=first,
        recurrences=Recurrence(rrules=[Rule(WEEKLY)]),
    )

    with override_settings(SITE_ID=calendar.site_id):
        resp = client.get(
            _event_url("event_detail", calendar, event),
            data={"start": second.isoformat()},
        )

    assert resp.status_code == HTTPStatus.OK
    assert resp.context["start"] == second
    assert resp.context["end"] == second + timedelta(minutes=event.duration)


@pytest.mark.django_db
def test_event_detail_view_ignores_invalid_start(client, calendar, event_factory):
    event = _linked_event(event_factory, calendar)

    with override_settings(SITE_ID=calendar.site_id):
        resp = client.get(
            _event_url("event_detail", calendar, event),
            data={"start": "not-a-date"},
        )

    assert resp.status_code == HTTPStatus.OK
    assert resp.context["start"] == event.dtstart
