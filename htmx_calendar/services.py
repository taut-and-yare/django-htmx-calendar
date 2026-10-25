"""Occurrence expansion and query helpers for htmx_calendar.

This module is intentionally framework-agnostic (pure Django + django-recurrence).

Core ideas:
- Events define a recurrence pattern (django-recurrence) anchored by `Event.dtstart`.
- Calendars contain events via `EventInCalendar` memberships, which carry per-calendar
  status and categories (shown as labels).
- Specific generated instances can be cancelled or adjusted via
  `EventOccurrenceOverride`.

Public entry points:
- occurrences_for_calendar_between(calendar, start, end, memberships=…)
- occurrences_for_membership_between(membership, start, end)
- bounds_from_context(context)

All datetimes are assumed timezone-aware.

Typical usage (e.g. in a view):

    ctx = build_monthly_grid(month=2, year=2026)
    start, end = bounds_from_context(ctx)

    occurrences = occurrences_for_calendar_between(
        calendar,
        start,
        end,
        memberships=visible_memberships(
            user, calendar, calendar.event_memberships.all()
        ),
    )

    enrich_context_with_events(ctx, occurrences)

This keeps date grid generation, occurrence expansion, and context enrichment
cleanly separated and reusable across views, APIs, or other integrations.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from datetime import datetime
from datetime import time
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from .calendar_utils import weekday_names
from .calendar_utils import build_daily_grid
from .calendar_utils import build_monthly_grid
from .calendar_utils import build_weekly_grid
from .calendar_utils import build_yearly_grid
from .calendar_utils import date_range_label
from .calendar_utils import enrich_context_with_events
from .calendar_utils import last_local_day
from .calendar_utils import lasts_a_day
from .forms import AddEventForm
from .labels import Label
from .labels import calendar_providers
from .labels import labels_by_event
from .labels import narrow_events
from .models import Calendar
from .models import Event
from .models import EventInCalendar
from .models import EventOccurrenceOverride
from .navigation import neighbour_urls
from .options import calendar_options


@dataclass(frozen=True)
class Occurrence:
    """A concrete occurrence window for display/querying.

    Attributes:
        event: The source Event.
        membership: The EventInCalendar membership that scoped this occurrence.
        start/end: Concrete aware datetimes for this instance.
        status: Workflow status from the membership.
        title/location: Convenience display fields after applying overrides.
        override: The override applied to this occurrence, if any.
        labels: The event's labels in this calendar, from the calendar's label
            providers, in provider order.
    """

    event: Event
    membership: EventInCalendar
    start: datetime
    end: datetime

    status: str

    title: str
    location: str

    override: EventOccurrenceOverride | None = None
    labels: tuple[Label, ...] = ()

    @property
    def label_keys(self):
        """The labels' keys, space-separated, for ``data-cal-labels``."""
        return " ".join(label.key for label in self.labels)

    @property
    def colour(self):
        """The first valid ``#rrggbb`` colour among the labels, or None."""
        return next(
            (label.css_colour for label in self.labels if label.css_colour),
            None,
        )

    @property
    def lasts_a_day(self):
        """Whether it lasts 24 hours or more, and so is shown as a bar."""
        return lasts_a_day(self)

    @property
    def dates_label(self):
        """The days it occupies, as "13 – 17 March 2026"."""
        first = timezone.localtime(self.start).date()
        return date_range_label(first, last_local_day(self))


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
    labels: tuple[Label, ...] = (),
) -> list[Occurrence]:
    """Return occurrences for a single EventInCalendar membership within [start, end).

    An occurrence belongs to the window when it overlaps it, so one that starts
    before the window and runs into it is included.

    If overrides_map is provided, it should be keyed by (event_id, occurrence_start).
    """

    event = membership.event

    # Base starts produced by recurrence rules, looking back by the event's
    # duration for occurrences that run into the window.
    lookback = _duration_delta_minutes(event.duration)
    starts = _starts_between(event, start - lookback, end)

    # Add starts for overrides that move an occurrence to start before the window
    # ends, wherever its base start is; the overlap is checked below.
    if overrides_map is not None:
        for (eid, occ_start), ov in overrides_map.items():
            if eid != event.id:
                continue
            if ov.new_start and ov.new_start < end:
                starts.add(occ_start)

    if not starts and overrides_map is None:
        # No recurrence hits and no override information.
        return []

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
                labels=labels,
                title=_display_title(event, ov),
                location=_display_location(event, ov),
                override=ov,
            ),
        )

    return out


