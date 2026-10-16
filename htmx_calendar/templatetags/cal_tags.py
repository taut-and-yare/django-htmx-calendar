from django import template
from django.template.loader import render_to_string
from django.template.loader import select_template
from django.templatetags.static import static
from django.utils.html import format_html

from htmx_calendar.permissions import ACTION_VIEW
from htmx_calendar.permissions import can
from htmx_calendar.rendering import embed_context
from htmx_calendar.rendering import grid_context
from htmx_calendar.templating import template_names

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


@register.simple_tag(takes_context=True)
def cal_include(context, name, **kwargs):
    """Render the package template ``name`` from the calendar's template set.

    Usage::

        {% cal_include "monthly_day" %}
        {% cal_include "form_field" field=form.title %}

    Like ``{% include %}``, the template sees the whole context; keyword
    arguments are added for this template only. The set comes from
    ``cal_options.template_set``; without one, the package's template is used.
    The chosen template is kept in the render context, as ``{% include %}``
    keeps its own, so a template included in a loop is looked up once.
    """
    options = context.get("cal_options")
    template_set = getattr(options, "template_set", "") or ""
    chosen = context.render_context.dicts[0].setdefault("htmx_calendar.cal_include", {})
    key = (template_set, name)
    if key not in chosen:
        chosen[key] = select_template(template_names(name, template_set)).template
    with context.push(**kwargs):
        return chosen[key].render(context)


@register.simple_tag(takes_context=True)
def render_calendar(context, calendar, view=None, set=None):  # noqa: A002
    """Render a calendar's grid inline.

    Usage::

        {% render_calendar calendar %}
        {% render_calendar calendar view="monthly" set="compact" %}

    ``set`` is the embed layer of the calendar's options; ``view`` defaults to
    the calendar's default view. HTMX navigation inside the grid needs the
    package's URLs to be mounted. Needs ``request`` in the context; renders
    nothing without one, when the user may not view the calendar, or when
    ``view`` is not offered.
    """
    request = context.get("request")
    if request is None or calendar is None:
        return ""
    if not can(request.user, ACTION_VIEW, calendar):
        return ""
    cal_context = embed_context(calendar, {"template_set": set} if set else {})
    options = cal_context["cal_options"]
    mode = view or options.default_view
    if mode not in options.views:
        return ""
    return render_to_string(
        template_names(f"{mode}_grid", options.template_set),
        grid_context(request, calendar, mode, cal_context),
        request=request,
    )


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
