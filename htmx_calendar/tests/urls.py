from django.urls import include, path

urlpatterns = [
    path("cal/", include("htmx_calendar.urls")),
]
