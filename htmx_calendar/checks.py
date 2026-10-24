"""System checks for the CALENDAR_* settings."""

from django.conf import settings
from django.core.checks import Error
from django.core.checks import Warning  # noqa: A004
from django.core.checks import register

from .labels import LabelProvider
from .options import OPTION_NAMES
from .options import import_from_setting
from .options import is_valid_option
from .policy import CalendarPolicy


IMPORT_ERRORS = (ImportError, AttributeError, ValueError)


def _check_policy():
    path = getattr(settings, "CALENDAR_POLICY", None)
    if not path:
        return []
    try:
        policy = import_from_setting(path)
    except IMPORT_ERRORS as exc:
        return [
            Error(
                f"CALENDAR_POLICY {path!r} cannot be imported: {exc}",
                id="htmx_calendar.E001",
            ),
        ]
    if not (isinstance(policy, type) and issubclass(policy, CalendarPolicy)):
        return [
            Error(
                f"CALENDAR_POLICY {path!r} is not a CalendarPolicy subclass.",
                id="htmx_calendar.E001",
            ),
        ]
    return []


def _check_rules():
    path = getattr(settings, "CALENDAR_RULES", None)
    if not path:
        return []
    try:
        rules = import_from_setting(path)
    except IMPORT_ERRORS as exc:
        return [
            Error(
                f"CALENDAR_RULES {path!r} cannot be imported: {exc}",
                id="htmx_calendar.E002",
            ),
        ]
    if not callable(rules):
        return [
            Error(
                f"CALENDAR_RULES {path!r} is not callable.",
                id="htmx_calendar.E002",
            ),
        ]
    return []


def _check_defaults():
    errors = []
    for name, value in getattr(settings, "CALENDAR_DEFAULTS", {}).items():
        if name not in OPTION_NAMES:
            errors.append(
                Error(
                    f"CALENDAR_DEFAULTS has an unknown option {name!r}.",
                    id="htmx_calendar.E003",
                ),
            )
        elif not is_valid_option(name, value):
            errors.append(
                Error(
                    f"CALENDAR_DEFAULTS[{name!r}] = {value!r} is not valid.",
                    id="htmx_calendar.E003",
                ),
            )
    return errors


def _check_editable_options():
    names = getattr(settings, "CALENDAR_EDITABLE_OPTIONS", OPTION_NAMES)
    if not isinstance(names, list | tuple | set | frozenset):
        return [
            Error(
                "CALENDAR_EDITABLE_OPTIONS must be a list of option names.",
                id="htmx_calendar.E005",
            ),
        ]
    return [
        Error(
            f"CALENDAR_EDITABLE_OPTIONS has an unknown option {name!r}.",
            id="htmx_calendar.E005",
        )
        for name in names
        if name not in OPTION_NAMES
    ]


def _check_label_providers():
    errors = []
    for name, path in getattr(settings, "CALENDAR_LABEL_PROVIDERS", {}).items():
        try:
            provider = import_from_setting(path)
        except IMPORT_ERRORS as exc:
            errors.append(
                Error(
                    f"CALENDAR_LABEL_PROVIDERS[{name!r}] {path!r} cannot be "
                    f"imported: {exc}",
                    id="htmx_calendar.E004",
                ),
            )
            continue
        if not (isinstance(provider, type) and issubclass(provider, LabelProvider)):
            errors.append(
                Error(
                    f"CALENDAR_LABEL_PROVIDERS[{name!r}] {path!r} is not a "
                    "LabelProvider subclass.",
                    id="htmx_calendar.E004",
                ),
            )
    return errors


def _check_leftovers():
    leftovers = sorted(name for name in dir(settings) if name.startswith("CALENDRIER_"))
    if not leftovers:
        return []
    return [
        Warning(
            f"{', '.join(leftovers)} {'is' if len(leftovers) == 1 else 'are'} "
            "no longer read.",
            hint="See the CHANGELOG for the CALENDAR_ settings that replace them.",
            id="htmx_calendar.W001",
        ),
    ]


@register()
def check_calendar_settings(app_configs=None, **kwargs):  # noqa: ARG001
    return [
        *_check_policy(),
        *_check_rules(),
        *_check_defaults(),
        *_check_editable_options(),
        *_check_label_providers(),
        *_check_leftovers(),
    ]
