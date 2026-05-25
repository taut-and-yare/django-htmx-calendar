"""Pluggable permission system for calendrier.

Action constants define the operations that can be checked. The
``default_permission_check`` function provides sensible defaults: view is
public, all write actions require an active staff user.

To override, set ``CALENDRIER_PERMISSION_CHECK`` in Django settings to a
dotted path of a callable with signature ``(user, calendar, action) -> bool``.

The ``calendar_permission_required`` decorator resolves a calendar by slug
(scoped to ``request.site``), enforces authentication and permission, and
injects the resolved ``Calendar`` instance as a ``calendar`` keyword argument
into the wrapped view.
"""

from functools import wraps
from importlib import import_module

from django.conf import settings
from django.contrib.auth import REDIRECT_FIELD_NAME
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect

ACTION_VIEW = "view"
ACTION_ADD_EVENT = "add_event"
ACTION_EDIT_EVENT = "edit_event"
ACTION_DELETE_EVENT = "delete_event"
ACTION_PUBLISH_EVENT = "publish_event"
ACTION_APPROVE_EVENT = "approve_event"

WRITE_ACTIONS = frozenset({
    ACTION_ADD_EVENT,
    ACTION_EDIT_EVENT,
    ACTION_DELETE_EVENT,
    ACTION_PUBLISH_EVENT,
    ACTION_APPROVE_EVENT,
})


def default_permission_check(user, calendar, action):
    """Default permission logic: view is public; write requires active staff."""
    if action == ACTION_VIEW:
        return True
    return bool(getattr(user, "is_active", False) and getattr(user, "is_staff", False))


def _get_permission_check():
    """Return the configured permission callable, falling back to the default."""
    setting = getattr(settings, "CALENDRIER_PERMISSION_CHECK", None)
    if not setting:
        return default_permission_check
    module_path, attr = setting.rsplit(".", 1)
    module = import_module(module_path)
    return getattr(module, attr)


def check_permission(user, calendar, action):
    """Check whether ``user`` may perform ``action`` on ``calendar``."""
    return _get_permission_check()(user, calendar, action)


def calendar_permission_required(action):
    """Decorator factory that enforces site-scoped calendar lookup and permission.

    Usage::

        @calendar_permission_required(ACTION_ADD_EVENT)
        def my_view(request, calendar_slug, *, calendar, **kwargs):
            ...

    Behaviour:
    - Resolves ``Calendar`` by ``calendar_slug`` filtered to ``request.site``;
      raises ``Http404`` if not found (covers wrong-site isolation).
    - Redirects unauthenticated users to the login URL.
    - Raises ``PermissionDenied`` if the authenticated user lacks permission.
    - Injects the resolved calendar as a ``calendar`` keyword argument.
    """
    from .models import Calendar

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, calendar_slug, *args, **kwargs):
            calendar = get_object_or_404(
                Calendar,
                slug=calendar_slug,
                site=request.site,
            )

            if not request.user.is_authenticated:
                login_url = getattr(settings, "LOGIN_URL", "/accounts/login/")
                return redirect(
                    f"{login_url}?{REDIRECT_FIELD_NAME}={request.path}"
                )

            if not check_permission(request.user, calendar, action):
                raise PermissionDenied

            return view_func(request, calendar_slug, *args, calendar=calendar, **kwargs)

        return _wrapped

    return decorator
