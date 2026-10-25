from datetime import date
from datetime import datetime
from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.utils import timezone

from htmx_calendar.calendar_utils import _assign_lanes
from htmx_calendar.calendar_utils import _split_into_overlap_clusters
from htmx_calendar.calendar_utils import add_timegrid_context
from htmx_calendar.calendar_utils import attach_events_to_days
from htmx_calendar.calendar_utils import enrich_context_with_events
from htmx_calendar.calendar_utils import build_daily_grid
from htmx_calendar.calendar_utils import build_monthly_grid
from htmx_calendar.calendar_utils import build_weekly_grid
from htmx_calendar.calendar_utils import build_yearly_grid
from htmx_calendar.calendar_utils import date_range_label
from htmx_calendar.calendar_utils import day_bars


def test_build_monthly_grid_default():
    """Test default behavior (today's month and year)."""
    context = build_monthly_grid()
    today = timezone.localdate()

    assert context["month"] == today.month
    assert context["year"] == today.year

    days = context["days"]
    today_items = [item for item in days if item["is_today"]]
    assert len(today_items) == 1, "There should be exactly one day marked as today."

    today_item = today_items[0]
    assert today_item["date"] == today, (
        f"Expected today's date {today}, got {today_item['date']}"
    )

    assert all(
        "date" in d and "is_today" in d and "is_in_current_month" in d for d in days
    )
    assert all(isinstance(d["date"], date) for d in days)


def test_build_monthly_grid_specific():
    """Test a known month/year and check returned structure."""
    february = 2
    context = build_monthly_grid(month=february, year=2024)  # Leap year

    assert context["month"] == february
    assert context["year"] == 2024  # noqa: PLR2004

    days = context["days"]
    feb_2024_days = [d for d in days if d["is_in_current_month"]]
    assert len(feb_2024_days) == 29  # noqa: PLR2004
    assert any(d["date"].day == 29 for d in feb_2024_days)  # noqa: PLR2004


def test_build_monthly_grid_error_on_partial_input():
    """Should raise ValueError if only one of month/year is provided."""
    with pytest.raises(ValueError, match=r"Both month and year must be provided\."):
        build_monthly_grid(month=5)
    with pytest.raises(ValueError, match=r"Both month and year must be provided\."):
        build_monthly_grid(year=2024)


# ---------------------------------------------------------------------------
# build_daily_grid
# ---------------------------------------------------------------------------


def test_build_daily_grid_default():
    context = build_daily_grid()
    today = timezone.localdate()
    assert context["year"] == today.year
    assert context["month"] == today.month
    assert len(context["days"]) == 1
    assert context["days"][0]["date"] == today
    assert context["days"][0]["is_today"] is True
    assert "label" in context


def test_build_daily_grid_specific():
    context = build_daily_grid(year=2026, month=2, day=10)
    assert context["year"] == 2026  # noqa: PLR2004
    assert context["month"] == 2  # noqa: PLR2004
    assert len(context["days"]) == 1
    assert context["days"][0]["date"] == date(2026, 2, 10)


def test_build_daily_grid_partial_raises():
    with pytest.raises(ValueError, match="Year, month and day must all be provided"):
        build_daily_grid(year=2026)
    with pytest.raises(ValueError, match="Year, month and day must all be provided"):
        build_daily_grid(year=2026, month=2)


# ---------------------------------------------------------------------------
# build_weekly_grid
# ---------------------------------------------------------------------------


def test_build_weekly_grid_default():
    context = build_weekly_grid()
    today = timezone.localdate()
    iso = today.isocalendar()
    assert context["year"] == iso.year
    assert context["week"] == iso.week
    assert len(context["days"]) == 7  # noqa: PLR2004


def test_build_weekly_grid_specific():
    # ISO week 7 of 2026: Mon 2026-02-09 → Sun 2026-02-15
    context = build_weekly_grid(week=7, year=2026)
    assert context["week"] == 7  # noqa: PLR2004
    assert context["year"] == 2026  # noqa: PLR2004
    days = context["days"]
    assert len(days) == 7  # noqa: PLR2004
    assert days[0]["date"] == date(2026, 2, 9)  # Monday
    assert days[6]["date"] == date(2026, 2, 15)  # Sunday


