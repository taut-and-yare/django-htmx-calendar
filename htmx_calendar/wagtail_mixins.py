"""Wagtail integration: a page mixin that puts the page in a calendar.

Import it only in a Wagtail project::

    class BlogPage(CalendarEventPageMixin, Page):
        content_panels = [
            *Page.content_panels,
            *CalendarEventPageMixin.calendar_event_panels,
        ]

A page with a calendar and a start is an event of that calendar while it is
live. Syncing happens in the page's own ``save()``, which covers: publishing
from the admin, a workflow or the scheduler, unpublishing from the page's
Unpublish view (also "with descendants"), creation and copies. Draft saves of
a live page pass ``update_fields`` and are skipped; saving a page that is not
live just removes any event. Deleting the page deletes its event
(``calendar_events``).

What a save cannot see needs ``manage.py sync_calendar_events``: scheduled
expiry, the admin's bulk unpublish, privacy changes, moving a page under a
restricted section, and bulk updates. Run it in the same cron as
``publish_scheduled``.
"""

from datetime import timedelta

from django.contrib.contenttypes.fields import GenericRelation
from django.core.exceptions import ValidationError
from django.db import models
from django.db import transaction
from django.urls import NoReverseMatch
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from wagtail.admin.panels import FieldPanel
from wagtail.admin.panels import MultiFieldPanel
from wagtail.models import PageViewRestriction

from .api import remove_event
from .api import save_event
from .models import Calendar
from .models import Event

MAX_DURATION = 32767  # minutes: the limit of Event.duration
DEFAULT_DURATION = timedelta(hours=1)


class CalendarEventPageMixin(models.Model):
    """Fields and syncing that make a Wagtail page a calendar event."""

    event_calendar = models.ForeignKey(
        Calendar,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name=_("calendar"),
    )
    event_start = models.DateTimeField(_("event start"), null=True, blank=True)
    event_end = models.DateTimeField(
        _("event end"),
        null=True,
        blank=True,
        help_text=_("Optional; one hour after the start by default."),
    )
    event_location = models.CharField(_("event location"), max_length=255, blank=True)
    calendar_events = GenericRelation(
        Event,
        content_type_field="source_type",
        object_id_field="source_id",
    )

    calendar_event_panels = [
        MultiFieldPanel(
            [
                FieldPanel("event_calendar"),
                FieldPanel("event_start"),
                FieldPanel("event_end"),
                FieldPanel("event_location"),
            ],
            heading=_("Calendar"),
        ),
    ]

    class Meta:
        abstract = True

    def clean(self):
        super().clean()
        self.clean_calendar_event()

    def clean_calendar_event(self):
        """Refuse incomplete or impossible event fields."""
        if bool(self.event_calendar_id) != bool(self.event_start):
            raise ValidationError(
                _(
                    "Set both a calendar and a start to put this page in a "
                    "calendar, or neither.",
                ),
            )
        if self.event_start and self.event_end:
            if self.event_end <= self.event_start:
                raise ValidationError(
                    {"event_end": _("The end must be after the start.")},
                )
            if self.calendar_event_duration() > MAX_DURATION:
                raise ValidationError(
                    {"event_end": _("An event can last at most 22 days.")},
                )

    def calendar_event_duration(self):
        """The event's length in minutes (one hour without an end)."""
        end = self.event_end or self.event_start + DEFAULT_DURATION
        return int((end - self.event_start).total_seconds() // 60)

    def save(self, *args, **kwargs):
        with transaction.atomic():
            result = super().save(*args, **kwargs)
            if kwargs.get("update_fields") is None:
                self.sync_calendar_event()
        return result

    def sync_calendar_event(self):
        """Put the page in its calendar while it is live, else take it out."""
        if (
            self.live
            and not self.alias_of_id
            and self.event_calendar_id
            and self.event_start
        ):
            save_event(self, **self.get_calendar_event_data())
        else:
            remove_event(self)

    def get_calendar_event_data(self):
        """Return the ``save_event`` arguments; override to change them."""
        audience, groups = self.calendar_event_audience()
        return {
            "calendars": [self.event_calendar],
            "title": self.title,
            "start": self.event_start,
            "duration": self.calendar_event_duration(),
            "location": self.event_location,
            "show_time": True,
            "audience": audience,
            "audience_groups": groups,
        }

    def calendar_event_audience(self):
        """Return ``(audience, groups)`` from the page's privacy settings."""
        restrictions = [
            restriction
            for restriction in self.get_view_restrictions()
            if restriction.restriction_type != PageViewRestriction.NONE
        ]
        if not restrictions:
            return Event.Audience.CALENDAR, []
        if any(r.restriction_type == PageViewRestriction.PASSWORD for r in restrictions):
            return Event.Audience.GROUPS, []
        group_sets = [
            set(r.groups.all())
            for r in restrictions
            if r.restriction_type == PageViewRestriction.GROUPS
        ]
        if group_sets:
            return Event.Audience.GROUPS, list(set.intersection(*group_sets))
        return Event.Audience.AUTHENTICATED, []

    def get_calendar_event_url(self, request):
        return self.get_url(request) if self.live else ""

    def get_calendar_event_edit_url(self, request):  # noqa: ARG002
        try:
            return reverse("wagtailadmin_pages:edit", args=(self.pk,))
        except NoReverseMatch:
            return ""
