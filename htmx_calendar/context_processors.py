from django.conf import settings


def calendar(request):
    return {
        "calendar_base_template": getattr(
            settings, "CALENDAR_BASE_TEMPLATE", "base.html"
        ),
    }
