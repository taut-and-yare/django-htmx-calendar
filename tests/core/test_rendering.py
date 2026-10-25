import re
from datetime import datetime
from http import HTTPStatus

import pytest
from django.urls import reverse
from django.utils import timezone

from tests.core.helpers import linked_event

VIEWS = {
    "monthly": {"year": 2026, "month": 3},
    "weekly": {"year": 2026, "week": 11},
    "daily": {"year": 2026, "month": 3, "day": 10},
    "yearly": {"year": 2026},
}
# The yearly view shows day numbers only, so it is checked by a month name.
EXPECTED_TEXT = {
    "monthly": "Alpha",
    "weekly": "Alpha",
    "daily": "Alpha",
    "yearly": "March",
}


def _get(client, calendar, mode, *, fragment):
    url = reverse(
        f"htmx_calendar:{mode}",
        kwargs={"calendar_slug": calendar.slug, **VIEWS[mode]},
    )
    headers = {"HTTP_HX_REQUEST": "true"} if fragment else {}
    return client.get(url, **headers)


@pytest.mark.django_db
@pytest.mark.parametrize("mode", sorted(VIEWS))
@pytest.mark.parametrize("fragment", [False, True], ids=["page", "fragment"])
def test_view_renders_its_components(client, populated_calendar, mode, fragment):
    resp = _get(client, populated_calendar, mode, fragment=fragment)

    assert resp.status_code == HTTPStatus.OK
    body = resp.content.decode()
    assert f'id="{populated_calendar.slug}-{mode}-grid"' in body
    assert EXPECTED_TEXT[mode] in body
    assert "<c-" not in body
    assert "{%" not in body
    assert "{{" not in body


@pytest.mark.django_db
@pytest.mark.parametrize("mode", sorted(VIEWS))
def test_page_carries_the_dialog_and_the_stylesheet(client, populated_calendar, mode):
    body = _get(client, populated_calendar, mode, fragment=False).content.decode()

    assert 'id="cal-dialog"' in body
    assert "htmx_calendar/htmx_calendar.css" in body


@pytest.mark.django_db
def test_event_title_is_escaped_in_the_monthly_grid(client, calendar, event_factory):
    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime(2026, 3, 10, 9, 0), tz)  # noqa: DTZ001
    linked_event(event_factory, calendar, title="<b>Tom & Jerry</b>", dtstart=start)

    body = _get(client, calendar, "monthly", fragment=True).content.decode()

    assert "&lt;b&gt;Tom &amp; Jerry&lt;/b&gt;" in body
    assert "<b>Tom" not in body


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("mode", "date", "datetime_value"),
    [
        ("daily", {"year": 2026, "month": 3, "day": 5}, "2026-03-05"),
        ("weekly", {"year": 2026, "week": 3}, "2026-W03"),
        ("monthly", {"year": 2026, "month": 3}, "2026-03"),
        ("yearly", {"year": 2026}, "2026"),
    ],
)
def test_the_title_carries_a_valid_datetime(
    client,
    calendar,
    mode,
    date,
    datetime_value,
):
    url = reverse(
        f"htmx_calendar:{mode}",
        kwargs={"calendar_slug": calendar.slug, **date},
    )
    body = client.get(url, HTTP_HX_REQUEST="true").content.decode()

    title = re.search(r"<h1.*?</h1>", body, re.DOTALL).group(0)

    assert f'<time datetime="{datetime_value}">' in title


@pytest.mark.django_db
def test_daily_view_has_no_placeholder_month_panel(client, populated_calendar):
    body = _get(client, populated_calendar, "daily", fragment=True).content.decode()

    assert "January 2022" not in body
    assert "2022-" not in body
