from django.contrib import admin

from .models import Calendar
from .models import Event


@admin.register(Calendar)
class CalendarAdmin(admin.ModelAdmin):
    list_display = ("name", "site")
    list_filter = ("site",)


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("title", "site")
    list_filter = ("site",)
