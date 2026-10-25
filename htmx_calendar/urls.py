from django.urls import path

from . import views

app_name = "htmx_calendar"

urlpatterns = [
    path(
        "<slug:calendar_slug>/",
        views.calendar_root,
        name="calendar",
    ),
    # Full/grid views
    path(
        "<slug:calendar_slug>/daily/<int:year>/<int:month>/<int:day>/",
        views.daily_view,
        name="daily",
    ),
    path(
        "<slug:calendar_slug>/daily/",
        views.daily_view,
        name="daily",
    ),
    path(
        "<slug:calendar_slug>/weekly/<int:year>/<int:week>/",
        views.weekly_view,
        name="weekly",
    ),
    path(
        "<slug:calendar_slug>/weekly/",
        views.weekly_view,
        name="weekly",
    ),
    path(
        "<slug:calendar_slug>/monthly/<int:year>/<int:month>/",
        views.monthly_view,
        name="monthly",
    ),
    path(
        "<slug:calendar_slug>/monthly/",
        views.monthly_view,
        name="monthly",
    ),
    path(
        "<slug:calendar_slug>/yearly/<int:year>/",
        views.yearly_view,
        name="yearly",
    ),
    path(
        "<slug:calendar_slug>/yearly/",
        views.yearly_view,
        name="yearly",
    ),
    # Partial swap endpoints (HTMX fragments)
    path(
        "<slug:calendar_slug>/fragments/daily/<int:year>/<int:month>/<int:day>/",
        views.daily_swap_day,
        name="daily_swap_day",
    ),
    path(
        "<slug:calendar_slug>/fragments/weekly-day/<slug:iso_date>/",
        views.weekly_swap_day,
        name="weekly_swap_day",
    ),
    path(
        "<slug:calendar_slug>/fragments/monthly-day/<slug:iso_date>/",
        views.monthly_swap_day,
        name="monthly_swap_day",
    ),
    path(
        "<slug:calendar_slug>/fragments/yearly-month/<int:year>/<int:month>/",
        views.yearly_swap_month,
        name="yearly_swap_month",
    ),
    # a day's events (modal), for a month grid without a day view
    path(
        "<slug:calendar_slug>/day-events/<int:year>/<int:month>/<int:day>/",
        views.day_events_view,
        name="day_events",
    ),
    # add event endpoint
    path(
        "<slug:calendar_slug>/add-event/",
        views.add_event_view,
        name="add_event",
    ),
    # read-only event summary (modal)
    path(
        "<slug:calendar_slug>/event/<int:event_pk>/",
        views.event_detail_view,
        name="event_detail",
    ),
    # edit event endpoint
    path(
        "<slug:calendar_slug>/edit-event/<int:event_pk>/",
        views.edit_event_view,
        name="edit_event",
    ),
    # delete event endpoint
    path(
        "<slug:calendar_slug>/delete-event/<int:event_pk>/",
        views.delete_event_view,
        name="delete_event",
    ),
]
