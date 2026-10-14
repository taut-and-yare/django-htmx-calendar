"""Calendar view functions for full pages and partial HTMX swaps."""

import json
from datetime import datetime
from datetime import timedelta

from django.http import Http404
from django.http import HttpRequest
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.shortcuts import render
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_GET
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_POST

from .forms import AddEventForm
from .models import Calendar
from .models import Event
from .models import EventInCalendar
from .permissions import (
    ACTION_ADD_EVENT,
    ACTION_DELETE_EVENT,
    ACTION_EDIT_EVENT,
    ACTION_PUBLISH_EVENT,
    calendar_permission_required,
    check_permission,
)
from .services import get_daily_context
from .services import get_monthly_context
from .services import get_weekly_context
from .services import get_yearly_context
from .services import occurrences_for_calendar_between


def get_template_for_mode(mode: str, request: HttpRequest) -> str:
    """Return the correct template (page vs grid) depending on HTMX."""
    if request.headers.get("HX-Request") == "true":
        return f"htmx_calendar/components/{mode}_grid.html"
    return f"htmx_calendar/{mode}_calendar.html"


@require_GET
def daily_view(
    request: HttpRequest,
    calendar_slug: str,
    year: int | None = None,
    month: int | None = None,
    day: int | None = None,
) -> HttpResponse:
    """Return the full daily page view (grid) for the given date and calendar."""
    if year is None and month is None and day is None:
        target = timezone.localdate()
        year, month, day = target.year, target.month, target.day
    elif None in (year, month, day):
        msg = "Either year, month and day must all be provided, or none."
        raise Http404(msg)

    calendar = get_object_or_404(Calendar, slug=calendar_slug, site=request.site)
    ctx = get_daily_context(calendar, year=year, month=month, day=day)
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
    if year is None and week is None:
        iso = timezone.localdate().isocalendar()
        year, week = iso.year, iso.week
    elif None in (year, week):
        msg = "Either both year and week must be provided, or neither."
        raise Http404(msg)

    calendar = get_object_or_404(Calendar, slug=calendar_slug, site=request.site)
    ctx = get_weekly_context(calendar, year=year, week=week)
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
        now = timezone.now()
        year, month = now.year, now.month
    elif None in (year, month):
        msg = "Either both year and month must be provided, or neither."
        raise Http404(msg)

    calendar = get_object_or_404(Calendar, slug=calendar_slug, site=request.site)
    ctx = get_monthly_context(calendar, year=year, month=month)
    template = get_template_for_mode("monthly", request)
    return render(request, template, ctx)


@require_GET
def yearly_view(
    request: HttpRequest,
    calendar_slug: str,
    year: int | None = None,
) -> HttpResponse:
    """Return the full yearly page view (grid) for the given year and calendar."""
    if year is None:
        year = timezone.localdate().year

    calendar = get_object_or_404(Calendar, slug=calendar_slug, site=request.site)
    ctx = get_yearly_context(calendar, year=year)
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
        creates the Event (with its recurrence rules and photo) and its
        EventInCalendar membership. The membership is published when the user
        may publish on this calendar, and pending otherwise.

    HTMX:
        returns 204 with an HX-Trigger that refreshes the grid and closes
        the modal.
    """

    if request.method == "POST":
        form = AddEventForm(request.POST, request.FILES, calendar=calendar)

        if form.is_valid():
            status = (
                EventInCalendar.Status.PUBLISHED
                if check_permission(request.user, calendar, ACTION_PUBLISH_EVENT)
                else EventInCalendar.Status.PENDING
            )
            form.save(status=status)

            return HttpResponse(
                status=204,
                headers={
                    "HX-Trigger": json.dumps(
                        {
                            f"calendar:{calendar_slug}:changed": True,
                            "close-modal": True,
                        },
                    ),
                },
            )

    else:
        form = AddEventForm(calendar=calendar)

    return render(
        request,
        "htmx_calendar/modal_form.html",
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
        form = AddEventForm(
            request.POST,
            request.FILES,
            instance=event,
            calendar=calendar,
        )
        if form.is_valid():
            form.save()
            return HttpResponse(
                status=204,
                headers={
                    "HX-Trigger": json.dumps(
                        {
                            f"calendar:{calendar_slug}:changed": True,
                            "close-modal": True,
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
        "htmx_calendar/modal_form.html",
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


def _parse_occurrence_start(value: str | None) -> datetime | None:
    """Parse the ``start`` query parameter of an occurrence link, if valid."""
    if not value:
        return None
    try:
        parsed = parse_datetime(value)
    except ValueError:
        return None
    if parsed is not None and timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed)
    return parsed


@require_GET
def event_detail_view(
    request: HttpRequest,
    calendar_slug: str,
    event_pk: int,
) -> HttpResponse:
    """Show a read-only summary of an event, for the modal.

    ``?start=<iso datetime>`` names the occurrence that was clicked, so a
    recurring event shows that occurrence's date rather than its first one.
    Events that are not published are only shown to users who may edit them.
    """
    calendar = get_object_or_404(Calendar, slug=calendar_slug, site=request.site)
    event = get_object_or_404(Event, pk=event_pk, site=request.site)
    membership = get_object_or_404(EventInCalendar, event=event, calendar=calendar)
    can_edit = check_permission(request.user, calendar, ACTION_EDIT_EVENT)

    if membership.status != EventInCalendar.Status.PUBLISHED and not can_edit:
        raise Http404

    start = _parse_occurrence_start(request.GET.get("start")) or event.dtstart
    end = start + timedelta(minutes=event.duration)

    return render(
        request,
        "htmx_calendar/event_detail.html",
        {
            "calendar": calendar,
            "event": event,
            "start": start,
            "end": end,
            "can_edit": can_edit,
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
                    "close-modal": True,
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
