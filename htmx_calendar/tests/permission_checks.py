"""Permission callables for tests that override ``CALENDRIER_PERMISSION_CHECK``."""

from htmx_calendar.permissions import ACTION_ADD_EVENT
from htmx_calendar.permissions import ACTION_VIEW


def grant_all(user, calendar, action):  # noqa: ARG001
    """Allow every action, whatever the user's staff status."""
    return True


def grant_add_only(user, calendar, action):  # noqa: ARG001
    """Allow viewing and adding events, but not publishing or editing them."""
    return action in {ACTION_VIEW, ACTION_ADD_EVENT}
