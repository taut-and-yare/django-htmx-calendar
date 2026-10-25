import calendar
import math
from datetime import date
from datetime import datetime
from datetime import timedelta

from django.utils import timezone
from django.utils.formats import date_format

MAX_ISO_WEEKS = 53
HOURS_PER_DAY = 24
MINUTES_PER_DAY = 1440


def weekday_names(*, abbreviated):
    """Return the day names, Monday first, in the active language.

    Call this per request. Computed at import, the names would be frozen in
    whatever language was active when the module loaded.
    """
    monday = date(2024, 1, 1)
    fmt = "D" if abbreviated else "l"
    return [date_format(monday + timedelta(days=i), fmt) for i in range(7)]


def month_names(*, abbreviated):
    """Return the month names, January first, in the active language."""
    fmt = "b" if abbreviated else "F"
    return [date_format(date(2024, month, 1), fmt) for month in range(1, 13)]



def period_start(mode, *, year, month=1, day=1, week=1):
    """Return the first day of a ``mode`` grid's period.

    Raises ValueError when the period does not exist: 30 February, month 13,
    week 53 of a year with 52, year 0.
    """
    if mode == "weekly":
        return date.fromisocalendar(year, week, 1)
    return date(year, month, day)


def build_daily_grid(year=None, month=None, day=None):
    """
    Return a context dictionary for a given day.
    If year, month and day are not provided, defaults to today.

    Args:
        year (int, optional): Year component.
        month (int, optional): Month component (1-12).
        day (int, optional): Day component.

    Returns:
        dict: A context dictionary containing:
              - year
              - month
              - day
              - date (date object)
              - label (localized day label)
    """

    today = timezone.localtime().date()

    if year is None and month is None and day is None:
        target = today
    elif None in (year, month, day):
        msg = "Year, month and day must all be provided."
        raise ValueError(msg)
    else:
        target = date(year, month, day)

    label = date_format(target, "l j F Y")

    return {
        "year": target.year,
        "month": target.month,
        "day": target.day,
        "days": [
            {
                "date": target,
                "is_today": target == today,
            },
        ],
        "label": label,
    }


def build_monthly_grid(month=None, year=None):
    """
    Return a context dictionary for a given month and year.
    If month and year are not provided,
    defaults to the current month and year.
    Args:
        month (int, optional): The month for which to generate the context (1-12).
        year (int, optional): The year for which to generate the context.
        Returns:
            dict: A context dictionary containing the month, year, days,
                  and the first day of the month as a date.
    """

    today = timezone.localtime().date()
    # Default to today if neither provided
    if month is None and year is None:
        year, month = today.year, today.month
    elif month is None or year is None:
        msg = "Both month and year must be provided."
        raise ValueError(msg)
    elif not (1 <= month <= 12):  # noqa: PLR2004
        msg = "Month must be between 1 and 12."
        raise ValueError(msg)

    first_of_the_month = date(year, month, 1)

    cal = calendar.Calendar(firstweekday=0)

    days = []
    for week in cal.monthdatescalendar(year, month):
        days.extend(
            {
                "date": day,
                "is_today": day == today,
                "is_in_current_month": day.month == month,
            }
            for day in week
        )
    return {
        "month": month,
        "year": year,
        "days": days,
        "label": date_format(first_of_the_month, "YEAR_MONTH_FORMAT"),  # "January 2026"
        "name": date_format(first_of_the_month, "F"),  # "January", for the year view
    }


