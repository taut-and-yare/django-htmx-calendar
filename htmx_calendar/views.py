"""Calendar view functions for full pages and partial HTMX swaps."""

import json
from datetime import datetime
from datetime import timedelta

from django.http import Http404
from django.http import HttpRequest
from django.http import HttpResponse
from django.shortcuts import redirect
from django.shortcuts import render
from django.template.loader import select_template
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_GET
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_POST

from .calendar_utils import period_start
from .forms import AddEventForm
from .labels import calendar_providers
from .labels import labels_by_event
from .models import Calendar
from .models import EventInCalendar
from .options import calendar_options
from .permissions import ACTION_ADD_EVENT
from .permissions import ACTION_DELETE_EVENT
from .permissions import ACTION_EDIT_EVENT
from .permissions import ACTION_PUBLISH_EVENT
from .permissions import ACTION_VIEW
from .permissions import calendar_permission_required
from .permissions import can
from .permissions import refuse
from .permissions import visible_membership_or_404
from .rendering import embed_context
from .rendering import embed_from_request
from .rendering import grid_context
from .services import occurrences_for_calendar_between
from .sources import existing_source
from .sources import links_for
from .sources import source_links
from .templating import template_names


def _period_or_404(mode, **date_kwargs):
    try:
        period_start(mode, **date_kwargs)
    except ValueError as exc:
        raise Http404 from exc


def _render_grid(request, calendar, mode, **date_kwargs):
    """Render one of the four grids, if the calendar offers it and the date exists."""
    cal_context = embed_context(calendar, embed_from_request(request))
    options = cal_context["cal_options"]
    if mode not in options.views:
        raise Http404
    _period_or_404(mode, **date_kwargs)
    ctx = grid_context(
        request,
        calendar,
        mode,
        cal_context,
        label_keys=request.GET.getlist("label"),
        **date_kwargs,
    )
    if request.headers.get("HX-Request") == "true":
        names = template_names(f"{mode}_grid", options.template_set)
    else:
        names = template_names(f"{mode}_calendar", options.template_set)
        ctx["cal_base"] = select_template(template_names("base", options.template_set))
    return render(request, names, ctx)


@calendar_permission_required(ACTION_VIEW)
@require_GET
def daily_view(
    request: HttpRequest,
    calendar_slug: str,  # noqa: ARG001
    year: int | None = None,
    month: int | None = None,
    day: int | None = None,
    *,
    calendar: Calendar,
) -> HttpResponse:
    """Return the daily page view (grid) for the given date and calendar."""
    if year is None and month is None and day is None:
        target = timezone.localdate()
        year, month, day = target.year, target.month, target.day
    elif None in (year, month, day):
        msg = "Either year, month and day must all be provided, or none."
        raise Http404(msg)
    return _render_grid(
        request,
        calendar,
        "daily",
        year=year,
        month=month,
        day=day,
    )


@calendar_permission_required(ACTION_VIEW)
@require_GET
def weekly_view(
    request: HttpRequest,
    calendar_slug: str,  # noqa: ARG001
    year: int | None = None,
    week: int | None = None,
    *,
    calendar: Calendar,
) -> HttpResponse:
    """Return the weekly page view (grid) for the given week and calendar."""
    if year is None and week is None:
        iso = timezone.localdate().isocalendar()
        year, week = iso.year, iso.week
    elif None in (year, week):
        msg = "Either both year and week must be provided, or neither."
        raise Http404(msg)
    return _render_grid(request, calendar, "weekly", year=year, week=week)


@calendar_permission_required(ACTION_VIEW)
@require_GET
def monthly_view(
    request: HttpRequest,
    calendar_slug: str,  # noqa: ARG001
    year: int | None = None,
    month: int | None = None,
    *,
    calendar: Calendar,
) -> HttpResponse:
    """Return the monthly page view (grid) for the given month and calendar."""
    if year is None and month is None:
        today = timezone.localdate()
        year, month = today.year, today.month
    elif None in (year, month):
        msg = "Either both year and month must be provided, or neither."
        raise Http404(msg)
    return _render_grid(
        request,
        calendar,
        "monthly",
        year=year,
        month=month,
    )


@calendar_permission_required(ACTION_VIEW)
@require_GET
def yearly_view(
    request: HttpRequest,
    calendar_slug: str,  # noqa: ARG001
    year: int | None = None,
    *,
    calendar: Calendar,
) -> HttpResponse:
    """Return the yearly page view (grid) for the given year and calendar."""
    if year is None:
        year = timezone.localdate().year
    return _render_grid(request, calendar, "yearly", year=year)


@calendar_permission_required(ACTION_VIEW)
@require_GET
def day_events_view(  # noqa: PLR0913
    request: HttpRequest,
    calendar_slug: str,  # noqa: ARG001
    year: int,
    month: int,
    day: int,
    *,
    calendar: Calendar,
) -> HttpResponse:
    """List a day's events in the modal, for a month grid without a day view.

    The list holds what the day's grid would: the events the user may see,
    narrowed by the selected labels.
    """
    _period_or_404("daily", year=year, month=month, day=day)
    cal_context = embed_context(calendar, embed_from_request(request))
    ctx = grid_context(
        request,
        calendar,
        "daily",
        cal_context,
        label_keys=request.GET.getlist("label"),
        year=year,
        month=month,
        day=day,
    )
    return render(
        request,
        template_names("day_events", cal_context["cal_options"].template_set),
        ctx,
    )


