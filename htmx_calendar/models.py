"""Models for managing Calendars, Events, and their relationships.

Key concepts:
- Calendar: a site-specific collection of events.
- Event: an occurrence or recurring series of occurrences with a start, duration,
  and optional recurrence rules.
- EventInCalendar: a membership linking an Event to a Calendar, representing
  per-calendar status and categories.
- EventCategory: calendar-scoped categories for organizing events.
- EventOccurrenceOverride: adjustments to specific occurrences generated from an
  Event's recurrence rules.
"""

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site as DjangoSite
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _
from recurrence.fields import RecurrenceField

from .fields import ChoiceListField
from .options import PROJECT_DEFAULT_HELP
from .options import default_view_choices
from .options import label_display_choices
from .options import label_provider_choices
from .options import template_set_choices
from .options import view_choices
from .options import visible_end_hour_choices
from .options import visible_start_hour_choices


class Calendar(models.Model):
    """Represents a calendar tied to a specific site, grouping related events.

    Each calendar belongs to one site and has a unique slug within that site.
    """

    site = models.ForeignKey(
        DjangoSite,
        on_delete=models.CASCADE,
        related_name="calendars",
    )
    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=50, blank=True)
    template_set = models.CharField(
        _("template set"),
        max_length=50,
        blank=True,
        choices=template_set_choices,
    )
    label_providers = ChoiceListField(
        _("label sources"),
        blank=True,
        default=list,
        choices_source=label_provider_choices,
        help_text=PROJECT_DEFAULT_HELP,
    )
    views = ChoiceListField(
        _("views offered"),
        blank=True,
        default=list,
        choices_source=view_choices,
        help_text=PROJECT_DEFAULT_HELP,
    )
    default_view = models.CharField(
        _("default view"),
        max_length=10,
        blank=True,
        choices=default_view_choices,
    )
    label_display = models.CharField(
        _("labels above the grid"),
        max_length=10,
        blank=True,
        choices=label_display_choices,
    )
    visible_start_hour = models.PositiveSmallIntegerField(
        _("time grid starts at"),
        null=True,
        blank=True,
        choices=visible_start_hour_choices,
        help_text=_("In the week and day views."),
    )
    visible_end_hour = models.PositiveSmallIntegerField(
        _("time grid ends at"),
        null=True,
        blank=True,
        choices=visible_end_hour_choices,
        help_text=_("In the week and day views."),
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["site", "slug"],
                name="uniq_calendar_slug_per_site",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.site.domain})"

    def clean(self):
        super().clean()
        start, end = self.visible_start_hour, self.visible_end_hour
        if start is not None and end is not None and start >= end:
            raise ValidationError(
                {"visible_end_hour": _("The time grid must end after it starts.")},
            )

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class Event(models.Model):
    """Represents a single event or a recurring series of events.

    Fields:
    - recurrences: django-recurrence field defining recurrence rules, yielding
      occurrence start datetimes.
    - dtstart: the anchor datetime for the first occurrence, used when expanding
      recurrence rules.
    - duration: duration in minutes, used to compute event end times.

    Events can be linked to multiple calendars via EventInCalendar memberships.
    """

    class Audience(models.TextChoices):
        CALENDAR = "", _("Same as the calendar")
        AUTHENTICATED = "authenticated", _("Logged-in users")
        GROUPS = "groups", _("Chosen groups")

    site = models.ForeignKey(
        DjangoSite,
        on_delete=models.CASCADE,
        related_name="events",
    )
    calendars = models.ManyToManyField(
        Calendar,
        through="EventInCalendar",
        related_name="events",
        blank=True,
    )
    unavailability = models.BooleanField(
        default=False,
        verbose_name=_("Unavailability"),
        help_text=_("Check to mark this slot as unavailable."),
    )
    show_time = models.BooleanField(
        default=False,
        verbose_name=_("Show time"),
        help_text=_("Show the start time on the monthly calendar."),
    )
    title = models.CharField(max_length=255, verbose_name=_("Title"))
    duration = models.PositiveSmallIntegerField(
        verbose_name=_("Duration"),
        help_text=_("Duration in minutes."),
    )
    recurrences = RecurrenceField(verbose_name=_("Recurrences"))
    dtstart = models.DateTimeField(verbose_name=_("Date and time of first occurrence"))
    location = models.CharField(max_length=255, verbose_name=_("Location"), blank=True)
    description = models.TextField(verbose_name=_("Description"), blank=True)
    photo = models.ImageField(upload_to="events/", blank=True)
    audience = models.CharField(
        _("who can see this event"),
        max_length=16,
        blank=True,
        default=Audience.CALENDAR,
        choices=Audience.choices,
    )
    audience_groups = models.ManyToManyField(
        "auth.Group",
        blank=True,
        related_name="+",
        verbose_name=_("groups"),
        help_text=_("Used when only chosen groups may see the event."),
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name=_("created by"),
    )
    source_type = models.ForeignKey(
        ContentType,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="+",
        verbose_name=_("source type"),
    )
    source_id = models.CharField(_("source id"), max_length=64, blank=True)
    source = GenericForeignKey("source_type", "source_id")

    class Meta:
        permissions = [("publish_event", _("Can publish events"))]
        constraints = [
            models.UniqueConstraint(
                fields=["source_type", "source_id"],
                condition=models.Q(source_type__isnull=False),
                name="uniq_event_source",
            ),
        ]

    def __str__(self):
        return self.title


