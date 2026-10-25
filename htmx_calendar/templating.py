"""Template short names and template sets.

Every package template has a short name, its file name without extension. A
template set is a directory ``htmx_calendar/sets/<set>/`` holding
``<name>.html`` files for the templates it replaces; a template the set does
not hold falls back to the package's own.
"""

PAGE_TEMPLATES = frozenset({
    "base",
    "cms_monthly_calendar",
    "daily_calendar",
    "day_events",
    "event_detail",
    "modal_form",
    "monthly_calendar",
    "weekly_calendar",
    "yearly_calendar",
})


def template_path(name):
    """Return the package's own path for the template called ``name``."""
    if name in PAGE_TEMPLATES:
        return f"htmx_calendar/{name}.html"
    return f"htmx_calendar/components/{name}.html"


def template_names(name, template_set=""):
    """Return the paths to try for ``name``: the set's file first, if any."""
    if template_set:
        return [f"htmx_calendar/sets/{template_set}/{name}.html", template_path(name)]
    return [template_path(name)]
