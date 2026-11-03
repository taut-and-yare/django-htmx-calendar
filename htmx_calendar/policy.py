"""Permission policies: who may do what with a calendar and its events.

``CALENDAR_POLICY`` names the policy class; ``DefaultPolicy`` is used when it
is not set. Subclass ``CalendarPolicy`` and override what you need.
"""

from functools import cache

from django.conf import settings
from django.contrib.auth.models import Group
from django.contrib.sites.models import Site
from django.core.signals import setting_changed
from django.db.models import Q

from .actions import ACTION_ADD_EVENT
from .actions import ACTION_APPROVE_EVENT
from .actions import ACTION_DELETE_EVENT
from .actions import ACTION_EDIT_EVENT
from .actions import ACTION_PUBLISH_EVENT
from .actions import ACTION_VIEW
from .models import Calendar
from .models import Event
from .models import EventInCalendar
from .options import import_from_setting

DEFAULT_POLICY = "htmx_calendar.policy.DefaultPolicy"


class CalendarPolicy:
    """Base class for policies."""

    def can(self, user, action, calendar, event=None):
        """Return whether ``user`` may perform ``action``.

        ``event`` is given for actions on an existing event. ``can`` is also
        asked with ``event=None`` (for example ``edit_event`` from
        ``visible_statuses``, ``add_event`` and ``view``), meaning "may the
        user do this on this calendar at all"; implementations must handle it.
        """
        raise NotImplementedError

    def visible_statuses(self, user, calendar):
        """Return the membership statuses ``user`` sees on ``calendar``.

        Users who may edit events see every status; others see published
        events only.
        """
        if self.can(user, ACTION_EDIT_EVENT, calendar):
            return set(EventInCalendar.Status.values)
        return {EventInCalendar.Status.PUBLISHED}

    def visible_memberships(self, user, calendar, memberships):
        """Narrow ``memberships`` (``EventInCalendar`` rows of ``calendar``) to
        those ``user`` may see.

        Keeps the statuses of ``visible_statuses``; unless ``user`` may edit
        the calendar's events, keeps only events whose own audience admits
        ``user``. Viewing the calendar itself (``can(user, "view", calendar)``)
        is checked by the views and tags. Override it for any other rule; it
        must return a queryset of ``memberships``.
        """
        memberships = memberships.filter(
            status__in=self.visible_statuses(user, calendar),
        )
        if self.can(user, ACTION_EDIT_EVENT, calendar):
            return memberships
        return memberships.filter(event__in=audience_events(user))

    def audience_groups(self, calendar):  # noqa: ARG002
        """Return the groups the event form may offer for ``calendar``."""
        return Group.objects.all()

    def admin_calendars(self, request):
        """Return the calendars ``request`` may manage in the Wagtail admin.

        The calendar and category snippets show nothing else: not in the
        listing, the chooser or the bulk actions, and any view of another
        calendar, or of its categories, answers 404.
        """
        return Calendar.objects.filter(site=request.site)

    def admin_sites(self, request):
        """Return the sites a calendar may belong to when ``request`` creates
        or edits it in the Wagtail admin.

        The calendar form offers only these. When there is exactly one, it
        hides the field and puts the calendar on that site.
        """
        return Site.objects.all()


class DefaultPolicy(CalendarPolicy):
    """Everyone may view; active staff may do everything else."""

    def can(self, user, action, calendar, event=None):
        if action == ACTION_VIEW:
            return True
        return bool(
            getattr(user, "is_active", False) and getattr(user, "is_staff", False),
        )


class ModelPermissionsPolicy(CalendarPolicy):
    """Everyone may view; writing follows Django's permissions on events.

    Wagtail's group permissions screen can grant these permissions.
    """

    PERMISSIONS = {
        ACTION_ADD_EVENT: "htmx_calendar.add_event",
        ACTION_EDIT_EVENT: "htmx_calendar.change_event",
        ACTION_DELETE_EVENT: "htmx_calendar.delete_event",
        ACTION_PUBLISH_EVENT: "htmx_calendar.publish_event",
        ACTION_APPROVE_EVENT: "htmx_calendar.publish_event",
    }

    def can(self, user, action, calendar, event=None):
        if action == ACTION_VIEW:
            return True
        permission = self.PERMISSIONS.get(action)
        return bool(permission and user.has_perm(permission))


def audience_events(user):
    """Return the events whose own audience admits ``user``, as a subquery."""
    admitted = Q(audience=Event.Audience.CALENDAR)
    if getattr(user, "is_authenticated", False):
        admitted |= Q(audience=Event.Audience.AUTHENTICATED)
        admitted |= Q(
            audience=Event.Audience.GROUPS,
            audience_groups__in=user.groups.all(),
        )
    return Event.objects.filter(admitted).values("pk")


@cache
def get_policy():
    """Return the configured policy instance."""
    path = getattr(settings, "CALENDAR_POLICY", None) or DEFAULT_POLICY
    return import_from_setting(path)()


def _forget_policy(*, setting, **kwargs):
    if setting == "CALENDAR_POLICY":
        get_policy.cache_clear()


setting_changed.connect(_forget_policy)