def build_weekly_grid(week=None, year=None):
    """
    Return a context dictionary for a given ISO week and year.
    If week and year are not provided, defaults to the current week.

    Args:
        week (int, optional): ISO week number (1-53).
        year (int, optional): ISO year.

    Returns:
        dict: A context dictionary containing:
              - year
              - week
              - days (list of dicts)
              - label (localized week label)
              - week_start (date)
              - week_end (date)
    """

    today = timezone.localtime().date()
    current_iso = today.isocalendar()

    # Default to current week
    if week is None and year is None:
        year, week = current_iso.year, current_iso.week
    elif week is None or year is None:
        msg = "Both week and year must be provided."
        raise ValueError(msg)
    elif not (1 <= week <= MAX_ISO_WEEKS):
        msg = f"Week must be between 1 and {MAX_ISO_WEEKS}."
        raise ValueError(msg)

    # ISO week starts on Monday
    week_start = date.fromisocalendar(year, week, 1)

    days = []
    for i in range(7):
        day = week_start + timedelta(days=i)
        days.append(
            {
                "date": day,
                "is_today": day == today,
            },
        )

    return {
        "year": year,
        "week": week,
        "days": days,
        "label": date_range_label(week_start, week_start + timedelta(days=6)),
    }


def date_range_label(first, last):
    """Return "9 – 15 March 2026", naming a month or year only where they differ.

    "30 March – 5 April 2026", "29 December 2025 – 4 January 2026", or
    "11 March 2026" for a single day; month names follow the active language.
    """
    if first == last:
        return date_format(last, "j F Y")
    if first.year != last.year:
        start = date_format(first, "j F Y")
    elif first.month != last.month:
        start = date_format(first, "j F")
    else:
        start = date_format(first, "j")
    return f"{start} – {date_format(last, 'j F Y')}"


# Yearly context function
def build_yearly_grid(year=None):
    """
    Return a context dictionary for a given year.
    If year is not provided, defaults to the current year.

    Args:
        year (int, optional): The year for which to generate the context.

    Returns:
        dict: A context dictionary containing:
              - year
              - months (list of dicts)
              - label (localized year label)
    """

    today = timezone.localtime().date()

    if year is None:
        year = today.year

    months = []
    for month in range(1, 13):
        ctx = build_monthly_grid(month=month, year=year)
        months.append(ctx)

    label = str(year)

    return {
        "year": year,
        "months": months,
        "label": label,  # "2026"
    }


def datetime_to_year_week(dt):
    """
    Given a datetime (aware or naive), return the ISO year and week number
    the date falls into.

    Args:
        dt (datetime): A datetime instance.

    Returns:
        tuple[int, int]: (iso_year, iso_week)
    """
    if dt is None:
        msg = "dt must not be None"
        raise ValueError(msg)

    # Normalize to local date if aware
    if hasattr(dt, "tzinfo") and dt.tzinfo is not None:
        dt = timezone.localtime(dt)

    iso = dt.date().isocalendar()
    return iso.year, iso.week


# Helpers to attach occurrences to day dicts in-place.
def _to_local_date(dt: datetime) -> date:
    """Return the local date for an aware datetime."""
    return timezone.localtime(dt).date()


def attach_events_to_days(days, occurrences):
    """Attach occurrences to day dicts.

    Args:
        days (list[dict]): Day dicts. Each must contain a `date` key (a `date` object).
        occurrences (iterable): Items must provide `start` and `end` aware datetimes.
            Supported shapes:
            - object-like: occ.start, occ.end

    Notes:
        - Occurrences spanning multiple days are attached to every overlapping day.
        - If an occurrence ends exactly at local midnight, it is treated as not
          occupying that day.
        - Mutates `days` in-place and also returns it for convenience.
    """

    for d in days:
        d.setdefault("events", [])

    # Monthly grids can contain duplicate dates; keep a list per date.
    by_date: dict[date, list[dict]] = {}
    for d in days:
        by_date.setdefault(d["date"], []).append(d)

    for occ in occurrences:
        start = occ.start
        end = occ.end

        if not start or not end:
            continue

        start_day = _to_local_date(start)
        end_local = timezone.localtime(end)
        end_day = end_local.date()

        # If end is exactly at midnight, treat it as not occupying that day.
        if end_local.time() == datetime.min.time():
            end_day = end_day - timedelta(days=1)

        cur = start_day
        while cur <= end_day:
            if cur in by_date:
                for day_dict in by_date[cur]:
                    day_dict["events"].append(occ)
            cur += timedelta(days=1)

    for d in days:
        d["has_unavailability"] = any(
            getattr(getattr(occ, "event", None), "unavailability", False)
            for occ in d["events"]
        )

    return days


