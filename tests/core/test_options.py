import logging

import pytest

from htmx_calendar.options import OPTION_NAMES
from htmx_calendar.options import PACKAGE_DEFAULTS
from htmx_calendar.options import CalendarOptions
from htmx_calendar.options import calendar_options
from htmx_calendar.options import editable_options
from htmx_calendar.options import label_provider_choices

RULES = "tests.core.test_options.month_and_day_rule"
EMPTY_RULES = "tests.core.test_options.empty_rule"
FILTER_RULES = "tests.core.test_options.filter_rule"
SWITCH_RULES = "tests.core.test_options.switch_rule"


def month_and_day_rule(calendar):  # noqa: ARG001
    return {"template_set": "rule-set", "views": ["monthly", "daily"]}


def empty_rule(calendar):  # noqa: ARG001
    return None


def filter_rule(calendar):  # noqa: ARG001
    return {"label_display": "filter"}


def switch_rule(calendar):  # noqa: ARG001
    return {"label_display": True}


@pytest.fixture
def sets(settings):
    settings.CALENDAR_TEMPLATE_SETS = {
        "default-set": "Default set",
        "rule-set": "Rule set",
        "field-set": "Field set",
        "embed-set": "Embed set",
    }


@pytest.mark.django_db
def test_package_defaults_apply_without_settings(calendar):
    assert calendar_options(calendar) == CalendarOptions(
        template_set="",
        label_providers=("categories",),
        views=("monthly", "weekly", "daily", "yearly"),
        default_view="monthly",
        label_display="none",
        visible_start_hour=0,
        visible_end_hour=24,
    )


@pytest.mark.django_db
@pytest.mark.usefixtures("sets")
def test_settings_default_beats_package_default(calendar, settings):
    settings.CALENDAR_DEFAULTS = {"template_set": "default-set"}

    assert calendar_options(calendar).template_set == "default-set"


@pytest.mark.django_db
@pytest.mark.usefixtures("sets")
def test_rule_beats_settings_default(calendar, settings):
    settings.CALENDAR_DEFAULTS = {"template_set": "default-set"}
    settings.CALENDAR_RULES = RULES

    assert calendar_options(calendar).template_set == "rule-set"


@pytest.mark.django_db
@pytest.mark.usefixtures("sets")
def test_calendar_field_beats_rule(calendar, settings):
    settings.CALENDAR_RULES = RULES
    calendar.template_set = "field-set"

    assert calendar_options(calendar).template_set == "field-set"


@pytest.mark.django_db
@pytest.mark.usefixtures("sets")
def test_embed_beats_calendar_field(calendar):
    calendar.template_set = "field-set"

    options = calendar_options(calendar, embed={"template_set": "embed-set"})

    assert options.template_set == "embed-set"


@pytest.mark.django_db
def test_blank_field_defers_to_the_next_layer(calendar, settings):
    settings.CALENDAR_RULES = RULES
    calendar.views = []

    assert calendar_options(calendar).views == ("monthly", "daily")


@pytest.mark.django_db
def test_rule_returning_none_is_ignored(calendar, settings):
    settings.CALENDAR_RULES = EMPTY_RULES

    assert calendar_options(calendar).views == tuple(PACKAGE_DEFAULTS["views"])


@pytest.mark.django_db
def test_unregistered_value_falls_back_with_a_warning(calendar, settings, caplog):
    settings.CALENDAR_TEMPLATE_SETS = {}
    calendar.template_set = "removed-set"

    with caplog.at_level(logging.WARNING, logger="htmx_calendar.options"):
        options = calendar_options(calendar)

    assert options.template_set == ""
    assert "removed-set" in caplog.text


@pytest.mark.django_db
def test_default_view_outside_views_falls_back_to_the_first_view(calendar):
    calendar.views = ["daily", "monthly"]
    calendar.default_view = "yearly"

    assert calendar_options(calendar).default_view == "daily"


@pytest.mark.django_db
@pytest.mark.usefixtures("sets")
def test_options_are_stored_on_the_calendar(calendar):
    calendar.template_set = "field-set"
    calendar.label_providers = ["categories"]
    calendar.views = ["monthly"]
    calendar.default_view = "monthly"
    calendar.label_display = "legend"
    calendar.visible_start_hour = 8
    calendar.visible_end_hour = 20
    calendar.save()
    calendar.refresh_from_db()

    assert calendar_options(calendar) == CalendarOptions(
        template_set="field-set",
        label_providers=("categories",),
        views=("monthly",),
        default_view="monthly",
        label_display="legend",
        visible_start_hour=8,
        visible_end_hour=20,
    )