def public_memberships(calendar):
    """Return the memberships anyone may see: published events without an
    audience of their own."""
    return calendar.event_memberships.filter(
        status=EventInCalendar.Status.PUBLISHED,
        event__audience=Event.Audience.CALENDAR,
    )


def occurrences_for_calendar_between(
    calendar: Calendar,
    start: datetime,
    end: datetime,
    *,
    memberships=None,
    label_keys: list[str] | None = None,
    providers: list | None = None,
) -> list[Occurrence]:
    """Return all occurrences for a calendar within [start, end).

    Args:
        calendar: Calendar to expand.
        start/end: Aware datetimes defining the window.
        memberships: The calendar's memberships to expand, already narrowed to
            what the viewer may see (see
            ``htmx_calendar.permissions.visible_memberships``). Defaults to
            published events without an audience of their own.
        label_keys: If provided, only events carrying the selected labels: OR
            within a label group, AND across groups. Keys the calendar's
            providers do not offer are ignored.
        providers: The label providers to use; defaults to the calendar's.

    Returns:
        List of Occurrence objects sorted by start, each with its labels.
    """
    if providers is None:
        providers = calendar_providers(calendar)

    if memberships is None:
        memberships = public_memberships(calendar)
    memberships = memberships.select_related("event")

    if label_keys:
        events = Event.objects.filter(calendar_memberships__calendar=calendar)
        memberships = memberships.filter(
            event__in=narrow_events(calendar, providers, label_keys, events),
        )

    membership_list = list(memberships)
    if not membership_list:
        return []

    event_ids = {m.event_id for m in membership_list}
    # An occurrence starting up to the longest duration before the window can
    # still run into it, so its override is needed too.
    lookback = _duration_delta_minutes(max(m.event.duration for m in membership_list))
    overrides = _overrides_for_events_between(event_ids, start - lookback, end)
    ov_map = _overrides_map(overrides)
    labels = labels_by_event(calendar, providers, event_ids)

    out: list[Occurrence] = []
    for m in membership_list:
        out.extend(
            occurrences_for_membership_between(
                m,
                start,
                end,
                overrides_map=ov_map,
                labels=labels.get(m.event_id, ()),
            ),
        )

    out.sort(key=lambda o: o.start)
    return out


def get_monthly_context(
    calendar: Calendar,
    year: int | None = None,
    month: int | None = None,
    memberships=None,
    label_keys: list[str] | None = None,
    providers: list | None = None,
) -> dict:
    """Build the full render context for a monthly calendar display.

    Reusable across Django views, CMS plugins, Wagtail blocks, and APIs.
    Defaults to the current month when year and month are both None.
    """
    if year is None and month is None:
        today = timezone.localdate()
        year, month = today.year, today.month

    ctx = build_monthly_grid(year=year, month=month)
    start, end = bounds_from_context(ctx)

    occurrences = occurrences_for_calendar_between(
        calendar,
        start,
        end,
        memberships=memberships,
        label_keys=label_keys,
        providers=providers,
    )
    enrich_context_with_events(ctx, occurrences, mode="monthly")

    prev_year, prev_month = (year - 1, 12) if month == 1 else (year, month - 1)
    next_year, next_month = (year + 1, 1) if month == 12 else (year, month + 1)  # noqa: PLR2004

    ctx.update({
        "calendar": calendar,
        "view_mode": "monthly",
        "WEEKDAYS_ABBR": weekday_names(abbreviated=True),
        "now": timezone.now(),
        "prev_year": prev_year,
        "prev_month": prev_month,
        "next_year": next_year,
        "next_month": next_month,
        "add_event_form": AddEventForm(calendar=calendar),
    })
    ctx.update(neighbour_urls(calendar, ctx["view_mode"], ctx))

    return ctx


