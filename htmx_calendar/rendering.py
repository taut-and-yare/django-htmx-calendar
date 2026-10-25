"""The context calendar fragments are rendered with, for views and tags."""

import json

from django.urls import reverse

from .labels import calendar_providers
from .labels import group_labels
from .labels import used_labels
from .options import calendar_options
from .options import registered_template_sets
from .permissions import ACTION_EDIT_EVENT
from .permissions import can
from .permissions import visible_memberships
from .services import get_daily_context
from .services import get_monthly_context
from .services import get_weekly_context
from .services import get_yearly_context

CONTEXT_BUILDERS = {
    "daily": get_daily_context,
    "weekly": get_weekly_context,
    "monthly": get_monthly_context,
    "yearly": get_yearly_context,
}

TIME_GRID_MODES = ("daily", "weekly")

GRID_URL_ARGUMENTS = {
    "daily": ("year", "month", "day"),
    "weekly": ("year", "week"),
    "monthly": ("year", "month"),
    "yearly": ("year",),
}


def grid_url(calendar, mode, ctx):
    """Return the URL of the grid ``ctx`` shows, for the label filter."""
    kwargs = {name: ctx[name] for name in GRID_URL_ARGUMENTS[mode]}
    return reverse(
        f"htmx_calendar:{mode}",
        kwargs={"calendar_slug": calendar.slug, **kwargs},
    )


def embed_from_request(request):
    """Return the embed layer a request asks for: a registered ``set``."""
    name = request.GET.get("set") or request.POST.get("set")
    if name and name in registered_template_sets():
        return {"template_set": name}
    return {}


def embed_context(calendar, embed):
    """Return ``cal_options`` and ``cal_embed_vals`` for rendering ``calendar``.

    ``cal_embed_vals`` is the JSON for an ``hx-vals`` attribute: it makes every
    HTMX request sent from inside the rendered fragment repeat the embed's set.
    It is empty when the set does not come from the embed.
    """
    options = calendar_options(calendar, embed=embed)
    embedded_set = embed.get("template_set")
    if embedded_set and options.template_set == embedded_set:
        vals = json.dumps({"set": embedded_set})
    else:
        vals = ""
    return {"cal_options": options, "cal_embed_vals": vals}


def grid_context(request, calendar, mode, cal_context, label_keys=(), **date_kwargs):
    """Return the full context for one of the four grids.

    ``cal_context`` is what :func:`embed_context` returned for ``calendar``;
    ``label_keys`` are the selected labels (a request's ``label`` values).
    Only events ``request.user`` may see are shown. The calendar's
    ``label_display`` says whether a legend is shown (``legend`` or
    ``filter``), listing only labels those events carry, and whether
    ``label_keys`` narrow the grid (``filter`` only).
    """
    options = cal_context["cal_options"]
    providers = calendar_providers(calendar, options)
    visible = visible_memberships(
        request.user,
        calendar,
        calendar.event_memberships.all(),
    )
    labels = []
    if options.label_display != "none":
        labels = used_labels(calendar, providers, visible.values_list("event_id", flat=True))
    selected = []
    if options.label_display == "filter":
        offered = {label.key for label in labels}
        selected = [key for key in label_keys if key in offered]
    hours = {"visible_hours": options.visible_hours} if mode in TIME_GRID_MODES else {}
    ctx = CONTEXT_BUILDERS[mode](
        calendar,
        memberships=visible,
        label_keys=selected,
        providers=providers,
        **hours,
        **date_kwargs,
    )
    ctx.update(cal_context)
    ctx["cal_label_groups"] = group_labels(labels)
    ctx["cal_selected_labels"] = set(selected)
    ctx["cal_grid_url"] = grid_url(calendar, mode, ctx)
    ctx["cal_can_edit"] = can(request.user, ACTION_EDIT_EVENT, calendar)
    return ctx
