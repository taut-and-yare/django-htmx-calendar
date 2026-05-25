try:
    from cms.models.pluginmodel import CMSPlugin
    from cms.plugin_base import CMSPluginBase
    from cms.plugin_pool import plugin_pool
    HAS_CMS = True
except (ImportError, RuntimeError):
    # django-cms not installed or not properly configured
    HAS_CMS = False

if HAS_CMS:
    from django import forms
    from django.core.exceptions import ValidationError
    from django.db import models

    from .models import Calendar
    from .services import get_monthly_context

    class CalendarPluginModel(CMSPlugin):
        calendar = models.ForeignKey(
            Calendar,
            on_delete=models.CASCADE,
        )
        default_view = models.CharField(
            max_length=16,
            choices=[
                ("monthly", "Monthly"),
                ("weekly", "Weekly"),
                ("daily", "Daily"),
                ("yearly", "Yearly"),
            ],
            default="monthly",
        )
        css_class = models.CharField(max_length=255, blank=True)

        def clean(self):
            if self.calendar_id and self.placeholder_id:
                page_site = self.placeholder.page.site
                if self.calendar.site != page_site:
                    msg = "Calendar must belong to the same site as the page."
                    raise ValidationError(msg)

    class CalendarPluginForm(forms.ModelForm):
        class Meta:
            model = CalendarPluginModel
            fields = ["calendar", "default_view", "css_class"]

    @plugin_pool.register_plugin
    class CalendarPlugin(CMSPluginBase):
        model = CalendarPluginModel
        name = "Calendar"
        render_template = "htmx_calendar/cms_monthly_calendar.html"

        def get_form(self, request, obj=None, change=False, **kwargs):
            form = super().get_form(request, obj=obj, change=change, **kwargs)
            form.base_fields["calendar"].queryset = Calendar.objects.filter(
                site=request.site,
            )
            return form

        def render(self, context, instance, placeholder):
            ctx = get_monthly_context(instance.calendar)
            if instance.css_class:
                ctx["css_class"] = instance.css_class
            context.update(ctx)
            return context
else:
    # Stubs when cms is not available
    CalendarPluginModel = None
    CalendarPluginForm = None
    CalendarPlugin = None