@calendar_permission_required(ACTION_VIEW)
@require_GET
def calendar_root(
    request: HttpRequest,
    calendar_slug: str,  # noqa: ARG001
    *,
    calendar: Calendar,
) -> HttpResponse:
    """Redirect to the calendar's default view, keeping the query string."""
    view = calendar_options(calendar).default_view
    target = reverse(f"htmx_calendar:{view}", kwargs={"calendar_slug": calendar.slug})
    if request.GET:
        target += "?" + request.GET.urlencode()
    return redirect(target)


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
                if can(request.user, ACTION_PUBLISH_EVENT, calendar)
                else EventInCalendar.Status.PENDING
            )
            author = request.user if request.user.is_authenticated else None
            form.save(status=status, created_by=author)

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

    cal_context = embed_context(calendar, embed_from_request(request))
    return render(
        request,
        template_names("modal_form", cal_context["cal_options"].template_set),
        {**cal_context, "form": form, "calendar": calendar, "can_edit": True},
    )


def _edit_synced_event(request, event, can_edit):
    """A synced event is edited at its source: send editors there, refuse the rest."""
    _url, edit_url = source_links(event, request)
    if request.method != "GET" or not can_edit or not edit_url:
        return HttpResponse(status=403)
    if request.headers.get("HX-Request") == "true":
        return HttpResponse(status=204, headers={"HX-Redirect": edit_url})
    return redirect(edit_url)


@calendar_permission_required(ACTION_VIEW)
@require_http_methods(["GET", "POST"])
def edit_event_view(
    request: HttpRequest,
    calendar_slug: str,
    event_pk: int,
    *,
    calendar: Calendar,
) -> HttpResponse:
    """Edit an existing event linked to a calendar."""
    membership = visible_membership_or_404(request, calendar, event_pk)
    event = membership.event
    can_edit = can(request.user, ACTION_EDIT_EVENT, calendar, event)
    if event.source_type_id:
        return _edit_synced_event(request, event, can_edit)

    if request.method == "POST":
        if not can_edit:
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

    cal_context = embed_context(calendar, embed_from_request(request))
    return render(
        request,
        template_names("modal_form", cal_context["cal_options"].template_set),
        {
            **cal_context,
            "form": form,
            "calendar": calendar,
            "form_action_url": request.path,
            "modal_title": _("Edit event"),
            "initial_recurrent": "true" if initial_recurrent else "false",
            "initial_unavailability": "true" if event.unavailability else "false",
            "can_edit": can_edit,
            "can_delete": can(request.user, ACTION_DELETE_EVENT, calendar, event),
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


def _occurrence_at(calendar, membership, start):
    """Return the occurrence of ``membership`` starting at ``start``, if any.

    It carries that occurrence's own title, location and end when an override
    changes them.
    """
    occurrences = occurrences_for_calendar_between(
        calendar,
        start,
        start + timedelta(minutes=1),
        memberships=EventInCalendar.objects.filter(pk=membership.pk),
    )
    return next((occ for occ in occurrences if occ.start == start), None)


@calendar_permission_required(ACTION_VIEW)
@require_GET
def event_detail_view(
    request: HttpRequest,
    calendar_slug: str,  # noqa: ARG001
    event_pk: int,
    *,
    calendar: Calendar,
) -> HttpResponse:
    """Show a read-only summary of an event, for the modal.

    ``?start=<iso datetime>`` names the occurrence that was clicked, so a
    recurring event shows that occurrence's date rather than its first one,
    and the title, location and end that occurrence may have of its own.
    Events the user may not see (status or audience) answer 404.
    """
    membership = visible_membership_or_404(request, calendar, event_pk)
    event = membership.event

    start = _parse_occurrence_start(request.GET.get("start")) or event.dtstart
    occurrence = _occurrence_at(calendar, membership, start)
    if occurrence is None:
        title, location = event.title, event.location
        end = start + timedelta(minutes=event.duration)
    else:
        title, location, end = occurrence.title, occurrence.location, occurrence.end

    cal_context = embed_context(calendar, embed_from_request(request))
    providers = calendar_providers(calendar, cal_context["cal_options"])
    source = existing_source(event)
    source_url, source_edit_url = links_for(source, request)
    return render(
        request,
        template_names("event_detail", cal_context["cal_options"].template_set),
        {
            **cal_context,
            "calendar": calendar,
            "event": event,
            "title": title,
            "location": location,
            "start": start,
            "end": end,
            "can_edit": can(request.user, ACTION_EDIT_EVENT, calendar, event),
            "can_delete": can(request.user, ACTION_DELETE_EVENT, calendar, event),
            "source_url": source_url,
            "source_edit_url": source_edit_url,
            "source_missing": bool(event.source_type_id) and source is None,
            "event_labels": labels_by_event(calendar, providers, [event.pk]).get(
                event.pk,
                (),
            ),
        },
    )


@calendar_permission_required(ACTION_VIEW)
@require_POST
def delete_event_view(
    request: HttpRequest,
    calendar_slug: str,
    event_pk: int,
    *,
    calendar: Calendar,
) -> HttpResponse:
    """Delete an event from a calendar, if the policy allows it for this event.

    Events made through ``htmx_calendar.api`` are deleted at their source,
    unless that source no longer exists.
    """
    membership = visible_membership_or_404(request, calendar, event_pk)
    event = membership.event
    if event.source_type_id and existing_source(event) is not None:
        return HttpResponse(status=403)
    if not can(request.user, ACTION_DELETE_EVENT, calendar, event):
        return refuse(request)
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
