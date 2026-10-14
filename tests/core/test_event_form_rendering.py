from http import HTTPStatus

import pytest
from django.urls import reverse

from tests.core.helpers import event_url
from tests.core.helpers import linked_event
from tests.core.helpers import one_off_data
from tests.core.helpers import png_upload

FIELD_NAMES = [
    "unavailability",
    "event_type",
    "title",
    "dtstart",
    "recurrences",
    "duration",
    "location",
    "description",
    "photo",
]
# Every field but the radio group has a <label for>; the radio group has a legend.
LABEL_TARGETS = [
    "id_unavailability",
    "id_title",
    "id_dtstart",
    "id_recurrences",
    "id_duration_value",
    "id_location",
    "id_description",
    "id_photo",
]
JS_HOOKS = [
    "data-cal-event-form",
    "data-cal-hide-if-unavail",
    "data-cal-show-if-recurrent",
    "data-cal-duration",
    "data-cal-duration-val",
    "data-cal-duration-unit",
]


def _add_url(calendar):
    return reverse("htmx_calendar:add_event", kwargs={"calendar_slug": calendar.slug})


@pytest.fixture
def add_form_html(client, calendar, staff_user):
    client.force_login(staff_user)
    resp = client.get(_add_url(calendar))
    assert resp.status_code == HTTPStatus.OK
    return resp.content.decode()


@pytest.mark.django_db
def test_form_renders_every_field_with_a_label(add_form_html):
    for name in FIELD_NAMES:
        assert f'name="{name}"' in add_form_html
        assert f'data-cal-field="{name}"' in add_form_html
    for target in LABEL_TARGETS:
        assert f'for="{target}"' in add_form_html
    assert "<legend>" in add_form_html


@pytest.mark.django_db
def test_form_keeps_the_javascript_hooks(add_form_html):
    for hook in JS_HOOKS:
        assert hook in add_form_html


@pytest.mark.django_db
def test_form_carries_a_csrf_token(add_form_html):
    assert 'name="csrfmiddlewaretoken"' in add_form_html


@pytest.mark.django_db
def test_missing_title_shows_an_error(client, calendar, staff_user):
    client.force_login(staff_user)

    resp = client.post(_add_url(calendar), data=one_off_data(""))

    assert resp.status_code == HTTPStatus.OK
    body = resp.content.decode()
    assert "data-cal-error" in body
    assert "This field is required." in body


@pytest.mark.django_db
def test_invalid_duration_shows_an_error(client, calendar, staff_user):
    client.force_login(staff_user)
    data = {**one_off_data("Workshop"), "duration": "abc"}

    resp = client.post(_add_url(calendar), data=data)

    assert resp.status_code == HTTPStatus.OK
    assert "Enter a whole number." in resp.content.decode()


@pytest.mark.django_db
def test_invalid_submission_keeps_the_submitted_duration(client, calendar, staff_user):
    client.force_login(staff_user)
    data = {**one_off_data(""), "duration": 90}

    body = client.post(_add_url(calendar), data=data).content.decode()

    assert 'name="duration" value="90"' in body
    assert 'data-cal-duration-val value="90"' in body


@pytest.mark.django_db
def test_edit_form_shows_and_keeps_the_current_photo(  # noqa: PLR0913
    client,
    calendar,
    staff_user,
    event_factory,
    settings,
    tmp_path,
):
    settings.MEDIA_ROOT = str(tmp_path)
    event = linked_event(
        event_factory,
        calendar,
        title="With photo",
        photo=png_upload("keep.png"),
    )
    client.force_login(staff_user)
    url = event_url("edit_event", calendar, event)

    body = client.get(url).content.decode()
    resp = client.post(url, data=one_off_data("With photo"))

    assert "events/keep" in body
    assert resp.status_code == HTTPStatus.NO_CONTENT
    event.refresh_from_db()
    assert event.photo.name.startswith("events/keep")


@pytest.mark.django_db
def test_edit_form_is_read_only_without_edit_permission(
    client,
    calendar,
    regular_user,
    event_factory,
):
    event = linked_event(event_factory, calendar, title="Locked")
    client.force_login(regular_user)

    body = client.get(event_url("edit_event", calendar, event)).content.decode()

    assert "<fieldset disabled>" in body
    assert 'value="Locked"' in body
    assert 'type="submit"' not in body


@pytest.mark.django_db
def test_help_text_is_linked_to_its_field(add_form_html):
    """Django points aria-describedby at <id>_helptext; the help must carry it."""
    assert 'aria-describedby="id_unavailability_helptext"' in add_form_html
    assert 'id="id_unavailability_helptext"' in add_form_html
