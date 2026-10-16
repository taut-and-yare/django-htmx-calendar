"""The context calendar fragments are rendered with, for views and tags."""

import json

from .options import calendar_options
from .options import registered_template_sets
from .permissions import visible_statuses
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


def grid_context(request, calendar, mode, cal_context, **date_kwargs):
    """Return the full context for one of the four grids.

    ``cal_context`` is what :func:`embed_context` returned for ``calendar``.
    """
    ctx = CONTEXT_BUILDERS[mode](
        calendar,
        statuses=visible_statuses(request.user, calendar),
        **date_kwargs,
    )
    ctx.update(cal_context)
    return ctx
