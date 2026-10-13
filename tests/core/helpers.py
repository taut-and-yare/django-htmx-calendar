"""Helpers shared by the view and form tests."""

from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image

from htmx_calendar.forms import EVENT_TYPE_ONE_OFF
from htmx_calendar.models import EventInCalendar


def one_off_data(title):
    return {
        "event_type": EVENT_TYPE_ONE_OFF,
        "title": title,
        "dtstart": "2026-03-02T10:00",
        "duration": 60,
    }


def png_upload(name="photo.png"):
    buffer = BytesIO()
    Image.new("RGB", (2, 2)).save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def post_add_event(client, calendar, data):
    url = reverse("htmx_calendar:add_event", kwargs={"calendar_slug": calendar.slug})
    return client.post(url, data=data)


def linked_event(
    event_factory,
    calendar,
    status=EventInCalendar.Status.PUBLISHED,
    **kwargs,
):
    event = event_factory(site=calendar.site, **kwargs)
    EventInCalendar.objects.create(event=event, calendar=calendar, status=status)
    return event


def event_url(name, calendar, event):
    return reverse(
        f"htmx_calendar:{name}",
        kwargs={"calendar_slug": calendar.slug, "event_pk": event.pk},
    )
