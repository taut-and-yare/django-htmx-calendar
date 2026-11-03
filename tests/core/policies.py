"""Policies that tests select through CALENDAR_POLICY."""

from copy import copy

from django.contrib.auth.models import Group
from django.contrib.sites.models import Site

from htmx_calendar.models import Calendar
from htmx_calendar.permissions import ACTION_ADD_EVENT
from htmx_calendar.permissions import ACTION_VIEW
from htmx_calendar.policy import CalendarPolicy
from htmx_calendar.policy import DefaultPolicy


class GrantAllPolicy(CalendarPolicy):
    """Allow every action, whatever the user's staff status."""

    def can(self, user, action, calendar, event=None):
        return True


class GrantAddOnlyPolicy(CalendarPolicy):
    """Allow viewing and adding events, but not publishing or editing them."""

    def can(self, user, action, calendar, event=None):
        return action in {ACTION_VIEW, ACTION_ADD_EVENT}


class PrivatePolicy(CalendarPolicy):
    """Only authenticated users may view; nobody may write."""

    def can(self, user, action, calendar, event=None):
        return action == ACTION_VIEW and user.is_authenticated


class NobodyPolicy(CalendarPolicy):
    """Refuse everything."""

    def can(self, user, action, calendar, event=None):
        return False


class RecordingPolicy(CalendarPolicy):
    """Allow everything and record each ``(action, event)`` asked about."""

    calls = []

    def can(self, user, action, calendar, event=None):
        # Copy: deleting the event clears its pk, which would break equality.
        RecordingPolicy.calls.append((action, copy(event)))
        return True


class HideAllPolicy(DefaultPolicy):
    """Shows no event to anyone."""

    def visible_memberships(self, user, calendar, memberships):
        return memberships.none()


class CalendarGroupsPolicy(DefaultPolicy):
    """Offers only the groups named after the calendar: "<slug>-…"."""

    def audience_groups(self, calendar):
        return Group.objects.filter(name__startswith=f"{calendar.slug}-")


class PrivateSlugPolicy(DefaultPolicy):
    """Calendars whose slug starts with "private" are for logged-in users."""

    def can(self, user, action, calendar, event=None):
        if action == ACTION_VIEW and calendar.slug.startswith("private"):
            return user.is_authenticated
        return super().can(user, action, calendar, event)


class OtherSiteAdminPolicy(DefaultPolicy):
    """The Wagtail admin manages other.com's calendars, and only puts
    calendars there, whatever the request's site."""

    def admin_calendars(self, request):
        return Calendar.objects.filter(site__domain="other.com")

    def admin_sites(self, request):
        return Site.objects.filter(domain="other.com")


class TwoSitesAdminPolicy(OtherSiteAdminPolicy):
    """As ``OtherSiteAdminPolicy``, but calendars may also go on third.com."""

    def admin_sites(self, request):
        return Site.objects.filter(domain__in=["other.com", "third.com"])
