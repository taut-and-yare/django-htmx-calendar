import htmx_calendar
import pytest
from django.core.exceptions import ImproperlyConfigured

from htmx_calendar.apps import HtmxCalendarConfig


def test_ready_accepts_no_setting(settings):
    settings.CALENDRIER_PERMISSION_CHECK = None
    HtmxCalendarConfig("htmx_calendar", htmx_calendar).ready()


def test_ready_accepts_valid_callable(settings):
    settings.CALENDRIER_PERMISSION_CHECK = "tests.core.test_apps._good_check"
    HtmxCalendarConfig("htmx_calendar", htmx_calendar).ready()


def test_ready_raises_for_bad_module_path(settings):
    settings.CALENDRIER_PERMISSION_CHECK = "htmx_calendar.nonexistent.module.fn"
    with pytest.raises(ImproperlyConfigured):
        HtmxCalendarConfig("htmx_calendar", htmx_calendar).ready()


def test_ready_raises_for_non_callable(settings):
    settings.CALENDRIER_PERMISSION_CHECK = "tests.core.test_apps.NOT_CALLABLE"
    with pytest.raises(ImproperlyConfigured):
        HtmxCalendarConfig("htmx_calendar", htmx_calendar).ready()


NOT_CALLABLE = "I am a string, not a callable"


def _good_check(user, calendar, action):
    return True
