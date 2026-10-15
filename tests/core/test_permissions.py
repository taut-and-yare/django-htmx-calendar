import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.http import HttpResponse

from htmx_calendar.permissions import ACTION_ADD_EVENT
from htmx_calendar.permissions import ACTION_VIEW
from htmx_calendar.permissions import calendar_permission_required
from htmx_calendar.permissions import can

GRANT_ALL = "tests.core.policies.GrantAllPolicy"


@pytest.mark.django_db
def test_can_uses_the_default_policy(calendar, staff_user, regular_user):
    assert can(staff_user, ACTION_ADD_EVENT, calendar) is True
    assert can(regular_user, ACTION_ADD_EVENT, calendar) is False
    assert can(AnonymousUser(), ACTION_VIEW, calendar) is True


@pytest.mark.django_db
def test_can_uses_the_configured_policy(calendar, regular_user, settings):
    settings.CALENDAR_POLICY = GRANT_ALL

    assert can(regular_user, ACTION_ADD_EVENT, calendar) is True


@pytest.mark.django_db
def test_decorator_injects_calendar_kwarg(site, calendar, staff_user, rf):
    request = rf.get("/")
    request.user = staff_user
    request.site = site
    received = {}

    @calendar_permission_required(ACTION_ADD_EVENT)
    def my_view(request, calendar_slug, *, calendar, **kwargs):
        received["calendar"] = calendar
        return HttpResponse("ok")

    response = my_view(request, calendar_slug=calendar.slug)

    assert response.status_code == 200  # noqa: PLR2004
    assert received["calendar"].pk == calendar.pk


@pytest.mark.django_db
def test_decorator_redirects_unauthenticated(site, calendar, rf):
    request = rf.get("/")
    request.user = AnonymousUser()
    request.site = site

    @calendar_permission_required(ACTION_ADD_EVENT)
    def my_view(request, calendar_slug, **kwargs):
        return HttpResponse("ok")

    response = my_view(request, calendar_slug=calendar.slug)

    assert response.status_code == 302  # noqa: PLR2004
    assert "/accounts/login/" in response["Location"]


@pytest.mark.django_db
def test_decorator_raises_403_for_unauthorized(site, calendar, regular_user, rf):
    request = rf.get("/")
    request.user = regular_user
    request.site = site

    @calendar_permission_required(ACTION_ADD_EVENT)
    def my_view(request, calendar_slug, **kwargs):
        return HttpResponse("ok")

    with pytest.raises(PermissionDenied):
        my_view(request, calendar_slug=calendar.slug)


@pytest.mark.django_db
def test_decorator_returns_404_for_wrong_site_calendar(
    site,
    other_site,
    calendar,
    staff_user,
    rf,
):
    request = rf.get("/")
    request.user = staff_user
    request.site = other_site

    @calendar_permission_required(ACTION_ADD_EVENT)
    def my_view(request, calendar_slug, **kwargs):
        return HttpResponse("ok")

    with pytest.raises(Http404):
        my_view(request, calendar_slug=calendar.slug)
