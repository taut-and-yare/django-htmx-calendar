import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory, override_settings

from htmx_calendar.permissions import (
    ACTION_ADD_EVENT,
    ACTION_APPROVE_EVENT,
    ACTION_DELETE_EVENT,
    ACTION_EDIT_EVENT,
    ACTION_PUBLISH_EVENT,
    ACTION_VIEW,
    calendar_permission_required,
    check_permission,
    default_permission_check,
)


# --- default_permission_check ---

@pytest.mark.django_db
def test_default_allows_view_for_anonymous(calendar):
    user = AnonymousUser()
    assert default_permission_check(user, calendar, ACTION_VIEW) is True


@pytest.mark.django_db
def test_default_allows_view_for_any_user(calendar, regular_user):
    assert default_permission_check(regular_user, calendar, ACTION_VIEW) is True


@pytest.mark.django_db
@pytest.mark.parametrize("action", [
    ACTION_ADD_EVENT, ACTION_EDIT_EVENT, ACTION_DELETE_EVENT,
    ACTION_PUBLISH_EVENT, ACTION_APPROVE_EVENT,
])
def test_default_denies_write_for_non_staff(calendar, regular_user, action):
    assert default_permission_check(regular_user, calendar, action) is False


@pytest.mark.django_db
@pytest.mark.parametrize("action", [
    ACTION_ADD_EVENT, ACTION_EDIT_EVENT, ACTION_DELETE_EVENT,
    ACTION_PUBLISH_EVENT, ACTION_APPROVE_EVENT,
])
def test_default_allows_write_for_staff(calendar, staff_user, action):
    assert default_permission_check(staff_user, calendar, action) is True


# --- check_permission falls back to default ---

@pytest.mark.django_db
def test_check_permission_uses_default_when_no_setting(calendar, staff_user):
    with override_settings(CALENDRIER_PERMISSION_CHECK=None):
        assert check_permission(staff_user, calendar, ACTION_VIEW) is True
        assert check_permission(staff_user, calendar, ACTION_ADD_EVENT) is True


@pytest.mark.django_db
def test_check_permission_uses_configured_callable(calendar, regular_user):
    with override_settings(
        CALENDRIER_PERMISSION_CHECK="htmx_calendar.tests.test_permissions._allow_all"
    ):
        assert check_permission(regular_user, calendar, ACTION_ADD_EVENT) is True


def _allow_all(user, calendar, action):
    return True


# --- calendar_permission_required decorator ---

@pytest.mark.django_db
def test_decorator_injects_calendar_kwarg(site, calendar, staff_user):
    rf = RequestFactory()
    request = rf.get("/")
    request.user = staff_user
    request.site = site

    received = {}

    @calendar_permission_required(ACTION_ADD_EVENT)
    def my_view(request, calendar_slug, *, calendar, **kwargs):
        received["calendar"] = calendar
        from django.http import HttpResponse
        return HttpResponse("ok")

    response = my_view(request, calendar_slug=calendar.slug)
    assert response.status_code == 200
    assert received["calendar"].pk == calendar.pk


@pytest.mark.django_db
def test_decorator_redirects_unauthenticated(site, calendar):
    rf = RequestFactory()
    request = rf.get("/")
    request.user = AnonymousUser()
    request.site = site

    @calendar_permission_required(ACTION_ADD_EVENT)
    def my_view(request, calendar_slug, **kwargs):
        from django.http import HttpResponse
        return HttpResponse("ok")

    response = my_view(request, calendar_slug=calendar.slug)
    assert response.status_code == 302
    assert "/accounts/login/" in response["Location"]


@pytest.mark.django_db
def test_decorator_raises_403_for_unauthorized(site, calendar, regular_user):
    rf = RequestFactory()
    request = rf.get("/")
    request.user = regular_user
    request.site = site

    @calendar_permission_required(ACTION_ADD_EVENT)
    def my_view(request, calendar_slug, **kwargs):
        from django.http import HttpResponse
        return HttpResponse("ok")

    with pytest.raises(PermissionDenied):
        my_view(request, calendar_slug=calendar.slug)


@pytest.mark.django_db
def test_decorator_returns_404_for_wrong_site_calendar(site, other_site, calendar, staff_user):
    """Calendar belongs to `site`; request.site is `other_site` — should 404."""
    rf = RequestFactory()
    request = rf.get("/")
    request.user = staff_user
    request.site = other_site  # different site from calendar.site

    @calendar_permission_required(ACTION_ADD_EVENT)
    def my_view(request, calendar_slug, **kwargs):
        from django.http import HttpResponse
        return HttpResponse("ok")

    from django.http import Http404
    with pytest.raises(Http404):
        my_view(request, calendar_slug=calendar.slug)
