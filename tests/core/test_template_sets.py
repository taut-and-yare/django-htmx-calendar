from unittest import mock

import pytest
from django.template.loader import select_template
from django.urls import reverse

from tests.core.helpers import event_url
from tests.core.helpers import linked_event

FRAGMENT = {"HTTP_HX_REQUEST": "true"}


def _vals(name):
    return f'hx-vals="{{&quot;set&quot;: &quot;{name}&quot;}}"'


def _monthly(calendar, **kwargs):
    return reverse(
        "htmx_calendar:monthly",
        kwargs={"calendar_slug": calendar.slug, **kwargs},
    )


@pytest.fixture(autouse=True)
def registered_sets(settings):
    settings.CALENDAR_TEMPLATE_SETS = {"testset": "Test set", "labelset": "Label set"}


@pytest.fixture
def calendar_with_set(calendar):
    calendar.template_set = "testset"
    calendar.save()
    return calendar


@pytest.mark.django_db
def test_calendar_with_a_set_uses_the_set_component(client, calendar_with_set):
    body = client.get(_monthly(calendar_with_set), **FRAGMENT).content.decode()

    assert "data-test-set-day" in body


@pytest.mark.django_db
def test_calendar_without_a_set_uses_the_package_component(client, calendar):
    body = client.get(_monthly(calendar), **FRAGMENT).content.decode()

    assert "data-test-set-day" not in body
    assert "data-is-in-current-month" in body


@pytest.mark.django_db
def test_page_extends_the_set_base(client, calendar_with_set):
    body = client.get(_monthly(calendar_with_set)).content.decode()

    assert "data-test-set-base" in body
    assert "data-test-set-day" in body


@pytest.mark.django_db
def test_set_parameter_selects_a_registered_set_and_is_repeated(client, calendar):
    body = client.get(_monthly(calendar) + "?set=testset", **FRAGMENT).content.decode()

    assert "data-test-set-day" in body
    assert _vals("testset") in body


@pytest.mark.django_db
def test_unregistered_set_parameter_is_ignored(client, calendar):
    body = client.get(_monthly(calendar) + "?set=nope", **FRAGMENT).content.decode()

    assert "data-test-set-day" not in body
    assert "hx-vals" not in body


@pytest.mark.django_db
def test_set_from_the_calendar_field_is_not_repeated(client, calendar_with_set):
    body = client.get(_monthly(calendar_with_set), **FRAGMENT).content.decode()

    assert "hx-vals" not in body


@pytest.mark.django_db
def test_event_summary_uses_the_set(client, calendar_with_set, event_factory):
    event = linked_event(event_factory, calendar_with_set, title="Fair")

    body = client.get(event_url("event_detail", calendar_with_set, event)).content.decode()

    assert "data-test-set-detail" in body


@pytest.mark.django_db
def test_event_summary_repeats_the_embedded_set(client, calendar, event_factory):
    event = linked_event(event_factory, calendar, title="Fair")
    url = event_url("event_detail", calendar, event) + "?set=labelset"

    body = client.get(url).content.decode()

    assert _vals("labelset") in body


@pytest.mark.django_db
def test_form_repeats_the_embedded_set(client, calendar, staff_user):
    client.force_login(staff_user)
    url = reverse("htmx_calendar:add_event", kwargs={"calendar_slug": calendar.slug})

    body = client.get(url + "?set=testset").content.decode()

    assert _vals("testset") in body


@pytest.mark.django_db
def test_day_cell_is_looked_up_once_per_render(client, calendar):
    with mock.patch(
        "htmx_calendar.templatetags.cal_tags.select_template",
        wraps=select_template,
    ) as spy:
        client.get(_monthly(calendar), **FRAGMENT)

    day_lookups = [
        call
        for call in spy.call_args_list
        if call.args[0][-1] == "htmx_calendar/components/monthly_day.html"
    ]
    assert len(day_lookups) == 1


@pytest.mark.django_db
def test_set_can_replace_one_block_of_a_package_template(
    client,
    populated_calendar,
    settings,
):
    settings.CALENDAR_TEMPLATE_SETS = {"blockset": "Block set"}
    populated_calendar.template_set = "blockset"
    populated_calendar.save()

    response = client.get(_monthly(populated_calendar, year=2026, month=3), **FRAGMENT)

    body = response.content.decode()
    assert "<span data-test-event-line>Alpha</span>" in body
    assert "<span data-test-event-line>Weekly</span>" in body
    assert "data-is-in-current-month" in body


@pytest.mark.django_db
def test_calendar_root_redirect_keeps_the_set(client, calendar):
    root = reverse("htmx_calendar:calendar", kwargs={"calendar_slug": calendar.slug})

    response = client.get(root + "?set=labelset")

    assert response.status_code == 302
    assert response["Location"] == _monthly(calendar) + "?set=labelset"


@pytest.mark.django_db
def test_calendar_root_redirect_without_query_has_none(client, calendar):
    root = reverse("htmx_calendar:calendar", kwargs={"calendar_slug": calendar.slug})

    response = client.get(root)

    assert response["Location"] == _monthly(calendar)


@pytest.mark.django_db
@pytest.mark.parametrize("mode", ["monthly", "weekly", "daily", "yearly"])
def test_every_grid_repeats_the_embedded_set(client, calendar, mode):
    url = reverse(f"htmx_calendar:{mode}", kwargs={"calendar_slug": calendar.slug})

    body = client.get(url + "?set=labelset", **FRAGMENT).content.decode()

    assert _vals("labelset") in body


@pytest.mark.django_db
def test_edit_form_repeats_the_embedded_set(client, calendar, staff_user, event_factory):
    client.force_login(staff_user)
    event = linked_event(event_factory, calendar, title="Fair")
    url = event_url("edit_event", calendar, event) + "?set=labelset"

    body = client.get(url).content.decode()

    assert _vals("labelset") in body


@pytest.mark.django_db
def test_invalid_form_post_repeats_the_embedded_set(client, calendar, staff_user):
    client.force_login(staff_user)
    url = reverse("htmx_calendar:add_event", kwargs={"calendar_slug": calendar.slug})

    response = client.post(url, data={"set": "labelset"})

    assert response.status_code == 200
    assert _vals("labelset") in response.content.decode()
