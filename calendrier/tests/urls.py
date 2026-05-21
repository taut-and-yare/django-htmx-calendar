from django.urls import include, path

urlpatterns = [
    path("cal/", include("calendrier.urls")),
]