@pytest.mark.django_db
def test_visible_hours_follow_the_chain(calendar, settings):
    settings.CALENDAR_DEFAULTS = {"visible_start_hour": 8, "visible_end_hour": 22}
    calendar.visible_end_hour = 20

    options = calendar_options(calendar)

    assert (options.visible_start_hour, options.visible_end_hour) == (8, 20)


@pytest.mark.django_db
def test_midnight_is_a_start_hour_not_a_blank(calendar, settings):
    settings.CALENDAR_DEFAULTS = {"visible_start_hour": 8}
    calendar.visible_start_hour = 0

    assert calendar_options(calendar).visible_start_hour == 0


@pytest.mark.django_db
def test_hours_that_make_no_day_fall_back_to_every_hour(calendar, settings, caplog):
    settings.CALENDAR_DEFAULTS = {"visible_start_hour": 8}
    calendar.visible_end_hour = 6

    with caplog.at_level(logging.WARNING, logger="htmx_calendar.options"):
        options = calendar_options(calendar)

    assert (options.visible_start_hour, options.visible_end_hour) == (0, 24)
    assert "visible hours 8 to 6" in caplog.text


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("name", "value", "fallback"),
    [
        ("visible_start_hour", 24, 0),
        ("visible_start_hour", -1, 0),
        ("visible_start_hour", "8", 0),
        ("visible_start_hour", True, 0),
        ("visible_end_hour", 0, 24),
        ("visible_end_hour", 25, 24),
    ],
)
def test_an_hour_out_of_range_is_ignored(calendar, settings, name, value, fallback):
    settings.CALENDAR_DEFAULTS = {name: value}

    assert getattr(calendar_options(calendar), name) == fallback


@pytest.mark.django_db
def test_label_display_follows_the_chain(calendar, settings):
    settings.CALENDAR_DEFAULTS = {"label_display": "legend"}
    assert calendar_options(calendar).label_display == "legend"

    settings.CALENDAR_RULES = FILTER_RULES
    assert calendar_options(calendar).label_display == "filter"

    calendar.label_display = "none"
    assert calendar_options(calendar).label_display == "none"


@pytest.mark.django_db
def test_invalid_label_display_falls_back_with_a_warning(calendar, settings, caplog):
    settings.CALENDAR_DEFAULTS = {"label_display": "legend"}
    settings.CALENDAR_RULES = SWITCH_RULES

    with caplog.at_level(logging.WARNING, logger="htmx_calendar.options"):
        options = calendar_options(calendar)

    assert options.label_display == "legend"
    assert "label_display True from CALENDAR_RULES" in caplog.text


def test_provider_menu_shows_verbose_names(settings):
    settings.CALENDAR_LABEL_PROVIDERS = {"initials": "tests.core.labels.InitialProvider"}

    assert label_provider_choices() == [("categories", "Categories"), ("initials", "Initials")]


def test_provider_menu_falls_back_to_the_name(settings):
    settings.CALENDAR_LABEL_PROVIDERS = {"tags": "htmx_calendar.nowhere.TagProvider"}

    assert ("tags", "tags") in label_provider_choices()


def test_every_option_is_editable_by_default():
    assert editable_options() == OPTION_NAMES


def test_editable_options_keep_the_package_order(settings):
    settings.CALENDAR_EDITABLE_OPTIONS = ["label_display", "views"]

    assert editable_options() == ("views", "label_display")


@pytest.mark.django_db
def test_a_locked_option_ignores_the_calendar_value(calendar, settings, sets):
    """A value stored before the option was locked must not beat the rule."""
    calendar.template_set = "field-set"
    calendar.views = ["weekly"]
    calendar.label_display = "legend"
    settings.CALENDAR_RULES = RULES
    settings.CALENDAR_EDITABLE_OPTIONS = ["label_display"]

    options = calendar_options(calendar)

    assert options.template_set == "rule-set"
    assert options.views == ("monthly", "daily")
    assert options.label_display == "legend"


@pytest.mark.django_db
def test_the_embed_still_beats_a_locked_option(calendar, settings, sets):
    settings.CALENDAR_RULES = RULES
    settings.CALENDAR_EDITABLE_OPTIONS = []

    options = calendar_options(calendar, embed={"template_set": "embed-set"})

    assert options.template_set == "embed-set"