# Occurrences of a day or more: bars across days rather than hour blocks
# or list lines.

A_DAY = timedelta(days=1)


def lasts_a_day(occ) -> bool:
    """Whether ``occ`` lasts 24 hours or more."""
    return occ.end - occ.start >= A_DAY


def last_local_day(occ) -> date:
    """The last local day ``occ`` occupies; ending at midnight, the day before."""
    end = timezone.localtime(occ.end)
    if end.time() == datetime.min.time():
        return end.date() - A_DAY
    return end.date()


def day_bars(days):
    """Lay out the occurrences of a day or more of consecutive ``days`` as bars.

    Expects ``attach_events_to_days`` to have run, so an occurrence sits on
    every day it occupies. Returns ``(bars, lane_count)``; each bar is a dict:

        occ: the occurrence
        column, span: its first day among ``days`` (1-based) and its length
        lane: its row (0-based), so overlapping bars do not cover each other
        continues_before, continues_after: whether it runs on beyond ``days``

    Bars are ordered by lane, then column.
    """
    segments: dict[int, dict] = {}
    for index, day in enumerate(days):
        for occ in day.get("events", []):
            if not lasts_a_day(occ):
                continue
            segment = segments.setdefault(id(occ), {"occ": occ, "slot_start": index})
            segment["slot_end"] = index + 1
    if not segments:
        return [], 0

    lane_count = _assign_lanes(list(segments.values()))
    first, last = days[0]["date"], days[-1]["date"]
    bars = [
        {
            "occ": segment["occ"],
            "column": segment["slot_start"] + 1,
            "span": segment["slot_end"] - segment["slot_start"],
            "lane": segment["lane"],
            "continues_before": _to_local_date(segment["occ"].start) < first,
            "continues_after": last_local_day(segment["occ"]) > last,
        }
        for segment in segments.values()
    ]
    bars.sort(key=lambda bar: (bar["lane"], bar["column"]))
    return bars, lane_count


MONTH_DAY_LINES = 2  # event lines a day of the month grid shows, bars included


def add_month_layout(context):
    """Split a month grid into week rows, each with its bars, and fit each day.

    Expects ``attach_events_to_days`` to have run on ``context["days"]``.
    Adds ``context["weeks"]``: dicts of ``days`` (the row's seven days),
    ``bars`` (see ``day_bars``; those that fit) and ``lanes`` (the lines the
    bars take). Each day gains ``shown_events``, its events shorter than a day
    that fit beside the bars, and ``more_count``, what it does not show, bars
    included.

    Mutates and returns ``context``.
    """
    days = context["days"]
    weeks = []
    for first in range(0, len(days), 7):
        week_days = days[first : first + 7]
        bars, lane_count = day_bars(week_days)
        lanes = min(lane_count, MONTH_DAY_LINES)
        for column, day in enumerate(week_days, start=1):
            listed = [occ for occ in day["events"] if not lasts_a_day(occ)]
            day["shown_events"] = listed[: MONTH_DAY_LINES - lanes]
            hidden_bars = sum(
                1
                for bar in bars
                if bar["lane"] >= lanes
                and bar["column"] <= column < bar["column"] + bar["span"]
            )
            day["more_count"] = hidden_bars + len(listed) - len(day["shown_events"])
        weeks.append(
            {
                "days": week_days,
                "bars": [bar for bar in bars if bar["lane"] < lanes],
                "lanes": lanes,
            },
        )
    context["weeks"] = weeks
    return context


# Helpers for time-slotted event grids (weekly/daily views)


def _minutes_since_midnight(dt: datetime) -> int:
    dt = timezone.localtime(dt) if timezone.is_aware(dt) else dt
    return dt.hour * 60 + dt.minute


