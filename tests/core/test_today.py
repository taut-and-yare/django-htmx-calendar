"""Without a date, each view opens on today's date in the current time zone."""

import re
from datetime import UTC
from datetime import datetime
from http import HTTPStatus

import pytest
from django.urls import reverse
from django.utils import timezone

from htmx_calendar.services import get_monthly_context

# 31 December 2026 at noon UTC is already 1 January 2027 in Auckland.
NEW_YEAR_IN_AUCKLAND = datetime(2026, 12, 31, 12, 0, tzinfo=UTC)


@pytest.fixture
def auckland(settings, monkeypatch):
    settings.TIME_ZONE = "Pacific/Auckland"
    monkeypatch.setattr(timezone, "now", lambda: NEW_YEAR_IN_AUCKLAND)


def _title(client, calendar, mode):
    url = reverse(f"htmx_calendar:{mode}", kwargs={"calendar_slug": calendar.slug})
    response = client.get(url, HTTP_HX_REQUEST="true")
    assert response.status_code == HTTPStatus.OK
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", response.content.decode(), re.DOTALL)
    return " ".join(re.sub(r"<[^>]+>", " ", h1.group(1)).split())


@pytest.mark.django_db
@pytest.mark.usefixtures("auckland")
@pytest.mark.parametrize(
    ("mode", "title"),
    [
        ("monthly", "January 2027"),
        ("yearly", "2027"),
        ("daily", "Friday 1 January 2027"),
    ],
)
def test_a_view_without_a_date_opens_on_the_local_today(client, calendar, mode, title):
    assert _title(client, calendar, mode) == title


@pytest.mark.django_db
@pytest.mark.usefixtures("auckland")
def test_the_month_context_defaults_to_the_local_month(calendar):
    ctx = get_monthly_context(calendar)

    assert (ctx["year"], ctx["month"]) == (2027, 1)