def test_build_weekly_grid_partial_raises():
    with pytest.raises(ValueError, match="Both week and year must be provided"):
        build_weekly_grid(week=7)
    with pytest.raises(ValueError, match="Both week and year must be provided"):
        build_weekly_grid(year=2026)


def test_build_weekly_grid_invalid_week_raises():
    with pytest.raises(ValueError, match="Week must be between"):
        build_weekly_grid(week=54, year=2026)


# ---------------------------------------------------------------------------
# build_yearly_grid
# ---------------------------------------------------------------------------


def test_build_yearly_grid_default():
    context = build_yearly_grid()
    today = timezone.localdate()
    assert context["year"] == today.year
    assert len(context["months"]) == 12  # noqa: PLR2004


def test_build_yearly_grid_specific():
    context = build_yearly_grid(year=2026)
    assert context["year"] == 2026  # noqa: PLR2004
    months = context["months"]
    assert len(months) == 12  # noqa: PLR2004
    assert [m["month"] for m in months] == list(range(1, 13))
    assert all("days" in m for m in months)


# ---------------------------------------------------------------------------
# attach_events_to_days
# ---------------------------------------------------------------------------


def test_attach_events_to_days_single_day():
    tz = timezone.get_current_timezone()
    days = [{"date": date(2026, 2, 10)}, {"date": date(2026, 2, 11)}]
    occ = SimpleNamespace(
        start=timezone.make_aware(datetime(2026, 2, 10, 10, 0), tz),  # noqa: DTZ001
        end=timezone.make_aware(datetime(2026, 2, 10, 11, 0), tz),  # noqa: DTZ001
    )
    result = attach_events_to_days(days, [occ])
    assert len(result[0]["events"]) == 1
    assert len(result[1]["events"]) == 0


def test_attach_events_to_days_multi_day():
    tz = timezone.get_current_timezone()
    days = [
        {"date": date(2026, 2, 10)},
        {"date": date(2026, 2, 11)},
        {"date": date(2026, 2, 12)},
    ]
    occ = SimpleNamespace(
        start=timezone.make_aware(datetime(2026, 2, 10, 20, 0), tz),  # noqa: DTZ001
        end=timezone.make_aware(datetime(2026, 2, 11, 23, 0), tz),  # noqa: DTZ001
    )
    result = attach_events_to_days(days, [occ])
    assert len(result[0]["events"]) == 1
    assert len(result[1]["events"]) == 1
    assert len(result[2]["events"]) == 0


def test_attach_events_to_days_midnight_end_not_on_next_day():
    tz = timezone.get_current_timezone()
    days = [{"date": date(2026, 2, 10)}, {"date": date(2026, 2, 11)}]
    # End at exactly midnight: should NOT appear on Feb 11
    occ = SimpleNamespace(
        start=timezone.make_aware(datetime(2026, 2, 10, 22, 0), tz),  # noqa: DTZ001
        end=timezone.make_aware(datetime(2026, 2, 11, 0, 0), tz),  # noqa: DTZ001
    )
    result = attach_events_to_days(days, [occ])
    assert len(result[0]["events"]) == 1
    assert len(result[1]["events"]) == 0


# ---------------------------------------------------------------------------
# enrich_context_with_events
# ---------------------------------------------------------------------------


def test_enrich_monthly_no_timegrid():
    ctx = build_monthly_grid(month=2, year=2026)
    result = enrich_context_with_events(ctx, [], mode="monthly")
    assert "timegrid_slots" not in result
    assert all("events" in d for d in result["days"])


def test_enrich_daily_adds_timegrid():
    ctx = build_daily_grid(year=2026, month=2, day=10)
    result = enrich_context_with_events(ctx, [], mode="daily")
    assert "timegrid_slots" in result
    assert "resolution" in result


