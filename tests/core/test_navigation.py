"""Moving between grids: previous, next, today, the view switcher, the week's days.

The clock is fixed on Sunday 25 October 2026, in ISO week 43.
"""

import re
from datetime import UTC
from datetime import datetime
from http import HTTPStatus

import pytest
from django.urls import reverse
from django.utils import timezone

HX_GET = r'hx-get="([^"]+)"[^>]*>'
PREVIOUS = re.compile(HX_GET + r'\s*<span class="sr-only">Previous')
NEXT = re.compile(HX_GET + r'\s*<span class="sr-only">Next')
TODAY = re.compile(HX_GET + r"\s*Today\s*<")
SWITCH = re.compile(r'role="menuitem"\s+' + HX_GET + r"\s*(Day|Week|Month|Year) view")
PHONE_TODAY = re.compile(r'<button role="menuitem"[^>]*' + HX_GET + r"\s*Today\s*<")
NOW = datetime(2026, 10, 25, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def sunday_25_october_2026(monkeypatch):
    monkeypatch.setattr(timezone, "now", lambda: NOW)


def _grid(client, calendar, mode, **date):
    url = reverse(
        f"htmx_calendar:{mode}",
        kwargs={"calendar_slug": calendar.slug, **date},
    )
    response = client.get(url, HTTP_HX_REQUEST="true")
    assert response.status_code == HTTPStatus.OK
    return response.content.decode()


def _offer(calendar, views):
    calendar.views = views
    calendar.save()


def _switch_targets(body):
    """Each view label of the switchers (desktop and phone) and where it leads."""
    targets = {}
    for url, label in SWITCH.findall(body):
        targets.setdefault(label, set()).add(url)
    return targets


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("mode", "date", "previous", "following"),
    [
        (
            "daily",
            {"year": 2026, "month": 3, "day": 1},
            "daily/2026/2/28/",
            "daily/2026/3/2/",
        ),
        ("weekly", {"year": 2026, "week": 53}, "weekly/2026/52/", "weekly/2027/1/"),
        ("monthly", {"year": 2026, "month": 12}, "monthly/2026/11/", "monthly/2027/1/"),
        ("yearly", {"year": 2026}, "yearly/2025/", "yearly/2027/"),
    ],
)
def test_previous_and_next_lead_to_the_neighbouring_grids(  # noqa: PLR0913
    client,
    calendar,
    mode,
    date,
    previous,
    following,
):
    body = _grid(client, calendar, mode, **date)

    assert PREVIOUS.findall(body) == [f"/cal/{calendar.slug}/{previous}"]
    assert NEXT.findall(body) == [f"/cal/{calendar.slug}/{following}"]


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("mode", "date"),
    [
        ("daily", {"year": 2030, "month": 3, "day": 10}),
        ("weekly", {"year": 2030, "week": 10}),
        ("monthly", {"year": 2030, "month": 3}),
        ("yearly", {"year": 2030}),
    ],
)
def test_today_leads_to_the_grid_of_today(client, calendar, mode, date):
    body = _grid(client, calendar, mode, **date)

    assert set(TODAY.findall(body)) == {f"/cal/{calendar.slug}/{mode}/"}


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("mode", "date", "expected"),
    [
        # A day: every view opens on that day.
        (
            "daily",
            {"year": 2030, "month": 3, "day": 10},
            {
                "Day": "daily/2030/3/10/",
                "Week": "weekly/2030/10/",
                "Month": "monthly/2030/3/",
                "Year": "yearly/2030/",
            },
        ),
        # Periods without today open on their first day.
        (
            "weekly",
            {"year": 2030, "week": 10},
            {
                "Day": "daily/2030/3/4/",
                "Week": "weekly/2030/10/",
                "Month": "monthly/2030/3/",
                "Year": "yearly/2030/",
            },
        ),
        (
            "monthly",
            {"year": 2030, "month": 3},
            {
                "Day": "daily/2030/3/1/",
                "Week": "weekly/2030/9/",
                "Month": "monthly/2030/3/",
                "Year": "yearly/2030/",
            },
        ),
        (
            "yearly",
            {"year": 2030},
            {
                "Day": "daily/2030/1/1/",
                "Week": "weekly/2030/1/",
                "Month": "monthly/2030/1/",
                "Year": "yearly/2030/",
            },
        ),
        # 1 January 2027 is in ISO week 53 of 2026.
        ("yearly", {"year": 2027}, {"Week": "weekly/2026/53/"}),
        # A week across two years opens the month and year of its Monday.
        (
            "weekly",
            {"year": 2026, "week": 53},
            {"Month": "monthly/2026/12/", "Year": "yearly/2026/"},
        ),
        # Periods holding today open on today.
        ("weekly", {"year": 2026, "week": 43}, {"Day": "daily/2026/10/25/"}),
        (
            "monthly",
            {"year": 2026, "month": 10},
            {"Day": "daily/2026/10/25/", "Week": "weekly/2026/43/"},
        ),
        (
            "yearly",
            {"year": 2026},
            {"Day": "daily/2026/10/25/", "Month": "monthly/2026/10/"},
        ),
    ],
)
def test_switching_views_keeps_the_date(client, calendar, mode, date, expected):
    targets = _switch_targets(_grid(client, calendar, mode, **date))

    for label, url in expected.items():
        assert targets[label] == {f"/cal/{calendar.slug}/{url}"}, label