def _clip_occurrence_to_day(occ, day: date, tz) -> tuple[datetime, datetime] | None:
    """
    Return (clipped_start, clipped_end) for this occ within the given local day,
    or None if it doesn't occupy this day.
    """
    if not occ.start or not occ.end:
        return None

    start_local = timezone.localtime(occ.start)
    end_local = timezone.localtime(occ.end)

    # Midnight end means "doesn't occupy that day"
    if end_local.time() == datetime.min.time():
        end_local = end_local - timedelta(microseconds=1)

    day_start = timezone.make_aware(datetime.combine(day, datetime.min.time()), tz)
    next_day_start = day_start + timedelta(days=1)

    clipped_start = max(start_local, day_start)
    clipped_end = min(end_local, next_day_start)

    if clipped_end <= clipped_start:
        return None

    return clipped_start, clipped_end


def _to_slot_index(dt: datetime, resolution: int) -> int:
    """0-based slot index."""
    return _minutes_since_midnight(dt) // resolution


def _to_slot_span(start: datetime, end: datetime, resolution: int) -> int:
    """Number of slots spanned, rounding up so short events remain visible."""
    mins = (end - start).total_seconds() / 60
    return max(1, math.ceil(mins / resolution))


def _assign_lanes(segments: list[dict]) -> int:
    """
    Greedy lane assignment for overlapping intervals (slot-based).
    Mutates segments adding 'lane'. Returns lane_count (max lanes used).
    """
    segments.sort(key=lambda s: (s["slot_start"], s["slot_end"]))
    active: list[dict] = []  # segments currently overlapping (slot_end > slot_start)
    lane_count = 0

    for seg in segments:
        # drop inactive (treat end as exclusive)
        active = [a for a in active if a["slot_end"] > seg["slot_start"]]

        used = {a["lane"] for a in active}
        lane = 0
        while lane in used:
            lane += 1

        seg["lane"] = lane
        active.append(seg)
        lane_count = max(lane_count, lane + 1)

    return lane_count


def _split_into_overlap_clusters(segments: list[dict]) -> list[list[dict]]:
    """Split segments into connected overlap clusters (slot-based).

    A cluster contains segments that overlap directly or transitively.
    We treat `slot_end` as exclusive, consistent with `_assign_lanes`.

    Expects each segment to have integer `slot_start` and `slot_end`.
    """

    if not segments:
        return []

    ordered = sorted(segments, key=lambda s: (s["slot_start"], s["slot_end"]))

    clusters: list[list[dict]] = []
    cur_cluster: list[dict] = [ordered[0]]
    cur_max_end = ordered[0]["slot_end"]

    for seg in ordered[1:]:
        # Overlap if it starts before the current cluster's max end (end exclusive)
        if seg["slot_start"] < cur_max_end:
            cur_cluster.append(seg)
            cur_max_end = max(cur_max_end, seg["slot_end"])
        else:
            clusters.append(cur_cluster)
            cur_cluster = [seg]
            cur_max_end = seg["slot_end"]

    clusters.append(cur_cluster)
    return clusters


# Helpers to add timegrid context fields to a context dict.

RESOLUTION = 15  # minutes per slot


