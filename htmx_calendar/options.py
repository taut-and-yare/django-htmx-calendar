"""Per-calendar options and the chain that resolves them.

Each option is looked up, in order, in: the embed (a template tag, a Wagtail
block or page, an HTMX request), the calendar's own field, the project rule
(``CALENDAR_RULES``), the project defaults (``CALENDAR_DEFAULTS``) and the
package defaults. Blank values defer to the next layer; values naming
something that is not registered are skipped with a warning. The calendar's
own field is read only for the options editors may set
(``CALENDAR_EDITABLE_OPTIONS``).
"""

import logging
from dataclasses import dataclass
from importlib import import_module

from django.conf import settings
from django.utils.translation import gettext_lazy as _

logger = logging.getLogger(__name__)

VIEW_NAMES = ("monthly", "weekly", "daily", "yearly")
LABEL_DISPLAYS = ("none", "legend", "filter")
OPTION_NAMES = (
    "template_set",
    "label_providers",
    "views",
    "default_view",
    "label_display",
)
BUILTIN_LABEL_PROVIDERS = {"categories": "htmx_calendar.labels.CategoryProvider"}
PACKAGE_DEFAULTS = {
    "template_set": "",
    "label_providers": ["categories"],
    "views": list(VIEW_NAMES),
    "default_view": "monthly",
    "label_display": "none",
}


@dataclass(frozen=True)
class CalendarOptions:
    template_set: str
    label_providers: tuple[str, ...]
    views: tuple[str, ...]
    default_view: str
    label_display: str


def import_from_setting(path):
    """Import the object a dotted path names."""
    module_path, attr = path.rsplit(".", 1)
    return getattr(import_module(module_path), attr)


def editable_options():
    """Return the options editors may set on a calendar, in ``OPTION_NAMES`` order.

    ``CALENDAR_EDITABLE_OPTIONS`` lists them; every option by default. An
    option it leaves out is decided in code alone, by ``CALENDAR_RULES`` and
    ``CALENDAR_DEFAULTS``: the admin and the Wagtail snippet do not offer it,
    and a value already stored on a calendar is not read.
    """
    names = getattr(settings, "CALENDAR_EDITABLE_OPTIONS", OPTION_NAMES)
    return tuple(name for name in OPTION_NAMES if name in names)


def registered_template_sets():
    return dict(getattr(settings, "CALENDAR_TEMPLATE_SETS", {}))


def registered_label_providers():
    return {
        **BUILTIN_LABEL_PROVIDERS,
        **getattr(settings, "CALENDAR_LABEL_PROVIDERS", {}),
    }


PROJECT_DEFAULT_CHOICE = ("", _("Project default"))
PROJECT_DEFAULT_HELP = _("Tick none to use the project's default.")


def template_set_choices():
    return [PROJECT_DEFAULT_CHOICE, *registered_template_sets().items()]


def label_provider_choices():
    return [
        (name, _provider_verbose_name(name, path))
        for name, path in registered_label_providers().items()
    ]


def _provider_verbose_name(name, path):
    try:
        provider = import_from_setting(path)
    except (ImportError, AttributeError, ValueError):
        return name
    return getattr(provider, "verbose_name", "") or name


def view_choices():
    return [
        ("monthly", _("Month")),
        ("weekly", _("Week")),
        ("daily", _("Day")),
        ("yearly", _("Year")),
    ]


def default_view_choices():
    return [PROJECT_DEFAULT_CHOICE, *view_choices()]


def label_display_choices():
    return [
        PROJECT_DEFAULT_CHOICE,
        ("none", _("Nothing")),
        ("legend", _("Legend")),
        ("filter", _("Legend with filter")),
    ]


def is_valid_option(name, value):
    """Return whether ``value`` is acceptable for option ``name``."""
    if name == "template_set":
        return value == "" or value in registered_template_sets()
    if name == "label_providers":
        providers = registered_label_providers()
        return isinstance(value, list | tuple) and all(v in providers for v in value)
    if name == "views":
        return (
            isinstance(value, list | tuple)
            and len(value) > 0
            and all(v in VIEW_NAMES for v in value)
        )
    if name == "default_view":
        return value in VIEW_NAMES
    if name == "label_display":
        return value in LABEL_DISPLAYS
    return False


def _is_set(value):
    return value not in (None, "", [], ())


def _rule_values(calendar):
    path = getattr(settings, "CALENDAR_RULES", None)
    if not path:
        return {}
    return import_from_setting(path)(calendar) or {}


def calendar_options(calendar, embed=None):
    """Resolve the five options of ``calendar`` through the chain."""
    layers = [
        ("embed", embed or {}),
        ("calendar", {name: getattr(calendar, name) for name in editable_options()}),
        ("CALENDAR_RULES", _rule_values(calendar)),
        ("CALENDAR_DEFAULTS", getattr(settings, "CALENDAR_DEFAULTS", {})),
    ]
    resolved = {}
    for name in OPTION_NAMES:
        resolved[name] = PACKAGE_DEFAULTS[name]
        for source, values in layers:
            value = values.get(name)
            if not _is_set(value):
                continue
            if is_valid_option(name, value):
                resolved[name] = value
                break
            logger.warning(
                "Calendar %s: %s %r from %s is not registered; ignored.",
                calendar.pk,
                name,
                value,
                source,
            )
    views = tuple(resolved["views"])
    default_view = resolved["default_view"]
    if default_view not in views:
        default_view = views[0]
    return CalendarOptions(
        template_set=resolved["template_set"],
        label_providers=tuple(resolved["label_providers"]),
        views=views,
        default_view=default_view,
        label_display=resolved["label_display"],
    )