def test_enrich_weekly_adds_timegrid():
    ctx = build_weekly_grid(week=7, year=2026)
    result = enrich_context_with_events(ctx, [], mode="weekly")
    assert "timegrid_slots" in result


def test_enrich_yearly_attaches_events_to_months():
    tz = timezone.get_current_timezone()
    ctx = build_yearly_grid(year=2026)
    occ = SimpleNamespace(
        start=timezone.make_aware(datetime(2026, 2, 10, 10, 0), tz),  # noqa: DTZ001
        end=timezone.make_aware(datetime(2026, 2, 10, 11, 0), tz),  # noqa: DTZ001
    )
    result = enrich_context_with_events(ctx, [occ], mode="yearly")
    feb = next(m for m in result["months"] if m["month"] == 2)  # noqa: PLR2004
    day_10 = next(d for d in feb["days"] if d["date"] == date(2026, 2, 10))
    assert len(day_10["events"]) == 1


# ---------------------------------------------------------------------------
# add_timegrid_context validation
# ---------------------------------------------------------------------------


def test_add_timegrid_context_shows_every_hour_by_default():
    ctx = build_daily_grid(year=2026, month=2, day=10)
    attach_events_to_days(ctx["days"], [])

    add_timegrid_context(ctx)

    assert ctx["timegrid_slot_labels"][0] == "00:00"
    assert ctx["timegrid_slots"] == 24 * 4  # noqa: PLR2004  # 15-minute slots


def test_add_timegrid_context_end_before_start_raises():
    ctx = build_daily_grid(year=2026, month=2, day=10)
    attach_events_to_days(ctx["days"], [])
    with pytest.raises(ValueError, match="visible_end_hour must be greater"):
        add_timegrid_context(ctx, visible_start_hour=12, visible_end_hour=8)


def test_add_timegrid_context_out_of_range_raises():
    ctx = build_daily_grid(year=2026, month=2, day=10)
    attach_events_to_days(ctx["days"], [])
    with pytest.raises(ValueError, match="visible_start_hour and visible_end_hour"):
        add_timegrid_context(ctx, visible_start_hour=25, visible_end_hour=26)


# ---------------------------------------------------------------------------
# day_bars: occurrences of a day or more, laid out across consecutive days
# ---------------------------------------------------------------------------


def _occurrence(title, start, hours):
    tz = timezone.get_current_timezone()
    begin = timezone.make_aware(start, tz)
    return SimpleNamespace(title=title, start=begin, end=begin + timedelta(hours=hours))


def _week_11(*occurrences):
    """The days of 9 to 15 March 2026 with ``occurrences`` attached."""
    days = build_weekly_grid(week=11, year=2026)["days"]
    attach_events_to_days(days, occurrences)
    return days


def _layout(bars):
    return [
        (bar["occ"].title, bar["column"], bar["span"], bar["lane"])
        for bar in bars
    ]


def test_a_multi_day_event_is_one_bar_across_its_days():
    days = _week_11(_occurrence("Fair", datetime(2026, 3, 10, 9), 50))  # noqa: DTZ001

    bars, lanes = day_bars(days)

    assert _layout(bars) == [("Fair", 2, 3, 0)]
    assert lanes == 1
    assert (bars[0]["continues_before"], bars[0]["continues_after"]) == (False, False)


def test_short_events_are_not_bars():
    days = _week_11(
        _occurrence("Talk", datetime(2026, 3, 10, 9), 2),  # noqa: DTZ001
        _occurrence("Night", datetime(2026, 3, 10, 23), 23.5),  # noqa: DTZ001
    )

    assert day_bars(days) == ([], 0)


def test_an_event_of_exactly_one_day_is_a_bar():
    holiday = _occurrence("Holiday", datetime(2026, 3, 11, 0), 24)  # noqa: DTZ001
    days = _week_11(holiday)

    bars, _lanes = day_bars(days)

    assert _layout(bars) == [("Holiday", 3, 1, 0)]


