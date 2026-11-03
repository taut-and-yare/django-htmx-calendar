"""The calendar and category snippets show what the policy lets the admin manage.

``OtherSiteAdminPolicy`` manages other.com's calendars, never those of the
request's own site, which the default policy would show. Each test has one
calendar it manages and one outside, each with a category.
"""

from http import HTTPStatus

import pytest
from django.contrib.admin.utils import quote
from django.contrib.sites.models import Site
from django.urls import reverse

from htmx_calendar.models import Calendar
from htmx_calendar.models import EventCategory

pytestmark = pytest.mark.django_db

MANAGED = "Managed calendar"
OUTSIDE = "Outside calendar"
MANAGED_CATEGORY = "Concert"
OUTSIDE_CATEGORY = "Fair"
# Views of one object that every supported Wagtail version registers.
COMMON_PK_VIEWS = {"edit", "delete", "usage", "history", "history_results", "copy"}


@pytest.fixture
def narrow_policy(settings):
    settings.CALENDAR_POLICY = "tests.core.policies.OtherSiteAdminPolicy"


@pytest.fixture
def managed(other_site):
    return Calendar.objects.create(site=other_site, name=MANAGED, slug="managed")


@pytest.fixture
def outside(site):
    return Calendar.objects.create(site=site, name=OUTSIDE, slug="outside")


@pytest.fixture
def managed_category(managed):
    return EventCategory.objects.create(calendar=managed, name=MANAGED_CATEGORY)


@pytest.fixture
def outside_category(outside):
    return EventCategory.objects.create(calendar=outside, name=OUTSIDE_CATEGORY)


@pytest.fixture
def managed_objects(managed, managed_category):
    return {Calendar: managed, EventCategory: managed_category}


@pytest.fixture
def outside_objects(outside, outside_category):
    return {Calendar: outside, EventCategory: outside_category}


def _url(model, name, *args):
    return reverse(model.snippet_viewset.get_url_name(name), args=args)


def _chooser_url(model, name, *args):
    namespace = model.snippet_viewset.get_chooser_admin_url_namespace()
    return reverse(f"{namespace}:{name}", args=args)


def _pk_view_names(model):
    return {
        pattern.name
        for pattern in model.snippet_viewset.get_urlpatterns()
        if "pk" in pattern.pattern.regex.groupindex
    }


def _pk_view_statuses(client, obj):
    model = type(obj)
    return {
        name: client.get(_url(model, name, quote(obj.pk))).status_code
        for name in _pk_view_names(model)
    }


def test_the_calendar_listing_shows_the_policys_calendars(
    admin_client,
    narrow_policy,
    managed,
    outside,
):
    html = admin_client.get(_url(Calendar, "list")).content.decode()

    assert MANAGED in html
    assert OUTSIDE not in html


def test_the_category_listing_shows_the_policys_calendars_categories(
    admin_client,
    narrow_policy,
    managed_category,
    outside_category,
):
    html = admin_client.get(_url(EventCategory, "list")).content.decode()

    assert MANAGED_CATEGORY in html
    assert OUTSIDE_CATEGORY not in html


@pytest.mark.parametrize("model", [Calendar, EventCategory])
def test_every_view_of_one_object_outside_the_policy_answers_404(
    admin_client,
    narrow_policy,
    outside_objects,
    model,
):
    statuses = _pk_view_statuses(admin_client, outside_objects[model])

    assert COMMON_PK_VIEWS <= statuses.keys()
    assert statuses == dict.fromkeys(statuses, HTTPStatus.NOT_FOUND)


@pytest.mark.parametrize("model", [Calendar, EventCategory])
def test_every_view_of_one_object_the_policy_allows_is_served(
    admin_client,
    narrow_policy,
    managed_objects,
    model,
):
    statuses = _pk_view_statuses(admin_client, managed_objects[model])

    assert COMMON_PK_VIEWS <= statuses.keys()
    assert HTTPStatus.NOT_FOUND not in statuses.values()


@pytest.mark.parametrize("model", [Calendar, EventCategory])
@pytest.mark.parametrize("name", ["choose", "choose_results"])
def test_the_chooser_lists_only_what_the_policy_allows(
    admin_client,
    narrow_policy,
    managed_objects,
    outside_objects,
    model,
    name,
):
    body = admin_client.get(_chooser_url(model, name)).content.decode()

    assert managed_objects[model].name in body
    assert outside_objects[model].name not in body


@pytest.mark.parametrize("model", [Calendar, EventCategory])
def test_choosing_an_object_outside_the_policy_answers_404(
    admin_client,
    narrow_policy,
    managed_objects,
    outside_objects,
    model,
):
    managed = admin_client.get(
        _chooser_url(model, "chosen", quote(managed_objects[model].pk)),
    )
    outside = admin_client.get(
        _chooser_url(model, "chosen", quote(outside_objects[model].pk)),
    )

    assert managed.status_code == HTTPStatus.OK
    assert outside.status_code == HTTPStatus.NOT_FOUND


