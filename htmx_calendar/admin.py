from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from .models import Calendar
from .models import Event
from .models import EventCategory
from .options import OPTION_NAMES
from .options import editable_options


@admin.register(Calendar)
class CalendarAdmin(admin.ModelAdmin):
    list_display = ("name", "site")
    list_filter = ("site",)

    def get_exclude(self, request, obj=None):
        """Leave out the options ``CALENDAR_EDITABLE_OPTIONS`` locks."""
        editable = editable_options()
        locked = [name for name in OPTION_NAMES if name not in editable]
        return [*(super().get_exclude(request, obj) or ()), *locked]


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("title", "site", "source_label")
    list_filter = ("site", "audience")
    list_select_related = ("site", "source_type")
    filter_horizontal = ("audience_groups",)
    readonly_fields = ("source_type", "source_id")

    @admin.display(description=_("source"))
    def source_label(self, obj):
        if not obj.source_type_id:
            return ""
        return f"{obj.source_type} #{obj.source_id}"


@admin.register(EventCategory)
class EventCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "calendar", "colour", "order")
    list_filter = ("calendar",)
    prepopulated_fields = {"slug": ("name",)}
