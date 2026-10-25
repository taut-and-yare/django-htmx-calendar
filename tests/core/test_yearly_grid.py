"""The year grid: event dots, unavailable days, and where a day or a month leads.

``populated_calendar`` holds three events on 10 March 2026, an unavailability
on 12 March and a weekly series on Tuesdays from 3 March.
"""

import re
from http import HTTPStatus

import pytest
from django.urls import reverse


def _year(client, calendar):
    url = reverse(
        "htmx_calendar:yearly",
        kwargs={"calendar_slug": calendar.slug, "year": 2026},
    )
    response = client.get(url, HTTP_HX_REQUEST="true")
    assert response.status_code == HTTPStatus.OK
    return response.content.decode()


def _cells(html, iso):
    """Every day cell (a button) of the date ``iso``, in the order shown."""
    pattern = rf'<button[^>]*>\s*<time datetime="{iso}".*?</button>'
    return re.findall(pattern, html, re.DOTALL)


def _cell(html, iso):
    (cell,) = _cells(html, iso)
    return cell


def _months(html):
    return re.findall(r"<section.*?</section>", html, re.DOTALL)


def _heading(html, month):
    return re.search(r"<h2.*?</h2>", _months(html)[month - 1], re.DOTALL).group(0)


def _offer(calendar, views):
    calendar.views = views
    calendar.save()


@pytest.mark.django_db
def test_every_day_names_its_own_date(client, populated_calendar):
    body = _year(client, populated_calendar)

    assert _cell(body, "2026-03-10")
    assert "2021-12-27" not in body


@pytest.mark.django_db
def test_a_day_with_events_has_a_dot(client, populated_calendar):
    body = _year(client, populated_calendar)

    assert "data-cal-day-dot" in _cell(body, "2026-03-10")
    assert "data-cal-day-dot" not in _cell(body, "2026-03-11")


@pytest.mark.django_db
def test_a_day_of_the_next_month_has_no_dot(client, populated_calendar):
    """31 March, a Tuesday, also opens the April grid; only March marks it."""
    march, april = _cells(_year(client, populated_calendar), "2026-03-31")

    assert "data-cal-day-dot" in march
    assert "data-cal-day-dot" not in april


@pytest.mark.django_db
def test_an_unavailable_day_is_marked(client, populated_calendar):
    body = _year(client, populated_calendar)

    assert "data-cal-unavailable" in _cell(body, "2026-03-12")
    assert "data-cal-unavailable" not in _cell(body, "2026-03-11")


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("views", "iso", "url"),
    [
        (["monthly", "weekly", "daily", "yearly"], "2026-03-10", "daily/2026/3/10/"),
        (["yearly", "weekly", "monthly"], "2026-03-10", "weekly/2026/11/"),
        # 29 December 2025 opens the January grid and is in ISO week 1 of 2026.
        (["yearly", "weekly"], "2025-12-29", "weekly/2026/1/"),
        (["yearly", "monthly"], "2026-03-10", "monthly/2026/3/"),
    ],
)
def test_a_day_opens_the_most_detailed_view_offered(
    client,
    populated_calendar,
    views,
    iso,
    url,
):
    _offer(populated_calendar, views)

    cell = _cell(_year(client, populated_calendar), iso)

    assert f'hx-get="/cal/{populated_calendar.slug}/{url}"' in cell
    assert f'hx-target="#{populated_calendar.slug}-yearly-grid"' in cell


@pytest.mark.django_db
def test_with_only_the_year_view_a_day_leads_nowhere(client, populated_calendar):
    _offer(populated_calendar, ["yearly"])

    assert "hx-get" not in _cell(_year(client, populated_calendar), "2026-03-10")


@pytest.mark.django_db
def test_a_month_heading_opens_its_month(client, populated_calendar):
    heading = _heading(_year(client, populated_calendar), 3)

    assert f'hx-get="/cal/{populated_calendar.slug}/monthly/2026/3/"' in heading
    assert "March" in heading


@pytest.mark.django_db
def test_without_a_month_view_a_heading_leads_nowhere(client, populated_calendar):
    _offer(populated_calendar, ["yearly", "daily"])

    assert "hx-get" not in _heading(_year(client, populated_calendar), 3)


@pytest.mark.django_db
def test_day_numbers_are_not_zero_padded(client, populated_calendar):
    cell = _cell(_year(client, populated_calendar), "2026-03-02")

    assert re.search(r">\s*2\s*</time>", cell)


@pytest.mark.django_db
def test_the_bottom_left_corner_is_the_first_day_of_the_last_week(
    client,
    populated_calendar,
):
    """February 2026 spans five weeks, March six."""
    body = _year(client, populated_calendar)

    for month, weeks in ((2, 5), (3, 6)):
        grid = _months(body)[month - 1].split("</h2>")[1]
        cells = re.findall(r"<button.*?</button>", grid, re.DOTALL)
        rounded = [
            index
            for index, cell in enumerate(cells)
            if re.search(r'[\s"]rounded-bl-lg', cell)
        ]

        assert len(cells) == weeks * 7
        assert rounded == [len(cells) - 7]
