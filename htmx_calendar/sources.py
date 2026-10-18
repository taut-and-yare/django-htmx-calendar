"""Links from an event made through ``htmx_calendar.api`` to its source."""


def source_links(event, request):
    """Return ``(url, edit_url)`` of ``event``'s source; empty when unknown.

    A source may define ``get_calendar_event_url(request)`` (otherwise its
    ``get_absolute_url()`` is used, when it has one) and
    ``get_calendar_event_edit_url(request)``. A source that no longer exists
    gives no links.
    """
    if not event.source_type_id:
        return "", ""
    source = event.source
    if source is None:
        return "", ""
    if hasattr(source, "get_calendar_event_url"):
        url = source.get_calendar_event_url(request) or ""
    elif hasattr(source, "get_absolute_url"):
        url = source.get_absolute_url()
    else:
        url = ""
    edit_url = ""
    if hasattr(source, "get_calendar_event_edit_url"):
        edit_url = source.get_calendar_event_edit_url(request) or ""
    return url, edit_url
