"""Calendar view functions for full pages and partial HTMX swaps."""

import json
from datetime import date
from datetime import timedelta

from django.http import Http404
from django.http import HttpRequest
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.shortcuts import render
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_GET
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_POST
from recurrence import Recurrence

from .calendar_utils import WEEKDAYS_ABBR
from .calendar_utils import enrich_context_with_events
from .calendar_utils import get_daily_context
from .calendar_utils import get_monthly_context
from .calendar_utils import get_weekly_context
from .calendar_utils import get_yearly_context
from .forms import AddEventForm
from .models import Calendar
from .models import Event
from .models import EventInCalendar
from .permissions import (
    ACTION_ADD_EVENT,
    ACTION_DELETE_EVENT,
    ACTION_EDIT_EVENT,
    calendar_permission_required,
    check_permission,
)
from .services import bounds_from_context
from .services import occurrences_for_calendar_between


def get_template_for_mode(mode: str, request: HttpRequest) -> str:
    """Return the correct template (page vs grid) depending on HTMX."""
    if request.headers.get("HX-Request") == "true":
        return f"components/{mode}_grid.html"
    return f"calendrier/{mode}_calendar.html"


@require_GET
def daily_view(
    request: HttpRequest,
    calendar_slug: str,
    year: int | None = None,
    month: int | None = None,
    day: int | None = None,
) -> HttpResponse:
    """Return the full daily page view (grid) for the given date and calendar."""
    # Resolve target day
    if year is None and month is None and day is None:
        target = timezone.localdate()
        year, month, day = target.year, target.month, target.day
    elif None in (year, month, day):
        msg = "Either year, month and day must all be provided, or none."
        raise Http404(msg)

    calendar = get_object_or_404(
        Calendar,
        slug=calendar_slug,
        site=request.site,
    )

    ctx = get_daily_context(year=year, month=month, day=day)
    start, end = bounds_from_context(ctx)

    occurrences = occurrences_for_calendar_between(
        calendar,
        start,
        end,
        include_statuses={EventInCalendar.Status.PUBLISHED},
    )
    enrich_context_with_events(ctx, occurrences, mode="daily")

    # Navigation
    # Daily context stores the target date under the single day entry.
    d = ctx["days"][0]["date"]
    prev_date = d - timedelta(days=1)
    next_date = d + timedelta(days=1)

    ctx.update(
        {
            "calendar": calendar,
            "view_mode": "daily",
            "all_modes": ["daily", "weekly", "monthly", "yearly"],
            "WEEKDAYS_ABBR": WEEKDAYS_ABBR,
            "now": timezone.now(),
            "prev_year": prev_date.year,
            "prev_month": prev_date.month,
            "prev_day": prev_date.day,
            "next_year": next_date.year,
            "next_month": next_date.month,
            "next_day": next_date.day,
            "add_event_form": AddEventForm(calendar=calendar),
        },
    )

    template = get_template_for_mode("daily", request)
    return render(request, template, ctx)


@require_GET
def weekly_view(
    request: HttpRequest,
    calendar_slug: str,
    year: int | None = None,
    week: int | None = None,
) -> HttpResponse:
    """Return the full weekly page view (grid) for the given week and calendar."""
    # Resolve target ISO week
    if year is None and week is None:
        iso = timezone.localdate().isocalendar()
        year, week = iso.year, iso.week
    elif None in (year, week):
        msg = "Either both year and week must be provided, or neither."
        raise Http404(msg)

    calendar = get_object_or_404(
        Calendar,
        slug=calendar_slug,
        site=request.site,
    )

    ctx = get_weekly_context(year=year, week=week)
    start, end = bounds_from_context(ctx)

    occurrences = occurrences_for_calendar_between(
        calendar,
        start,
        end,
        include_statuses={EventInCalendar.Status.PUBLISHED},
    )
    enrich_context_with_events(ctx, occurrences, mode="weekly")

    # Navigation: compute adjacent ISO weeks via Monday dates
    week_start = date.fromisocalendar(year, week, 1)
    prev_iso = (week_start - timedelta(days=7)).isocalendar()
    next_iso = (week_start + timedelta(days=7)).isocalendar()

    ctx.update(
        {
            "calendar": calendar,
            "view_mode": "weekly",
            "all_modes": ["daily", "weekly", "monthly", "yearly"],
            "WEEKDAYS_ABBR": WEEKDAYS_ABBR,
            "now": timezone.now(),
            "prev_year": prev_iso.year,
            "prev_week": prev_iso.week,
            "next_year": next_iso.year,
            "next_week": next_iso.week,
            "add_event_form": AddEventForm(calendar=calendar),
        },
    )

    template = get_template_for_mode("weekly", request)
    return render(request, template, ctx)


