import pytest
from django.core import checks

from htmx_calendar.checks import check_calendar_settings


def _ids(messages):
    return [message.id for message in messages]


def test_no_calendar_settings_give_no_messages():
    assert check_calendar_settings() == []


def test_policy_that_cannot_be_imported(settings):
    settings.CALENDAR_POLICY = "htmx_calendar.nowhere.Policy"

    assert _ids(check_calendar_settings()) == ["htmx_calendar.E001"]


def test_policy_that_is_not_a_policy(settings):
    settings.CALENDAR_POLICY = "htmx_calendar.options.CalendarOptions"

    assert _ids(check_calendar_settings()) == ["htmx_calendar.E001"]


def test_valid_policy(settings):
    settings.CALENDAR_POLICY = "tests.core.policies.GrantAllPolicy"

    assert check_calendar_settings() == []


def test_rules_that_cannot_be_imported(settings):
    settings.CALENDAR_RULES = "htmx_calendar.nowhere.rules"

    assert _ids(check_calendar_settings()) == ["htmx_calendar.E002"]


def test_rules_that_are_not_callable(settings):
    settings.CALENDAR_RULES = "htmx_calendar.options.VIEW_NAMES"

    assert _ids(check_calendar_settings()) == ["htmx_calendar.E002"]


def test_valid_rules(settings):
    settings.CALENDAR_RULES = "tests.core.test_options.month_and_day_rule"

    assert check_calendar_settings() == []


def test_unknown_default_option(settings):
    settings.CALENDAR_DEFAULTS = {"colour": "red"}

    assert _ids(check_calendar_settings()) == ["htmx_calendar.E003"]


def test_invalid_default_value(settings):
    settings.CALENDAR_DEFAULTS = {"views": ["hourly"]}

    assert _ids(check_calendar_settings()) == ["htmx_calendar.E003"]


def test_default_hours_that_make_no_day(settings):
    settings.CALENDAR_DEFAULTS = {"visible_start_hour": 20, "visible_end_hour": 8}

    assert _ids(check_calendar_settings()) == ["htmx_calendar.E003"]


def test_valid_default_hours(settings):
    settings.CALENDAR_DEFAULTS = {"visible_start_hour": 8, "visible_end_hour": 20}

    assert check_calendar_settings() == []


def test_valid_defaults(settings):
    settings.CALENDAR_DEFAULTS = {"views": ["monthly"], "default_view": "monthly"}

    assert check_calendar_settings() == []


@pytest.mark.parametrize("value", ["checkboxes", True])
def test_invalid_default_label_display(settings, value):
    settings.CALENDAR_DEFAULTS = {"label_display": value}

    messages = check_calendar_settings()

    assert _ids(messages) == ["htmx_calendar.E003"]
    assert "is not valid" in messages[0].msg


def test_valid_default_label_display(settings):
    settings.CALENDAR_DEFAULTS = {"label_display": "filter"}

    assert check_calendar_settings() == []


def test_leftover_calendrier_setting_warns(settings):
    settings.CALENDRIER_BASE_TEMPLATE = "base.html"

    assert _ids(check_calendar_settings()) == ["htmx_calendar.W001"]


@pytest.mark.django_db
def test_checks_are_registered_with_django(settings):
    settings.CALENDAR_DEFAULTS = {"views": ["hourly"]}

    assert "htmx_calendar.E003" in _ids(checks.run_checks())


def test_label_provider_that_cannot_be_imported(settings):
    settings.CALENDAR_LABEL_PROVIDERS = {"tags": "htmx_calendar.nowhere.TagProvider"}

    assert _ids(check_calendar_settings()) == ["htmx_calendar.E004"]


def test_label_provider_that_is_not_a_provider(settings):
    settings.CALENDAR_LABEL_PROVIDERS = {"tags": "htmx_calendar.options.CalendarOptions"}

    assert _ids(check_calendar_settings()) == ["htmx_calendar.E004"]


def test_valid_label_provider(settings):
    settings.CALENDAR_LABEL_PROVIDERS = {"initials": "tests.core.labels.InitialProvider"}

    assert check_calendar_settings() == []


def test_editable_options_naming_an_unknown_option(settings):
    settings.CALENDAR_EDITABLE_OPTIONS = ["views", "colour"]

    assert _ids(check_calendar_settings()) == ["htmx_calendar.E005"]


def test_editable_options_given_as_a_string(settings):
    """A string would match option names by substring."""
    settings.CALENDAR_EDITABLE_OPTIONS = "views"

    assert _ids(check_calendar_settings()) == ["htmx_calendar.E005"]


def test_valid_editable_options(settings):
    settings.CALENDAR_EDITABLE_OPTIONS = ["label_display"]

    assert check_calendar_settings() == []
