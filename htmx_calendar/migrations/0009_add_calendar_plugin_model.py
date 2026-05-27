import django.db.models.deletion
from django.db import migrations, models

try:
    from django.conf import settings as _settings
    _HAS_CMS = "cms" in _settings.INSTALLED_APPS
    if _HAS_CMS:
        import cms  # noqa: F401
    _CMS_DEPS = [("cms", "0041_alter_pageurl_unique_together_pageurl_site_and_more")] if _HAS_CMS else []
except (ImportError, RuntimeError):
    _CMS_DEPS = []
    _HAS_CMS = False


class Migration(migrations.Migration):

    dependencies = [
        ("htmx_calendar", "0008_event_photo"),
        *_CMS_DEPS,
    ]

    operations = [
        migrations.AlterField(
            model_name="calendar",
            name="slug",
            field=models.SlugField(blank=True),
        ),
        migrations.AlterField(
            model_name="eventcategory",
            name="slug",
            field=models.SlugField(blank=True),
        ),
    ] + ([
        migrations.CreateModel(
            name="CalendarPluginModel",
            fields=[
                (
                    "cmsplugin_ptr",
                    models.OneToOneField(
                        auto_created=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        parent_link=True,
                        primary_key=True,
                        related_name="%(app_label)s_%(class)s",
                        serialize=False,
                        to="cms.cmsplugin",
                    ),
                ),
                (
                    "default_view",
                    models.CharField(
                        choices=[
                            ("monthly", "Monthly"),
                            ("weekly", "Weekly"),
                            ("daily", "Daily"),
                            ("yearly", "Yearly"),
                        ],
                        default="monthly",
                        max_length=16,
                    ),
                ),
                ("css_class", models.CharField(blank=True, max_length=255)),
                (
                    "calendar",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        to="htmx_calendar.calendar",
                    ),
                ),
            ],
            bases=("cms.cmsplugin",),
        ),
    ] if _HAS_CMS else [])
