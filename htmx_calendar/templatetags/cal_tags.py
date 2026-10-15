from django import template
from django.templatetags.static import static
from django.utils.html import format_html

from htmx_calendar.permissions import can

register = template.Library()


@register.simple_tag(takes_context=True)
def calendar_can(context, calendar, action, event=None):
    """Return whether the current user may perform ``action`` on ``calendar``.

    Usage::

        {% calendar_can calendar "add_event" as can_add %}
        {% calendar_can calendar "edit_event" event=e as can_edit %}

    Relies on the ``request`` context processor; without a request (or a
    calendar) it answers False.
    """
    request = context.get("request")
    user = getattr(request, "user", None)
    if user is None or calendar is None:
        return False
    return can(user, action, calendar, event)


@register.simple_tag
def htmx_calendar_assets():
    """Render the stylesheet and script the calendar templates depend on.

    Projects that render calendar fragments inside their own base template
    (rather than extending ``htmx_calendar/base.html``) should call this once
    in the head of that base template.
    """
    return format_html(
        '<link rel="stylesheet" href="{}">'
        '<script src="{}" defer></script>',
        static("htmx_calendar/htmx_calendar.css"),
        static("htmx_calendar/htmx_calendar.js"),
    )


@register.simple_tag(name="range")
def range_tag(start, end=None):
    if end is None:
        start, end = 0, start
    return range(int(start), int(end))
