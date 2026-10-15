"""Optional Wagtail StreamField blocks for htmx_calendar.

Provides a CalendarChooserBlock for selecting calendars in Wagtail StreamField content.

Only loaded if Wagtail is installed.
"""

try:
    from wagtail.snippets.blocks import SnippetChooserBlock

    from .models import Calendar

    class CalendarChooserBlock(SnippetChooserBlock):
        """StreamField block for selecting and displaying a Calendar."""

        def __init__(self, **kwargs):
            super().__init__(Calendar, **kwargs)

except (ImportError, RuntimeError):
    pass
