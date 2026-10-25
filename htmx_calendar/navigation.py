"""The URLs a grid leads to: its neighbours, today's grid, other views."""

from datetime import date

from django.urls import reverse
from django.utils import timezone

GRID_URL_ARGUMENTS = {
    "daily": ("year", "month", "day"),
    "weekly": ("year", "week"),
    "monthly": ("year", "month"),
    "yearly": ("year",),
}


def _reverse(calendar, mode, **kwargs):
    return reverse(
        f"htmx_calendar:{mode}",
        kwargs={"calendar_slug": calendar.slug, **kwargs},
    )


def grid_url(calendar, mode, ctx, prefix=""):
    """Return the URL of the grid ``ctx`` shows.

    With ``prefix="prev_"`` or ``"next_"``, the grid before or after it, from
    the ``prev_year``, ``next_month``… values of the context.
    """
    kwargs = {name: ctx[prefix + name] for name in GRID_URL_ARGUMENTS[mode]}
    return _reverse(calendar, mode, **kwargs)


def neighbour_urls(calendar, mode, ctx):
    """Return the URLs of the previous, next and today's ``mode`` grids."""
    return {
        "prev_url": grid_url(calendar, mode, ctx, "prev_"),
        "next_url": grid_url(calendar, mode, ctx, "next_"),
        # No date: the view takes today's when the request arrives.
        "today_url": _reverse(calendar, mode),
    }


def anchor_date(mode, ctx):
    """Return the date the grid ``ctx`` is on, where another view opens.

    The day view's day; for a week, month or year, today when it holds
    today, its first day otherwise.
    """
    if mode == "daily":
        return ctx["days"][0]["date"]
    today = timezone.localdate()
    if mode == "weekly":
        first = date.fromisocalendar(ctx["year"], ctx["week"], 1)
        holds_today = today.isocalendar()[:2] == (ctx["year"], ctx["week"])
    elif mode == "monthly":
        first = date(ctx["year"], ctx["month"], 1)
        holds_today = (today.year, today.month) == (ctx["year"], ctx["month"])
    else:
        first = date(ctx["year"], 1, 1)
        holds_today = today.year == ctx["year"]
    return today if holds_today else first


def date_url(calendar, mode, day):
    """Return the URL of the ``mode`` grid that holds ``day``."""
    iso = day.isocalendar()
    kwargs = {
        "daily": {"year": day.year, "month": day.month, "day": day.day},
        "weekly": {"year": iso.year, "week": iso.week},
        "monthly": {"year": day.year, "month": day.month},
        "yearly": {"year": day.year},
    }[mode]
    return _reverse(calendar, mode, **kwargs)


def view_urls(calendar, views, mode, ctx):
    """Return ``(view, url)`` for each of ``views``, opening on the grid's date."""
    day = anchor_date(mode, ctx)
    return [(view, date_url(calendar, view, day)) for view in views]
