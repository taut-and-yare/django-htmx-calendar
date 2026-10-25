"""Optional Wagtail integration for htmx_calendar.

This module registers Calendar and EventCategory as Wagtail snippets with
custom viewsets that filter them by the current request site.

Only loaded if Wagtail is installed.
"""

try:
    from django.contrib.auth.models import Permission
    from wagtail import hooks
    from wagtail.admin.panels import FieldPanel
    from wagtail.admin.panels import ObjectList
    from wagtail.snippets.models import register_snippet
    from wagtail.snippets.views.snippets import SnippetViewSet

    from .models import Calendar
    from .models import EventCategory
    from .options import OPTION_NAMES
    from .options import editable_options

    class CalendarSnippetViewSet(SnippetViewSet):
        """Snippet viewset for Calendar, filtered by request site."""

        model = Calendar
        panels = [
            FieldPanel("name"),
            FieldPanel("slug"),
            FieldPanel("site"),
            FieldPanel("views"),
            FieldPanel("default_view"),
            FieldPanel("template_set"),
            FieldPanel("label_providers"),
            FieldPanel("label_display"),
            FieldPanel("visible_start_hour"),
            FieldPanel("visible_end_hour"),
        ]

        def get_queryset(self, request):
            """Return only calendars for the current request site."""
            return Calendar.objects.filter(site=request.site)

        def get_edit_handler(self):
            """Leave out the options ``CALENDAR_EDITABLE_OPTIONS`` locks."""
            editable = editable_options()
            panels = [
                panel
                for panel in self.panels
                if panel.field_name not in OPTION_NAMES or panel.field_name in editable
            ]
            return ObjectList(panels).bind_to_model(self.model)

    register_snippet(CalendarSnippetViewSet)

    class EventCategorySnippetViewSet(SnippetViewSet):
        """Snippet viewset for EventCategory, filtered by request site."""

        model = EventCategory
        list_display = ["name", "calendar", "colour", "order"]
        panels = [
            FieldPanel("calendar"),
            FieldPanel("name"),
            FieldPanel("slug"),
            FieldPanel("colour"),
            FieldPanel("order"),
        ]

        def get_queryset(self, request):
            """Return only categories of calendars on the request site."""
            return EventCategory.objects.filter(calendar__site=request.site)

    register_snippet(EventCategorySnippetViewSet)

    @hooks.register("register_permissions")
    def register_event_permissions():
        """List the Event permissions in Wagtail's group permissions screen."""
        return Permission.objects.filter(
            content_type__app_label="htmx_calendar",
            codename__in=[
                "add_event",
                "change_event",
                "delete_event",
                "publish_event",
            ],
        )

except (ImportError, RuntimeError):
    pass