@pytest.mark.django_db
def test_the_switcher_lists_only_the_offered_views(client, calendar):
    _offer(calendar, ["monthly", "daily"])

    targets = _switch_targets(_grid(client, calendar, "monthly", year=2030, month=3))

    assert set(targets) == {"Month", "Day"}


@pytest.mark.django_db
def test_a_day_of_the_week_opens_the_day_view(client, calendar):
    body = _grid(client, calendar, "weekly", year=2030, week=10)

    url = f"/cal/{calendar.slug}/daily/2030/3/6/"
    headers = re.findall(rf'<[a-z]+[^>]*hx-get="{url}"[^>]*>', body)

    assert len(headers) == 2  # noqa: PLR2004  # the phone header and the desktop one
    assert all(f'hx-target="#{calendar.slug}-weekly-grid"' in tag for tag in headers)


@pytest.mark.django_db
def test_without_a_day_view_the_week_days_lead_nowhere(client, calendar):
    _offer(calendar, ["weekly", "monthly"])

    body = _grid(client, calendar, "weekly", year=2030, week=10)

    assert "/daily/" not in body


GRIDS = [
    ("daily", {"year": 2030, "month": 3, "day": 10}),
    ("weekly", {"year": 2030, "week": 10}),
    ("monthly", {"year": 2030, "month": 3}),
    ("yearly", {"year": 2030}),
]


@pytest.mark.django_db
@pytest.mark.parametrize(("mode", "date"), GRIDS)
def test_the_period_buttons_keep_their_ids_from_grid_to_grid(
    client,
    calendar,
    mode,
    date,
):
    """htmx gives focus back to the element with the id that had it."""
    body = _grid(client, calendar, mode, **date)

    for button, pattern in (("prev", PREVIOUS), ("next", NEXT), ("today", TODAY)):
        (tag,) = [
            tag
            for tag in re.findall(r"<button[^>]*>", body)
            if f'id="{calendar.slug}-{button}"' in tag
        ]
        assert f'hx-get="{pattern.findall(body)[0]}"' in tag, button


@pytest.mark.django_db
@pytest.mark.parametrize(("mode", "date"), GRIDS)
def test_the_grid_root_is_marked_for_the_loading_style(client, calendar, mode, date):
    body = _grid(client, calendar, mode, **date)

    root = re.search(rf'<div id="{calendar.slug}-{mode}-grid"[^>]*>', body).group(0)

    assert "data-cal-grid" in root


@pytest.mark.django_db
def test_the_phone_menu_offers_today(client, calendar):
    """Even a calendar with one view and no editing has the phone menu for it."""
    _offer(calendar, ["monthly"])

    body = _grid(client, calendar, "monthly", year=2030, month=3)

    assert PHONE_TODAY.findall(body) == [f"/cal/{calendar.slug}/monthly/"]
