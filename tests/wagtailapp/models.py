"""A Wagtail blog page whose posts can be calendar events, for the tests."""

from wagtail.models import Page

from htmx_calendar.wagtail_mixins import CalendarEventPageMixin


class BlogPage(CalendarEventPageMixin, Page):
    content_panels = [
        *Page.content_panels,
        *CalendarEventPageMixin.calendar_event_panels,
    ]