class EventInCalendar(models.Model):
    """Per-calendar membership of an Event.

    This model enables the same Event to appear differently in different calendars,
    with independent status (draft, pending, published, rejected) and
    calendar-scoped categories.
    """

    class Status(models.TextChoices):
        DRAFT = "draft", _("Draft")
        PENDING = "pending", _("Pending validation")
        PUBLISHED = "published", _("Published")
        REJECTED = "rejected", _("Rejected")

    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="calendar_memberships",
    )
    calendar = models.ForeignKey(
        Calendar,
        on_delete=models.CASCADE,
        related_name="event_memberships",
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
    )
    categories = models.ManyToManyField(
        "EventCategory",
        blank=True,
        through="EventInCalendarCategory",
        related_name="memberships",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["event", "calendar"],
                name="uniq_event_calendar",
            ),
        ]

    def __str__(self):
        return f"{self.event.title} in calendar: {self.calendar.name}"

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def clean(self):
        # Enforce tenant/site isolation: an event may only be linked to calendars
        # belonging to the same Django Site.
        if self.event_id and self.calendar_id:
            if self.event.site_id != self.calendar.site_id:
                raise ValidationError(
                    {"calendar": "Calendar must belong to the same site as the event."},
                )


class EventInCalendarCategory(models.Model):
    """Associates calendar-scoped categories with an EventInCalendar membership.

    Enforces that the category and membership belong to the same calendar.
    """

    membership = models.ForeignKey(
        EventInCalendar,
        on_delete=models.CASCADE,
        related_name="category_links",
    )
    category = models.ForeignKey(
        "EventCategory",
        on_delete=models.CASCADE,
        related_name="membership_links",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["membership", "category"],
                name="uniq_membership_category",
            ),
        ]

    def __str__(self):
        return f"{self.category.name} on {self.membership}"

    def clean(self):
        # Ensure categories are only assigned within the same calendar.
        if self.membership_id and self.category_id:
            if self.membership.calendar_id != self.category.calendar_id:
                raise ValidationError(
                    {"category": "Category must belong to the same calendar."},
                )


class EventOccurrenceOverride(models.Model):
    """Represents an override to a specific generated occurrence of an Event.

    The occurrence_start identifies the original occurrence start datetime being
    overridden. Overrides can adjust start time, duration, title, location, or mark
    the occurrence as cancelled. Uniqueness constraint prevents multiple overrides
    for the same occurrence.
    """

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="overrides")

    # This identifies the occurrence being overridden (the original generated start).
    occurrence_start = models.DateTimeField()

    # Override fields (any may be null to mean "no override")
    new_start = models.DateTimeField(null=True, blank=True)
    new_duration = models.PositiveSmallIntegerField(null=True, blank=True)

    title_override = models.CharField(max_length=255, blank=True)
    location_override = models.CharField(max_length=255, blank=True)

    is_cancelled = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["event", "occurrence_start"],
                name="uniq_override_per_occurrence",
            ),
        ]

    def __str__(self):
        return f"Override for {self.event} at {self.occurrence_start}"


class EventCategory(models.Model):
    """A category used to organize events within a specific calendar.

    Categories are scoped to a calendar and referenced by EventInCalendar memberships.
    """

    calendar = models.ForeignKey(
        Calendar,
        on_delete=models.CASCADE,
        related_name="categories",
    )
    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=50, blank=True)
    colour = models.CharField(
        _("colour"),
        max_length=7,
        blank=True,
        validators=[
            RegexValidator(r"^#[0-9a-fA-F]{6}\Z", _("Enter a colour as #rrggbb.")),
        ],
        help_text=_("Optional, as #rrggbb."),
    )
    order = models.IntegerField(_("order"), default=0)

    class Meta:
        ordering = ["order", "name"]
        verbose_name = _("event category")
        verbose_name_plural = _("event categories")
        constraints = [
            models.UniqueConstraint(
                fields=["calendar", "slug"],
                name="uniq_category_slug_per_calendar",
            ),
        ]

    def __str__(self):
        return f"{self.name} in calendar: {self.calendar.name}"

    def clean(self):
        # Model validation runs before save(), so fill a blank slug here for
        # the unique (calendar, slug) check to see the real value.
        if not self.slug:
            self.slug = slugify(self.name)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)
