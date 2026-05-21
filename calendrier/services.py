"""Occurrence expansion and query helpers for the calendrier app.

This module is intentionally framework-agnostic (pure Django + django-recurrence).

Core ideas:
- Events define a recurrence pattern (django-recurrence) anchored by `Event.dtstart`.
- Calendars contain events via `EventInCalendar` memberships, which carry per-calendar
  status and categories.
- Specific generated instances can be cancelled or adjusted via
  `EventOccurrenceOverride`.

Public entry points:
- occurrences_for_calendar_between(calendar, start, end, include_statuses)
- occurrences_for_membership_between(membership, start, end)
- bounds_from_context(context)

All datetimes are assumed timezone-aware.

Typical usage (e.g. in a view):

    ctx = get_monthly_context(month=2, year=2026)
    start, end = bounds_from_context(ctx)

    occurrences = occurrences_for_calendar_between(
        calendar,
        start,
        end,
        include_statuses={EventInCalendar.Status.PUBLISHED},
    )

    enrich_context_with_events(ctx, occurrences)

This keeps date grid generation, occurrence expansion, and context enrichment
cleanly separated and reusable across views, APIs, or other integrations.
"""

from collections.abc import Iterable
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from datetime import time
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from .models import Calendar
from .models import Event
from .models import EventInCalendar
from .models import EventOccurrenceOverride


@dataclass(frozen=True)
class Occurrence:
    """A concrete occurrence window for display/querying.

    Attributes:
        event: The source Event.
        membership: The EventInCalendar membership that scoped this occurrence.
        start/end: Concrete aware datetimes for this instance.
        status/categories: Presentation/workflow data from the membership.
        title/location: Convenience display fields after applying overrides.
        override: The override applied to this occurrence, if any.
    """

    event: Event
    membership: EventInCalendar
    start: datetime
    end: datetime

    status: str
    categories: Sequence

    title: str
    location: str

    override: EventOccurrenceOverride | None = None


def bounds_from_day_range(start_day, end_day_exclusive) -> tuple[datetime, datetime]:
    """Convert date bounds to aware datetime bounds in the current timezone."""
    tz = timezone.get_current_timezone()
    start_dt = timezone.make_aware(datetime.combine(start_day, time.min), tz)
    end_dt = timezone.make_aware(datetime.combine(end_day_exclusive, time.min), tz)
    return start_dt, end_dt


def bounds_from_context(context: dict) -> tuple[datetime, datetime]:
    """Compute [start, end) bounds for a context produced by calendar_utils.

    Supports contexts with:
    - days: daily/weekly/monthly contexts
    - months: yearly context (uses the first/last month day grids)

    Returns:
        (start_dt, end_dt): aware datetimes in the current timezone.
    """

    if not context:
        msg = "context must not be empty"
        raise ValueError(msg)

    if context.get("days"):
        first_day = context["days"][0]["date"]
        last_day = context["days"][-1]["date"]
        return bounds_from_day_range(first_day, last_day + timedelta(days=1))

    if context.get("months"):
        first_month = context["months"][0]
        last_month = context["months"][-1]
        if not first_month.get("days") or not last_month.get("days"):
            msg = "yearly context months must include day grids"
            raise ValueError(msg)
        first_day = first_month["days"][0]["date"]
        last_day = last_month["days"][-1]["date"]
        return bounds_from_day_range(first_day, last_day + timedelta(days=1))

    msg = "Unsupported context shape; expected 'days' or 'months'"
    raise ValueError(msg)


def _duration_delta_minutes(minutes: int) -> timedelta:
    return timedelta(minutes=int(minutes))


def _event_duration(
    event: Event,
    override: EventOccurrenceOverride | None,
) -> timedelta:
    if override and override.new_duration is not None:
        return _duration_delta_minutes(override.new_duration)
    return _duration_delta_minutes(event.duration)


def _display_title(event: Event, override: EventOccurrenceOverride | None) -> str:
    if override and getattr(override, "title_override", ""):
        return override.title_override
    return event.title


def _display_location(event: Event, override: EventOccurrenceOverride | None) -> str:
    if override and getattr(override, "location_override", ""):
        return override.location_override
    return getattr(event, "location", "")


