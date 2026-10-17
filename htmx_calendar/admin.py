from django.contrib import admin

from .models import Calendar
from .models import Event
from .models import EventCategory


@admin.register(Calendar)
class CalendarAdmin(admin.ModelAdmin):
    list_display = ("name", "site")
    list_filter = ("site",)


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("title", "site")
    list_filter = ("site", "audience")
    filter_horizontal = ("audience_groups",)


@admin.register(EventCategory)
class EventCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "calendar", "colour", "order")
    list_filter = ("calendar",)
    prepopulated_fields = {"slug": ("name",)}
