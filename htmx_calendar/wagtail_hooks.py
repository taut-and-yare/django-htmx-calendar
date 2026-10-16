"""Optional Wagtail integration for htmx_calendar.

This module registers Calendar as a Wagtail snippet with a custom viewset
that filters calendars by the current request site.

Only loaded if Wagtail is installed.
"""

try:
    from django.contrib.auth.models import Permission
    from wagtail import hooks
    from wagtail.admin.panels import FieldPanel
    from wagtail.snippets.models import register_snippet
    from wagtail.snippets.views.snippets import SnippetViewSet

    from .models import Calendar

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
        ]

        def get_queryset(self, request):
            """Return only calendars for the current request site."""
            return Calendar.objects.filter(site=request.site)

    register_snippet(CalendarSnippetViewSet)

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