def _starts_between(event: Event, start: datetime, end: datetime) -> set[datetime]:
    """Return base occurrence start datetimes for an event within [start, end).

    Includes dtstart itself when it falls in range (inc=True).
    """

    if not event.recurrences:
        return set()

    hits = event.recurrences.between(start, end, dtstart=event.dtstart, inc=True)
    return set(hits)


def _overrides_for_events_between(
    event_ids: Iterable[int],
    start: datetime,
    end: datetime,
):
    """Fetch overrides relevant to a window.

    We include overrides when:
    - occurrence_start overlaps the window (typical case), OR
    - new_start overlaps the window (for moved instances that land inside the window).

    Note: a moved instance whose base occurrence_start is outside the window will only
    be included if its override.new_start is within [start, end).
    """

    if not event_ids:
        return []

    return list(
        EventOccurrenceOverride.objects.filter(event_id__in=event_ids).filter(
            Q(occurrence_start__gte=start, occurrence_start__lt=end)
            | Q(new_start__gte=start, new_start__lt=end),
        ),
    )


def _overrides_map(overrides: Iterable[EventOccurrenceOverride]):
    """Map overrides by (event_id, occurrence_start)."""
    out: dict[tuple[int, datetime], EventOccurrenceOverride] = {}
    for o in overrides:
        out[(o.event_id, o.occurrence_start)] = o
    return out


def occurrences_for_membership_between(
    membership: EventInCalendar,
    start: datetime,
    end: datetime,
    *,
    overrides_map: dict[tuple[int, datetime], EventOccurrenceOverride] | None = None,
) -> list[Occurrence]:
    """Return occurrences for a single EventInCalendar membership within [start, end).

    If overrides_map is provided, it should be keyed by (event_id, occurrence_start).
    """

    event = membership.event

    # Base starts produced by recurrence rules.
    starts = _starts_between(event, start, end)

    # Add starts for overrides whose new_start falls in the window but whose base start
    # may be outside; we still need to consider them.
    if overrides_map is not None:
        for (eid, occ_start), ov in overrides_map.items():
            if eid != event.id:
                continue
            if ov.new_start and (start <= ov.new_start < end):
                starts.add(occ_start)

    if not starts and overrides_map is None:
        # No recurrence hits and no override information.
        return []

    cats = tuple(membership.categories.all())

    out: list[Occurrence] = []
    for occ_start in sorted(starts):
        ov = (
            overrides_map.get((event.id, occ_start))
            if overrides_map is not None
            else None
        )

        if ov and ov.is_cancelled:
            continue

        actual_start = ov.new_start if (ov and ov.new_start) else occ_start
        dur = _event_duration(event, ov)
        actual_end = actual_start + dur

        # Keep only if overlaps [start, end)
        if actual_end <= start or actual_start >= end:
            continue

        out.append(
            Occurrence(
                event=event,
                membership=membership,
                start=actual_start,
                end=actual_end,
                status=membership.status,
                categories=cats,
                title=_display_title(event, ov),
                location=_display_location(event, ov),
                override=ov,
            ),
        )

    return out


def occurrences_for_calendar_between(
    calendar: Calendar,
    start: datetime,
    end: datetime,
    *,
    include_statuses: set[str] | None = None,
) -> list[Occurrence]:
    """Return all occurrences for a calendar within [start, end).

    Args:
        calendar: Calendar to expand.
        start/end: Aware datetimes defining the window.
        include_statuses: If provided, only memberships with these statuses are
            included.

    Returns:
        List of Occurrence objects sorted by start.
    """

    memberships = (
        calendar.event_memberships.select_related("event")
        .prefetch_related("categories")
        .all()
    )

    if include_statuses is not None:
        memberships = memberships.filter(status__in=include_statuses)

    membership_list = list(memberships)
    if not membership_list:
        return []

    event_ids = {m.event_id for m in membership_list}
    overrides = _overrides_for_events_between(event_ids, start, end)
    ov_map = _overrides_map(overrides)

    out: list[Occurrence] = []
    for m in membership_list:
        out.extend(
            occurrences_for_membership_between(
                m,
                start,
                end,
                overrides_map=ov_map,
            ),
        )

    out.sort(key=lambda o: o.start)
    return out
