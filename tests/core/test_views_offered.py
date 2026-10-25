from http import HTTPStatus

import pytest
from django.urls import reverse

FRAGMENT = {"HTTP_HX_REQUEST": "true"}


def _url(calendar, mode):
    return reverse(f"htmx_calendar:{mode}", kwargs={"calendar_slug": calendar.slug})


def _root(calendar):
    return reverse("htmx_calendar:calendar", kwargs={"calendar_slug": calendar.slug})


@pytest.fixture
def month_and_day(calendar):
    calendar.views = ["monthly", "daily"]
    calendar.default_view = "daily"
    calendar.save()
    return calendar


@pytest.mark.django_db
@pytest.mark.parametrize("mode", ["monthly", "daily"])
def test_offered_views_answer(client, month_and_day, mode):
    assert client.get(_url(month_and_day, mode)).status_code == HTTPStatus.OK


@pytest.mark.django_db
@pytest.mark.parametrize("mode", ["weekly", "yearly"])
def test_views_not_offered_answer_404(client, month_and_day, mode):
    assert client.get(_url(month_and_day, mode)).status_code == HTTPStatus.NOT_FOUND


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("mode", "date"),
    [
        ("daily", {"year": 2026, "month": 2, "day": 30}),
        ("weekly", {"year": 2025, "week": 53}),  # 2025 has 52 ISO weeks
        ("monthly", {"year": 2026, "month": 13}),
        ("yearly", {"year": 0}),
    ],
)
def test_a_date_that_does_not_exist_answers_404(client, calendar, mode, date):
    url = reverse(
        f"htmx_calendar:{mode}",
        kwargs={"calendar_slug": calendar.slug, **date},
    )

    assert client.get(url).status_code == HTTPStatus.NOT_FOUND


@pytest.mark.django_db
def test_switcher_lists_only_offered_views(client, month_and_day):
    body = client.get(_url(month_and_day, "monthly"), **FRAGMENT).content.decode()

    assert "Month view" in body
    assert "Day view" in body
    assert "Week view" not in body
    assert "Year view" not in body


@pytest.mark.django_db
def test_single_view_has_no_switcher_for_visitors(client, calendar):
    calendar.views = ["monthly"]
    calendar.save()

    body = client.get(_url(calendar, "monthly"), **FRAGMENT).content.decode()

    assert "Month view" not in body


@pytest.mark.django_db
def test_single_view_keeps_the_add_menu_for_editors(client, calendar, staff_user):
    calendar.views = ["monthly"]
    calendar.save()
    client.force_login(staff_user)

    body = client.get(_url(calendar, "monthly"), **FRAGMENT).content.decode()

    assert "Create event" in body
    assert "Month view" not in body


@pytest.mark.django_db
def test_calendar_root_redirects_to_the_default_view(client, month_and_day):
    resp = client.get(_root(month_and_day))

    assert resp.status_code == HTTPStatus.FOUND
    assert resp["Location"] == _url(month_and_day, "daily")


@pytest.mark.django_db
def test_calendar_root_defaults_to_the_month(client, calendar):
    assert client.get(_root(calendar))["Location"] == _url(calendar, "monthly")