@pytest.mark.parametrize("model", [Calendar, EventCategory])
def test_choosing_several_leaves_out_those_outside_the_policy(
    admin_client,
    narrow_policy,
    managed_objects,
    outside_objects,
    model,
):
    response = admin_client.get(
        _chooser_url(model, "chosen_multiple"),
        {"id": [managed_objects[model].pk, outside_objects[model].pk]},
    )

    chosen = [item["string"] for item in response.json()["result"]]
    assert chosen == [str(managed_objects[model])]


@pytest.mark.parametrize("model", [Calendar, EventCategory])
@pytest.mark.parametrize("all_ids", [False, True])
def test_bulk_delete_leaves_what_the_policy_does_not_allow(
    admin_client,
    narrow_policy,
    managed_objects,
    outside_objects,
    model,
    all_ids,
):
    managed, outside = managed_objects[model], outside_objects[model]
    url = reverse(
        "wagtail_bulk_action",
        args=(model._meta.app_label, model._meta.model_name, "delete"),
    )
    query = "id=all" if all_ids else f"id={managed.pk}&id={outside.pk}"

    admin_client.post(f"{url}?{query}")

    assert not model.objects.filter(pk=managed.pk).exists()
    assert model.objects.filter(pk=outside.pk).exists()


def test_a_single_site_is_hidden_and_assigned(
    admin_client,
    narrow_policy,
    site,
    other_site,
):
    form = admin_client.get(_url(Calendar, "add")).context["form"]
    assert "site" not in form.fields

    admin_client.post(_url(Calendar, "add"), {"name": "New", "site": site.pk})

    assert Calendar.objects.get(slug="new").site == other_site


def test_editing_keeps_a_calendar_on_the_single_site(
    admin_client,
    narrow_policy,
    managed,
    site,
):
    admin_client.post(
        _url(Calendar, "edit", quote(managed.pk)),
        {"name": "Renamed", "slug": "managed", "site": site.pk},
    )

    managed.refresh_from_db()
    assert (managed.name, managed.site.domain) == ("Renamed", "other.com")


def test_a_copy_hides_the_single_site(admin_client, narrow_policy, managed):
    form = admin_client.get(_url(Calendar, "copy", quote(managed.pk))).context["form"]

    assert "site" not in form.fields


def test_a_duplicate_slug_on_the_assigned_site_is_a_form_error(
    admin_client,
    narrow_policy,
    managed,
):
    response = admin_client.post(
        _url(Calendar, "add"),
        {"name": "Again", "slug": "managed"},
    )

    assert response.status_code == HTTPStatus.OK
    assert response.context["form"].errors
    assert Calendar.objects.filter(slug="managed").count() == 1


def test_several_sites_are_offered_and_others_refused(
    admin_client,
    settings,
    site,
    other_site,
):
    settings.CALENDAR_POLICY = "tests.core.policies.TwoSitesAdminPolicy"
    third = Site.objects.create(domain="third.com", name="Third")

    form = admin_client.get(_url(Calendar, "add")).context["form"]
    assert set(form.fields["site"].queryset) == {other_site, third}

    refused = admin_client.post(_url(Calendar, "add"), {"name": "A", "site": site.pk})
    admin_client.post(_url(Calendar, "add"), {"name": "B", "site": third.pk})

    assert "site" in refused.context["form"].errors
    assert not Calendar.objects.filter(slug="a").exists()
    assert Calendar.objects.get(slug="b").site == third


def test_a_category_may_go_only_in_the_policys_calendars(
    admin_client,
    narrow_policy,
    managed,
    outside,
):
    form = admin_client.get(_url(EventCategory, "add")).context["form"]
    assert list(form.fields["calendar"].queryset) == [managed]

    refused = admin_client.post(
        _url(EventCategory, "add"),
        {"calendar": outside.pk, "name": "Talk", "order": 0},
    )
    admin_client.post(
        _url(EventCategory, "add"),
        {"calendar": managed.pk, "name": "Walk", "order": 0},
    )

    assert "calendar" in refused.context["form"].errors
    assert not EventCategory.objects.filter(name="Talk").exists()
    assert EventCategory.objects.get(name="Walk").calendar == managed


def test_by_default_a_calendar_may_go_on_any_site(admin_client, site, other_site):
    form = admin_client.get(_url(Calendar, "add")).context["form"]

    assert set(form.fields["site"].queryset) == {site, other_site}


def test_by_default_the_only_site_is_hidden_and_assigned(admin_client, site):
    assert Site.objects.count() == 1

    form = admin_client.get(_url(Calendar, "add")).context["form"]

    assert "site" not in form.fields


def test_by_default_the_admin_manages_the_request_sites_calendars(
    admin_client,
    managed,
    outside,
):
    html = admin_client.get(_url(Calendar, "list")).content.decode()

    assert OUTSIDE in html
    assert MANAGED not in html
    response = admin_client.get(_url(Calendar, "edit", quote(managed.pk)))
    assert response.status_code == HTTPStatus.NOT_FOUND