def add_timegrid_context(  # noqa: PLR0913
    context: dict,
    *,
    resolution: int = RESOLUTION,
    header_offset: int = 2,
    row_header: str = "1.75rem",
    slot_min_height: str = "1.75rem",
    visible_start_hour: int = 0,
    visible_end_hour: int = HOURS_PER_DAY,
):
    """Add time-grid (weekly/daily) computed fields to a calendar context.

    Expects `context["days"]` to exist and for occurrences to have already been
    attached onto each day under the "events" key (via `attach_events_to_days`).
    Occurrences of a day or more go to the all-day row, `context["allday_bars"]`
    (see `day_bars`), rather than the hours.

    Mutates and returns `context`.
    """

    if not context or "days" not in context:
        return context

    days = context["days"]

    # Visible window (in minutes from midnight)
    valid_start = 0 <= visible_start_hour <= HOURS_PER_DAY
    valid_end = 0 <= visible_end_hour <= HOURS_PER_DAY
    if not (valid_start and valid_end):
        msg = f"visible_start_hour and visible_end_hour must be between 0 and {HOURS_PER_DAY}"  # noqa: E501
        raise ValueError(msg)
    if visible_end_hour <= visible_start_hour:
        msg = "visible_end_hour must be greater than visible_start_hour"
        raise ValueError(msg)

    visible_start_min = visible_start_hour * 60
    visible_end_min = visible_end_hour * 60

    context["allday_bars"], context["allday_lanes"] = day_bars(days)
    attach_timegrid_segments_to_days(
        days,
        resolution=resolution,
        header_offset=header_offset,
        visible_start_min=visible_start_min,
        visible_end_min=visible_end_min,
    )

    slots_per_hour = 60 // resolution
    context["resolution"] = resolution
    context["slots_per_hour"] = slots_per_hour

    # Slots for the visible window only
    visible_minutes = visible_end_min - visible_start_min
    slots = visible_minutes // resolution
    context["timegrid_slots"] = slots
    context["visible_start_hour"] = visible_start_hour
    context["visible_end_hour"] = visible_end_hour

    # Labels aligned to the visible window (show label on the hour)
    start_slot_offset = visible_start_min // resolution
    context["timegrid_slot_labels"] = [
        (
            f"{((start_slot_offset + i) // slots_per_hour):02d}:00"
            if (start_slot_offset + i) % slots_per_hour == 0
            else ""
        )
        for i in range(slots)
    ]

    context["timegrid_template_rows"] = (
        f"{row_header} repeat({slots}, minmax({slot_min_height}, 1fr)) auto"
    )

    return context