@require_GET
def monthly_view(
    request: HttpRequest,
    calendar_slug: str,
    year: int | None = None,
    month: int | None = None,
) -> HttpResponse:
    """Return the full monthly page view (grid) for the given month and calendar."""

    if year is None and month is None:
        # Default to current month if no date provided
        now = timezone.now()
        year = now.year
        month = now.month
    elif None in (year, month):
        msg = "Either both year and month must be provided, or neither."
        raise Http404(msg)

    calendar = get_object_or_404(
        Calendar,
        slug=calendar_slug,
        site=request.site,
    )

    # Build date grid context
    ctx = get_monthly_context(month=month, year=year)

    # Compute time bounds for the grid
    start, end = bounds_from_context(ctx)

    # Fetch occurrences (public view: only published)
    occurrences = occurrences_for_calendar_between(
        calendar,
        start,
        end,
        include_statuses={EventInCalendar.Status.PUBLISHED},
    )

    # Attach occurrences to day dicts
    enrich_context_with_events(ctx, occurrences, mode="monthly")

    # prev month
    if month == 1:
        prev_year, prev_month = year - 1, 12
    else:
        prev_year, prev_month = year, month - 1

    # next month
    if month == 12:  # noqa: PLR2004
        next_year, next_month = year + 1, 1
    else:
        next_year, next_month = year, month + 1

    ctx.update(
        {
            "calendar": calendar,
            "view_mode": "monthly",
            "all_modes": ["daily", "weekly", "monthly", "yearly"],
            "WEEKDAYS_ABBR": WEEKDAYS_ABBR,
            "now": timezone.now(),
            "prev_year": prev_year,
            "prev_month": prev_month,
            "next_year": next_year,
            "next_month": next_month,
            "add_event_form": AddEventForm(calendar=calendar),
        },
    )

    template = get_template_for_mode("monthly", request)
    return render(request, template, ctx)


@require_GET
def yearly_view(
    request: HttpRequest,
    calendar_slug: str,
    year: int | None = None,
) -> HttpResponse:
    """Return the full yearly page view (grid) for the given year and calendar."""
    # Resolve target year
    if year is None:
        year = timezone.localdate().year

    calendar = get_object_or_404(
        Calendar,
        slug=calendar_slug,
        site=request.site,
    )

    ctx = get_yearly_context(year=year)
    start, end = bounds_from_context(ctx)

    occurrences = occurrences_for_calendar_between(
        calendar,
        start,
        end,
        include_statuses={EventInCalendar.Status.PUBLISHED},
    )
    enrich_context_with_events(ctx, occurrences, mode="yearly")

    ctx.update(
        {
            "calendar": calendar,
            "view_mode": "yearly",
            "all_modes": ["daily", "weekly", "monthly", "yearly"],
            "WEEKDAYS_ABBR": WEEKDAYS_ABBR,
            "now": timezone.now(),
            "prev_year": year - 1,
            "next_year": year + 1,
            "add_event_form": AddEventForm(calendar=calendar),
        },
    )

    template = get_template_for_mode("yearly", request)
    return render(request, template, ctx)


@calendar_permission_required(ACTION_ADD_EVENT)
@require_http_methods(["GET", "POST"])
def add_event_view(
    request: HttpRequest,
    calendar_slug: str,
    *,
    calendar: "Calendar",
    **kwargs,
) -> HttpResponse:
    """
    Add an event to a calendar.

    GET:
        returns a minimal HTML form (HTMX/modal friendly).

    POST:
        creates:
            - Event
            - EventInCalendar membership
            - optional categories

    HTMX:
        returns 204 with HX-Redirect header.
    """

    if request.method == "POST":
        form = AddEventForm(request.POST, calendar=calendar)

        if form.is_valid():
            start_dt = form.cleaned_data["dtstart"]

            event = Event.objects.create(
                site=request.site,
                title=form.cleaned_data["title"],
                dtstart=start_dt,
                duration=form.cleaned_data["duration"],
                location=form.cleaned_data.get("location", ""),
                description=form.cleaned_data.get("description", ""),
                unavailability=form.cleaned_data.get("unavailability", False),
                recurrences=Recurrence(rdates=[start_dt]),
            )

            status = (
                EventInCalendar.Status.PUBLISHED
                if request.user.is_staff
                else EventInCalendar.Status.PENDING
            )

            membership = EventInCalendar.objects.create(
                event=event,
                calendar=calendar,
                status=status,
            )

            categories = form.cleaned_data.get("category_ids")
            if categories:
                membership.categories.add(*categories)

            return HttpResponse(
                status=204,
                headers={
                    "HX-Trigger": json.dumps(
                        {
                            f"calendar:{calendar_slug}:changed": True,
                            "closeModal": True,
                        },
                    ),
                },
            )

    else:
        form = AddEventForm(calendar=calendar)

    return render(
        request,
        "calendrier/modal_form.html",
        {"form": form, "calendar": calendar, "can_edit": True},
    )


