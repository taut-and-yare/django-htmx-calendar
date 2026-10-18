"""Links from an event made through ``htmx_calendar.api`` to its source."""

from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError


def existing_source(event):
    """Return ``event``'s source object, or ``None`` when it has none or is gone.

    A source is gone when its row was deleted, its model was removed, or its
    ``source_id`` no longer fits the model's primary key.
    """
    if not event.source_type_id:
        return None
    model = ContentType.objects.get_for_id(event.source_type_id).model_class()
    if model is None:
        return None
    try:
        pk = model._meta.pk.clean(event.source_id, None)  # noqa: SLF001
    except ValidationError:
        return None
    return model._base_manager.filter(pk=pk).first()  # noqa: SLF001


def source_links(event, request):
    """Return ``(url, edit_url)`` of ``event``'s source; empty when unknown.

    A source may define ``get_calendar_event_url(request)`` (otherwise its
    ``get_absolute_url()`` is used, when it has one) and
    ``get_calendar_event_edit_url(request)``. A source that no longer exists
    gives no links.

    The URLs are written into links and redirects as they are, so they must
    come from trusted code.
    """
    return links_for(existing_source(event), request)


def links_for(source, request):
    """Return ``(url, edit_url)`` of an already loaded ``source`` (None gives no links)."""
    if source is None:
        return "", ""
    if hasattr(source, "get_calendar_event_url"):
        url = source.get_calendar_event_url(request) or ""
    elif hasattr(source, "get_absolute_url"):
        url = source.get_absolute_url() or ""
    else:
        url = ""
    edit_url = ""
    if hasattr(source, "get_calendar_event_edit_url"):
        edit_url = source.get_calendar_event_edit_url(request) or ""
    return url, edit_url