def get_yearly_context(
    calendar: Calendar,
    year: int | None = None,
    memberships=None,
    label_keys: list[str] | None = None,
    providers: list | None = None,
) -> dict:
    """Build the full render context for a yearly calendar display.

    Reusable across Django views, CMS plugins, Wagtail blocks, and APIs.
    Defaults to the current year when year is None.
    """
    if year is None:
        year = timezone.localdate().year

    ctx = build_yearly_grid(year=year)
    start, end = bounds_from_context(ctx)

    occurrences = occurrences_for_calendar_between(
        calendar,
        start,
        end,
        memberships=memberships,
        label_keys=label_keys,
        providers=providers,
    )
    enrich_context_with_events(ctx, occurrences, mode="yearly")

    ctx.update({
        "calendar": calendar,
        "view_mode": "yearly",
        "WEEKDAYS_ABBR": weekday_names(abbreviated=True),
        "now": timezone.now(),
        "prev_year": year - 1,
        "next_year": year + 1,
        "add_event_form": AddEventForm(calendar=calendar),
    })
    ctx.update(neighbour_urls(calendar, ctx["view_mode"], ctx))

    return ctx


def get_daily_context(  # noqa: PLR0913
    calendar: Calendar,
    year: int | None = None,
    month: int | None = None,
    day: int | None = None,
    memberships=None,
    label_keys: list[str] | None = None,
    providers: list | None = None,
    visible_hours: tuple[int, int] | None = None,
) -> dict:
    """Build the full render context for a daily calendar display.

    Reusable across Django views, CMS plugins, Wagtail blocks, and APIs.
    Defaults to today when year, month, and day are all None.
    ``visible_hours`` are the hours the time grid starts and ends at; they
    default to the calendar's options.
    """
    if year is None and month is None and day is None:
        today = timezone.localdate()
        year, month, day = today.year, today.month, today.day

    ctx = build_daily_grid(year=year, month=month, day=day)
    start, end = bounds_from_context(ctx)

    occurrences = occurrences_for_calendar_between(
        calendar,
        start,
        end,
        memberships=memberships,
        label_keys=label_keys,
        providers=providers,
    )
    enrich_context_with_events(
        ctx,
        occurrences,
        mode="daily",
        visible_hours=visible_hours or calendar_options(calendar).visible_hours,
    )

    d = ctx["days"][0]["date"]
    prev_date = d - timedelta(days=1)
    next_date = d + timedelta(days=1)

    ctx.update({
        "calendar": calendar,
        "view_mode": "daily",
        "WEEKDAYS_ABBR": weekday_names(abbreviated=True),
        "now": timezone.now(),
        "prev_year": prev_date.year,
        "prev_month": prev_date.month,
        "prev_day": prev_date.day,
        "next_year": next_date.year,
        "next_month": next_date.month,
        "next_day": next_date.day,
        "add_event_form": AddEventForm(calendar=calendar),
    })
    ctx.update(neighbour_urls(calendar, ctx["view_mode"], ctx))

    return ctx


def get_weekly_context(  # noqa: PLR0913
    calendar: Calendar,
    year: int | None = None,
    week: int | None = None,
    memberships=None,
    label_keys: list[str] | None = None,
    providers: list | None = None,
    visible_hours: tuple[int, int] | None = None,
) -> dict:
    """Build the full render context for a weekly calendar display.

    Reusable across Django views, CMS plugins, Wagtail blocks, and APIs.
    Defaults to the current ISO week when year and week are both None.
    ``visible_hours`` are the hours the time grid starts and ends at; they
    default to the calendar's options.
    """
    if year is None and week is None:
        iso = timezone.localdate().isocalendar()
        year, week = iso.year, iso.week

    ctx = build_weekly_grid(year=year, week=week)
    start, end = bounds_from_context(ctx)

    occurrences = occurrences_for_calendar_between(
        calendar,
        start,
        end,
        memberships=memberships,
        label_keys=label_keys,
        providers=providers,
    )
    enrich_context_with_events(
        ctx,
        occurrences,
        mode="weekly",
        visible_hours=visible_hours or calendar_options(calendar).visible_hours,
    )

    week_start = date.fromisocalendar(year, week, 1)
    prev_iso = (week_start - timedelta(days=7)).isocalendar()
    next_iso = (week_start + timedelta(days=7)).isocalendar()

    ctx.update({
        "calendar": calendar,
        "view_mode": "weekly",
        "WEEKDAYS_ABBR": weekday_names(abbreviated=True),
        "now": timezone.now(),
        "prev_year": prev_iso.year,
        "prev_week": prev_iso.week,
        "next_year": next_iso.year,
        "next_week": next_iso.week,
        "add_event_form": AddEventForm(calendar=calendar),
    })
    ctx.update(neighbour_urls(calendar, ctx["view_mode"], ctx))

    return ctx