@require_http_methods(["GET", "POST"])
def edit_event_view(
    request: HttpRequest,
    calendar_slug: str,
    event_pk: int,
) -> HttpResponse:
    """Edit an existing event linked to a calendar."""
    calendar = get_object_or_404(Calendar, slug=calendar_slug, site=request.site)
    event = get_object_or_404(Event, pk=event_pk, site=request.site)
    # Verify the event belongs to this calendar.
    get_object_or_404(EventInCalendar, event=event, calendar=calendar)

    if request.method == "POST":
        if not check_permission(request.user, calendar, ACTION_EDIT_EVENT):
            return HttpResponse(status=403)
        form = AddEventForm(request.POST, instance=event, calendar=calendar)
        if form.is_valid():
            form.save()
            return HttpResponse(
                status=204,
                headers={
                    "HX-Trigger": json.dumps(
                        {
                            f"calendar:{calendar_slug}:changed": True,
                            "closeModal": True,
                        },
                    ),
                },
            )
    else:
        form = AddEventForm(instance=event, calendar=calendar)

    initial_recurrent = bool(
        event.recurrences and getattr(event.recurrences, "rrules", None),
    )
    initial_unavailability = event.unavailability
    form_action_url = request.path

    return render(
        request,
        "calendrier/modal_form.html",
        {
            "form": form,
            "calendar": calendar,
            "form_action_url": form_action_url,
            "modal_title": _("Edit event"),
            "initial_recurrent": "true" if initial_recurrent else "false",
            "initial_unavailability": "true" if initial_unavailability else "false",
            "can_edit": check_permission(request.user, calendar, ACTION_EDIT_EVENT),
            "event_pk": event.pk,
        },
    )


@calendar_permission_required(ACTION_DELETE_EVENT)
@require_POST
def delete_event_view(
    request: HttpRequest,
    calendar_slug: str,
    event_pk: int,
    *,
    calendar: "Calendar",
    **kwargs,
) -> HttpResponse:
    """Delete an event from a calendar. Only the event owner or staff may delete."""
    event = get_object_or_404(Event, pk=event_pk, site=request.site)
    get_object_or_404(EventInCalendar, event=event, calendar=calendar)
    event.delete()
    return HttpResponse(
        status=204,
        headers={
            "HX-Trigger": json.dumps(
                {
                    f"calendar:{calendar_slug}:changed": True,
                    "closeModal": True,
                },
            ),
        },
    )


# HTMX swap views for partial updates without a full page reload
@require_GET
def daily_swap_day(
    request: HttpRequest,
    calendar_slug: str,
    year: int,
    month: int,
    day: int,
) -> HttpResponse:
    """Return the partial daily component for HTMX swaps for the given date."""
    return HttpResponse("Not Implemented", status=501)


@require_GET
def weekly_swap_day(
    request: HttpRequest,
    calendar_slug: str,
    iso_date: str,
) -> HttpResponse:
    """Return the partial weekly component for HTMX swaps for the given ISO date."""
    return HttpResponse("Not Implemented", status=501)


@require_GET
def monthly_swap_day(
    request: HttpRequest,
    calendar_slug: str,
    iso_date: str,
) -> HttpResponse:
    """Return the partial monthly component for HTMX swaps for the given ISO date."""
    return HttpResponse("Not Implemented", status=501)


@require_GET
def yearly_swap_month(
    request: HttpRequest,
    calendar_slug: str,
    year: int,
    month: int,
) -> HttpResponse:
    """Return the partial yearly component for HTMX swaps for the given month."""
    return HttpResponse("Not Implemented", status=501)
