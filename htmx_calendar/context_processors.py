from django.conf import settings


def calendrier(request):
    return {
        "calendrier_base_template": getattr(
            settings, "CALENDRIER_BASE_TEMPLATE", "base.html"
        ),
    }
