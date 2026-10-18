from http import HTTPStatus

import pytest
from django.contrib import admin
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from htmx_calendar.admin import EventAdmin
from htmx_calendar.api import save_event
from htmx_calendar.models import Event
from htmx_calendar.sources import existing_source
from tests.core.helpers import event_url
from tests.sourceapp.models import Article
from tests.sourceapp.models import Memo
from tests.sourceapp.models import Notice

FRAGMENT = {"HTTP_HX_REQUEST": "true"}


def _sync(source, calendar):
    return save_event(source, calendars=[calendar], title="Fair", start=timezone.now())


def _summary(client, calendar, event):
    return client.get(event_url("event_detail", calendar, event)).content.decode()


@pytest.fixture
def notice(db):
    return Notice.objects.create(title="Fair")


@pytest.mark.django_db
def test_the_summary_links_to_the_source(client, calendar, notice):
    body = _summary(client, calendar, _sync(notice, calendar))

    assert f'href="/notices/{notice.pk}/"' in body
    assert "Read more" in body


@pytest.mark.django_db
def test_the_summary_falls_back_to_get_absolute_url(client, calendar):
    article = Article.objects.create(title="Fair")

    body = _summary(client, calendar, _sync(article, calendar))

    assert f'href="/articles/{article.pk}/"' in body


@pytest.mark.django_db
def test_a_source_without_urls_gives_no_link(client, calendar):
    body = _summary(client, calendar, _sync(Memo.objects.create(title="Fair"), calendar))

    assert "Read more" not in body


@pytest.mark.django_db
def test_a_vanished_source_gives_no_link(client, calendar, notice):
    event = _sync(notice, calendar)
    notice.delete()

    response = client.get(event_url("event_detail", calendar, event))

    assert response.status_code == HTTPStatus.OK
    assert "Read more" not in response.content.decode()


@pytest.mark.django_db
def test_editors_get_the_source_edit_link(client, staff_user, calendar, notice):
    event = _sync(notice, calendar)
    client.force_login(staff_user)

    body = _summary(client, calendar, event)

    assert f'href="/admin/notices/{notice.pk}/"' in body
    assert event_url("edit_event", calendar, event) not in body


@pytest.mark.django_db
def test_the_summary_of_an_orphan_offers_delete_to_editors(
    client,
    staff_user,
    calendar,
    notice,
):
    event = _sync(notice, calendar)
    client.force_login(staff_user)
    delete_url = event_url("delete_event", calendar, event)

    assert delete_url not in _summary(client, calendar, event)

    notice.delete()

    assert delete_url in _summary(client, calendar, event)


@pytest.mark.django_db
def test_visitors_get_no_edit_link(client, calendar, notice):
    body = _summary(client, calendar, _sync(notice, calendar))

    assert "/admin/notices/" not in body


@pytest.mark.django_db
def test_edit_view_sends_editors_to_the_source(client, staff_user, calendar, notice):
    event = _sync(notice, calendar)
    client.force_login(staff_user)
    url = event_url("edit_event", calendar, event)

    page = client.get(url)
    fragment = client.get(url, **FRAGMENT)

    assert page.status_code == HTTPStatus.FOUND
    assert page["Location"] == f"/admin/notices/{notice.pk}/"
    assert fragment.status_code == HTTPStatus.NO_CONTENT
    assert fragment["HX-Redirect"] == f"/admin/notices/{notice.pk}/"


@pytest.mark.django_db
def test_edit_view_refuses_a_source_without_an_editor(client, staff_user, calendar):
    event = _sync(Article.objects.create(title="Fair"), calendar)
    client.force_login(staff_user)

    response = client.get(event_url("edit_event", calendar, event))

    assert response.status_code == HTTPStatus.FORBIDDEN


@pytest.mark.django_db
def test_editing_a_synced_event_is_refused(client, staff_user, calendar, notice):
    event = _sync(notice, calendar)
    client.force_login(staff_user)

    response = client.post(event_url("edit_event", calendar, event), data={"title": "X"})

    assert response.status_code == HTTPStatus.FORBIDDEN
    assert Event.objects.get(pk=event.pk).title == "Fair"


@pytest.mark.django_db
def test_deleting_a_synced_event_is_refused(client, staff_user, calendar, notice):
    event = _sync(notice, calendar)
    client.force_login(staff_user)

    response = client.post(event_url("delete_event", calendar, event))

    assert response.status_code == HTTPStatus.FORBIDDEN
    assert Event.objects.filter(pk=event.pk).exists()


@pytest.mark.django_db
def test_the_admin_shows_the_source_read_only(calendar, notice):
    event = _sync(notice, calendar)
    model_admin = EventAdmin(Event, admin.site)

    assert {"source_type", "source_id"} <= set(model_admin.readonly_fields)
    assert model_admin.source_label(event) == f"{event.source_type} #{notice.pk}"


@pytest.mark.django_db
def test_a_source_whose_model_is_gone_gives_no_link(client, calendar):
    event = _sync(Memo.objects.create(title="Fair"), calendar)
    gone = ContentType.objects.create(app_label="gone", model="gone")
    Event.objects.filter(pk=event.pk).update(source_type=gone, source_id="1")

    response = client.get(event_url("event_detail", calendar, event))

    assert response.status_code == HTTPStatus.OK
    assert "Read more" not in response.content.decode()


@pytest.mark.django_db
def test_an_orphan_synced_event_can_be_deleted(client, staff_user, calendar, notice):
    event = _sync(notice, calendar)
    notice.delete()
    client.force_login(staff_user)

    response = client.post(event_url("delete_event", calendar, event))

    assert response.status_code == HTTPStatus.NO_CONTENT
    assert not Event.objects.filter(pk=event.pk).exists()


@pytest.mark.django_db
def test_anonymous_visitors_are_not_sent_to_the_source_editor(client, calendar, notice):
    event = _sync(notice, calendar)

    response = client.get(event_url("edit_event", calendar, event))

    assert response.status_code == HTTPStatus.FORBIDDEN


@pytest.mark.django_db
@pytest.mark.parametrize("source_id", ["99999999999999999999", "not-a-number"])
def test_a_source_id_that_does_not_fit_the_key_gives_no_link(
    client, calendar, notice, source_id
):
    event = _sync(notice, calendar)
    Event.objects.filter(pk=event.pk).update(source_id=source_id)

    response = client.get(event_url("event_detail", calendar, event))

    assert response.status_code == HTTPStatus.OK
    assert "Read more" not in response.content.decode()


@pytest.mark.django_db
def test_existing_source_is_none_once_the_row_is_deleted(calendar, notice):
    event = _sync(notice, calendar)
    assert existing_source(event) == notice

    notice.delete()

    assert existing_source(Event.objects.get(pk=event.pk)) is None


@pytest.mark.django_db
def test_the_summary_loads_the_source_once(
    client,
    staff_user,
    calendar,
    notice,
    django_assert_max_num_queries,
):
    event = _sync(notice, calendar)
    client.force_login(staff_user)
    _summary(client, calendar, event)  # warm the Site cache

    with django_assert_max_num_queries(50) as captured:
        _summary(client, calendar, event)

    assert sum("sourceapp_notice" in q["sql"] for q in captured.captured_queries) == 1
