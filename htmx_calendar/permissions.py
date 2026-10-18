"""Permission checks used by the calendar's views and templates.

The rules live in the policy named by ``CALENDAR_POLICY`` (see
``htmx_calendar.policy``). This module is the entry point the package calls,
and keeps the action constants importable from here.
"""

from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import get_object_or_404

from .actions import ACTION_ADD_EVENT
from .actions import ACTION_APPROVE_EVENT
from .actions import ACTION_DELETE_EVENT
from .actions import ACTION_EDIT_EVENT
from .actions import ACTION_PUBLISH_EVENT
from .actions import ACTION_VIEW
from .actions import WRITE_ACTIONS
from .models import Calendar
from .policy import get_policy

__all__ = [
    "ACTION_ADD_EVENT",
    "ACTION_APPROVE_EVENT",
    "ACTION_DELETE_EVENT",
    "ACTION_EDIT_EVENT",
    "ACTION_PUBLISH_EVENT",
    "ACTION_VIEW",
    "WRITE_ACTIONS",
    "audience_groups",
    "calendar_permission_required",
    "can",
    "refuse",
    "visible_membership_or_404",
    "visible_memberships",
    "visible_statuses",
]


def can(user, action, calendar, event=None):
    """Return whether ``user`` may perform ``action`` on ``calendar``."""
    return get_policy().can(user, action, calendar, event)


def visible_statuses(user, calendar):
    """Return the membership statuses ``user`` may see on ``calendar``."""
    return get_policy().visible_statuses(user, calendar)


def visible_memberships(user, calendar, memberships):
    """Return the memberships of ``calendar`` that ``user`` may see."""
    return get_policy().visible_memberships(user, calendar, memberships)


def visible_membership_or_404(request, calendar, event_pk):
    """Return the membership of event ``event_pk`` in ``calendar``, with its
    event loaded, if ``request.user`` may see it; raise ``Http404`` otherwise.

    Missing and hidden events answer alike. One query with the built-in
    policies: the policy narrows the lookup itself.
    """
    memberships = calendar.event_memberships.filter(
        event_id=event_pk,
        event__site=request.site,
    )
    visible = visible_memberships(request.user, calendar, memberships)
    return get_object_or_404(visible.select_related("event"))


def audience_groups(calendar):
    """Return the groups the event form may offer for ``calendar``."""
    return get_policy().audience_groups(calendar)


def refuse(request):
    """Answer a refused request.

    Authenticated users get 403. Anonymous users are sent to the login page;
    for an HTMX request that is an ``HX-Redirect`` header, so the browser
    leaves the page instead of swapping the login form into the grid.
    """
    if request.user.is_authenticated:
        raise PermissionDenied
    next_url = request.headers.get("HX-Current-URL") or request.get_full_path()
    login = redirect_to_login(next_url)
    if request.headers.get("HX-Request") == "true":
        return HttpResponse(status=204, headers={"HX-Redirect": login["Location"]})
    return login


def calendar_permission_required(action):
    """Resolve the calendar by slug on ``request.site`` and check ``action``.

    Usage::

        @calendar_permission_required(ACTION_ADD_EVENT)
        def my_view(request, calendar_slug, *, calendar, **kwargs): ...

    A calendar of another site answers 404. A refused request is answered by
    ``refuse``. The calendar is passed to the view as ``calendar``.
    """

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, calendar_slug, *args, **kwargs):
            calendar = get_object_or_404(
                Calendar,
                slug=calendar_slug,
                site=request.site,
            )
            if not can(request.user, action, calendar):
                return refuse(request)
            return view_func(request, calendar_slug, *args, calendar=calendar, **kwargs)

        return _wrapped

    return decorator
