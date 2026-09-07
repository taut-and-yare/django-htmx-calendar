from django import template
from django.templatetags.static import static
from django.utils.html import format_html

register = template.Library()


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