def attach_timegrid_segments_to_days(  # noqa: C901, PLR0915
    days: list[dict],
    *,
    resolution: int = RESOLUTION,  # minutes per slot
    header_offset: int = 2,
    visible_start_min: int = 0,
    visible_end_min: int = MINUTES_PER_DAY,
):
    """
    Build render-ready time-grid segments per day.

    Requires that attach_events_to_days() has already run, so each day has day["events"]
    with occurrences attached (possibly spanning multiple days). Occurrences of a
    day or more are left out: they are the all-day row's bars.

    Produces day["timegrid_events"] list of dicts:
        {"occ", "start", "end", "row_start", "row_span", "lane", "lane_count"}
    """
    if resolution <= 0 or MINUTES_PER_DAY % resolution != 0:
        msg = f"resolution must evenly divide {MINUTES_PER_DAY}"
        raise ValueError(msg)

    valid_start_min = 0 <= visible_start_min <= MINUTES_PER_DAY
    valid_end_min = 0 <= visible_end_min <= MINUTES_PER_DAY
    if not (valid_start_min and valid_end_min):
        msg = f"visible_start_min and visible_end_min must be between 0 and {MINUTES_PER_DAY}"  # noqa: E501
        raise ValueError(msg)
    if visible_end_min <= visible_start_min:
        msg = "visible_end_min must be greater than visible_start_min"
        raise ValueError(msg)
    if (visible_start_min % resolution) != 0 or (visible_end_min % resolution) != 0:
        msg = "visible_start_min and visible_end_min must align to resolution"
        raise ValueError(msg)

    start_slot_offset = visible_start_min // resolution
    end_slot_limit = visible_end_min // resolution  # exclusive

    tz = timezone.get_current_timezone()

    for day in days:
        day["timegrid_events"] = []
        day["timegrid_clusters"] = []
        raw = day.get("events", []) or []
        d = day["date"]

        # 1) clip to this day + convert to slot indices
        segments: list[dict] = []
        for occ in raw:
            if lasts_a_day(occ):
                continue
            clipped = _clip_occurrence_to_day(occ, d, tz)
            if not clipped:
                continue
            start, end = clipped

            slot_start_full = _to_slot_index(start, resolution)
            span = _to_slot_span(start, end, resolution)
            slot_end_full = slot_start_full + span  # exclusive

            # Clip to visible window (slot indices)
            slot_start = max(slot_start_full, start_slot_offset)
            slot_end = min(slot_end_full, end_slot_limit)
            if slot_end <= slot_start:
                continue

            segments.append(
                {
                    "occ": occ,
                    "start": start,
                    "end": end,
                    "slot_start": slot_start,
                    "slot_end": slot_end,
                    # filled later:
                    "lane": 0,
                    "lane_count": 1,
                },
            )

        if not segments:
            continue

        # 2) split into overlap clusters (slot-based, within the visible window)
        clusters = _split_into_overlap_clusters(segments)

        # 3) assign lanes inside each cluster and build cluster-based render data
        for cluster in clusters:
            cluster_lane_count = _assign_lanes(cluster)

            cluster_slot_start = min(s["slot_start"] for s in cluster)
            cluster_slot_end = max(s["slot_end"] for s in cluster)
            cluster_len = max(1, cluster_slot_end - cluster_slot_start)

            cluster_row_start = header_offset + (cluster_slot_start - start_slot_offset)
            cluster_row_span = cluster_slot_end - cluster_slot_start

            cluster_out = {
                "row_start": cluster_row_start,
                "row_span": cluster_row_span,
                "lane_count": cluster_lane_count,
                "events": [],
            }

            for seg in cluster:
                # Percent placement within the cluster's vertical window
                top_pct = (
                    (seg["slot_start"] - cluster_slot_start) / cluster_len
                ) * 100.0
                height_pct = (
                    (seg["slot_end"] - seg["slot_start"]) / cluster_len
                ) * 100.0

                # Horizontal lane placement within this cluster only
                left_pct = (seg["lane"] / cluster_lane_count) * 100.0
                width_pct = 100.0 / cluster_lane_count

                cluster_out["events"].append(
                    {
                        "occ": seg["occ"],
                        "start": seg["start"],
                        "end": seg["end"],
                        "lane": seg["lane"],
                        "top_pct": top_pct,
                        "height_pct": height_pct,
                        "left_pct": left_pct,
                        "width_pct": width_pct,
                    },
                )

                # Also keep the per-segment list for weekly views / other templates
                seg["lane_count"] = cluster_lane_count

            day["timegrid_clusters"].append(cluster_out)

        # 4) finalize per-segment render info (weekly view)
        for seg in segments:
            seg["row_start"] = header_offset + (seg["slot_start"] - start_slot_offset)
            seg["row_span"] = seg["slot_end"] - seg["slot_start"]

            # optional: remove internal fields not needed in templates
            seg.pop("slot_start", None)
            seg.pop("slot_end", None)

            day["timegrid_events"].append(seg)

    return days


def enrich_context_with_events(
    context,
    occurrences,
    *,
    mode="monthly",
    visible_hours=(0, HOURS_PER_DAY),
):
    """Enrich a calendar context (daily/weekly/monthly/yearly) with occurrences.

    - For daily/weekly/monthly contexts, enriches `context["days"]`.
    - For yearly contexts, enriches each month context's `days`.
    - Daily and weekly contexts get a time grid from the first to the end hour
      of `visible_hours`; monthly ones, their week rows (`add_month_layout`).

    Returns the same context dict for convenience.
    """

    if not context:
        return context

    if "days" in context:
        attach_events_to_days(context["days"], occurrences)
        if mode in {"daily", "weekly"}:
            start_hour, end_hour = visible_hours
            add_timegrid_context(
                context,
                visible_start_hour=start_hour,
                visible_end_hour=end_hour,
            )
        elif mode == "monthly":
            add_month_layout(context)
    elif "months" in context:
        for m in context["months"]:
            if "days" in m:
                attach_events_to_days(m["days"], occurrences)

    return context
