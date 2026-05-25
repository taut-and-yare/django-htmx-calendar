import pytest
from django.core.exceptions import ImproperlyConfigured
from django.test import override_settings


def test_ready_accepts_no_setting():
    """No CALENDRIER_PERMISSION_CHECK set — ready() should not raise."""
    from htmx_calendar.apps import HtmxCalendarConfig
    config = HtmxCalendarConfig("htmx_calendar", __import__("htmx_calendar"))
    with override_settings(CALENDRIER_PERMISSION_CHECK=None):
        config.ready()  # should not raise


def test_ready_accepts_valid_callable():
    from htmx_calendar.apps import HtmxCalendarConfig
    config = HtmxCalendarConfig("htmx_calendar", __import__("htmx_calendar"))
    with override_settings(
        CALENDRIER_PERMISSION_CHECK="htmx_calendar.tests.test_apps._good_check"
    ):
        config.ready()  # should not raise


def test_ready_raises_for_bad_module_path():
    from htmx_calendar.apps import HtmxCalendarConfig
    config = HtmxCalendarConfig("htmx_calendar", __import__("htmx_calendar"))
    with pytest.raises(ImproperlyConfigured):
        with override_settings(
            CALENDRIER_PERMISSION_CHECK="htmx_calendar.nonexistent.module.fn"
        ):
            config.ready()


def test_ready_raises_for_non_callable():
    from htmx_calendar.apps import HtmxCalendarConfig
    config = HtmxCalendarConfig("htmx_calendar", __import__("htmx_calendar"))
    with pytest.raises(ImproperlyConfigured):
        with override_settings(
            CALENDRIER_PERMISSION_CHECK="htmx_calendar.tests.test_apps.NOT_CALLABLE"
        ):
            config.ready()


NOT_CALLABLE = "I am a string, not a callable"


def _good_check(user, calendar, action):
    return True
