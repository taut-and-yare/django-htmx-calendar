"""Put another app's objects in calendars, from that app's own code.

Each event made here remembers its source (a blog post, …): calling
``save_event`` again updates the same event, ``remove_event`` deletes it.
Events made here are published in their calendars and edited only at their
source.

An event is keyed by its source's **concrete model** and pk, so call
``save_event`` / ``remove_event`` / ``event_for`` with the same (specific)
class every time: a Wagtail page's specific instance, not a base ``Page``.
Every ``save_event`` re-publishes the event's memberships in ``calendars``.
"""

from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from recurrence import Recurrence

from .models import Event
from .models import EventCategory
from .models import EventInCalendar


def _source_key(source):
    return {
        "source_type": ContentType.objects.get_for_model(source),
        "source_id": str(source.pk),
    }


def event_for(source):
    """Return the event of ``source``, or None."""
    if source.pk is None:
        return None
    return Event.objects.filter(**_source_key(source)).first()


@transaction.atomic
def save_event(  # noqa: PLR0913
    source,
    *,
    calendars,
    title,
    start,
    duration=60,
    location="",
    show_time=False,
    audience="",
    audience_groups=(),
    categories=None,
):
    """Create or update the event of ``source``, in exactly ``calendars``.

    The event is a one-off at ``start`` lasting ``duration`` minutes, without
    description; it is published in each calendar. All calendars must belong
    to one site. ``categories``: ``None`` keeps the event's categories, a
    list of slugs sets them in each calendar (unknown slugs are ignored).
    """
    if source.pk is None:
        msg = "save_event needs a saved source."
        raise ValueError(msg)
    calendars = list(calendars)
    sites = {calendar.site_id for calendar in calendars}
    if len(sites) != 1:
        msg = "save_event needs one or more calendars, all of one site."
        raise ValueError(msg)
    event = event_for(source) or Event(**_source_key(source))
    event.site_id = sites.pop()
    event.title = title
    event.dtstart = start
    event.duration = duration
    event.recurrences = Recurrence(rdates=[start])
    event.location = location
    event.description = ""
    event.unavailability = False
    event.show_time = show_time
    event.audience = audience
    event.save()
    event.audience_groups.set(audience_groups)
    event.calendar_memberships.exclude(
        calendar__in=[calendar.pk for calendar in calendars],
    ).delete()
    for calendar in calendars:
        membership, _created = EventInCalendar.objects.update_or_create(
            event=event,
            calendar=calendar,
            defaults={"status": EventInCalendar.Status.PUBLISHED},
        )
        if categories is not None:
            membership.categories.set(
                EventCategory.objects.filter(calendar=calendar, slug__in=categories),
            )
    return event


def remove_event(source):
    """Delete the event of ``source`` and its memberships, if there is one."""
    if source.pk is None:
        return
    Event.objects.filter(**_source_key(source)).delete()