def test_a_bar_says_it_continues_beyond_the_days_shown():
    tour = _occurrence("Tour", datetime(2026, 3, 6, 9), 24 * 12)  # noqa: DTZ001
    days = _week_11(tour)

    (bar,), _lanes = day_bars(days)

    assert (bar["column"], bar["span"]) == (1, 7)
    assert (bar["continues_before"], bar["continues_after"]) == (True, True)


def test_overlapping_bars_take_separate_lanes():
    days = _week_11(
        _occurrence("Fair", datetime(2026, 3, 9, 9), 48),  # noqa: DTZ001
        _occurrence("Camp", datetime(2026, 3, 10, 9), 48),  # noqa: DTZ001
        _occurrence("Retreat", datetime(2026, 3, 13, 9), 48),  # noqa: DTZ001
    )

    bars, lanes = day_bars(days)

    assert _layout(bars) == [
        ("Fair", 1, 3, 0),
        ("Retreat", 5, 3, 0),
        ("Camp", 2, 3, 1),
    ]
    assert lanes == 2  # noqa: PLR2004


@pytest.mark.parametrize(
    ("first", "last", "label"),
    [
        (date(2026, 3, 11), date(2026, 3, 11), "11 March 2026"),
        (date(2026, 3, 9), date(2026, 3, 15), "9 – 15 March 2026"),
    ],
)
def test_date_range_label(first, last, label):
    assert date_range_label(first, last) == label


# ---------------------------------------------------------------------------
# _assign_lanes
# ---------------------------------------------------------------------------


def test_assign_lanes_non_overlapping():
    segments = [
        {"slot_start": 0, "slot_end": 4},
        {"slot_start": 5, "slot_end": 9},
    ]
    count = _assign_lanes(segments)
    assert count == 1
    assert all(s["lane"] == 0 for s in segments)


def test_assign_lanes_two_overlapping():
    segments = [
        {"slot_start": 0, "slot_end": 6},
        {"slot_start": 3, "slot_end": 9},
    ]
    count = _assign_lanes(segments)
    assert count == 2  # noqa: PLR2004
    assert {s["lane"] for s in segments} == {0, 1}


def test_assign_lanes_three_where_one_bridges():
    # A (0-4), B (5-9) non-overlapping with each other; C (2-7) overlaps both
    segments = [
        {"slot_start": 0, "slot_end": 4},
        {"slot_start": 5, "slot_end": 9},
        {"slot_start": 2, "slot_end": 7},
    ]
    count = _assign_lanes(segments)
    assert count >= 2  # noqa: PLR2004


# ---------------------------------------------------------------------------
# _split_into_overlap_clusters
# ---------------------------------------------------------------------------


def test_split_clusters_empty():
    assert _split_into_overlap_clusters([]) == []


def test_split_clusters_non_overlapping():
    segments = [
        {"slot_start": 0, "slot_end": 4},
        {"slot_start": 5, "slot_end": 9},
    ]
    clusters = _split_into_overlap_clusters(segments)
    assert len(clusters) == 2  # noqa: PLR2004


def test_split_clusters_overlapping():
    segments = [
        {"slot_start": 0, "slot_end": 6},
        {"slot_start": 4, "slot_end": 10},
    ]
    clusters = _split_into_overlap_clusters(segments)
    assert len(clusters) == 1
    assert len(clusters[0]) == 2  # noqa: PLR2004


def test_split_clusters_transitive():
    # A (0-5) ∩ B (3-8); B (3-8) ∩ C (6-11); A and C don't directly overlap
    # → single cluster via B
    segments = [
        {"slot_start": 0, "slot_end": 5},
        {"slot_start": 3, "slot_end": 8},
        {"slot_start": 6, "slot_end": 11},
    ]
    clusters = _split_into_overlap_clusters(segments)
    assert len(clusters) == 1
    assert len(clusters[0]) == 3  # noqa: PLR2004
