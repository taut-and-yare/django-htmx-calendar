"""Optional Wagtail integration for htmx_calendar.

This module registers Calendar and EventCategory as Wagtail snippets. What
the admin may manage is the policy's ``admin_calendars(request)``, and each
viewset's ``get_queryset(request)`` narrows its model to it. Wagtail applies
``get_queryset`` to the listing only, so ``PolicySnippetViewSet`` also puts
``PolicyScopedObjectMixin`` in front of every view it builds: a view of one
object outside the queryset answers 404 before it loads anything.

Only loaded if Wagtail is installed.
"""

from functools import cache

try:
    from django.contrib.admin.utils import unquote
    from django.contrib.auth.models import Permission
    from django.http import Http404
    from django.shortcuts import get_list_or_404
    from wagtail import hooks
    from wagtail.admin.forms import WagtailAdminModelForm
    from wagtail.admin.panels import FieldPanel
    from wagtail.admin.panels import ObjectList
    from wagtail.snippets.bulk_actions.delete import DeleteBulkAction
    from wagtail.snippets.models import register_snippet
    from wagtail.snippets.views.chooser import ChooseResultsView
    from wagtail.snippets.views.chooser import ChooseView
    from wagtail.snippets.views.chooser import SnippetChooserViewSet
    from wagtail.snippets.views.chooser import SnippetChosenMultipleView
    from wagtail.snippets.views.snippets import CopyView
    from wagtail.snippets.views.snippets import CreateView
    from wagtail.snippets.views.snippets import EditView
    from wagtail.snippets.views.snippets import SnippetViewSet

    from .models import Calendar
    from .models import EventCategory
    from .options import OPTION_NAMES
    from .options import editable_options
    from .policy import get_policy

    def admin_queryset(model, request):
        """Return the rows of ``model`` that ``request`` may manage."""
        return model.snippet_viewset.get_queryset(request)

    def limit_to_admin(queryset, request):
        """Narrow ``queryset`` to the rows ``request`` may manage."""
        allowed = admin_queryset(queryset.model, request)
        return queryset.filter(pk__in=allowed.values("pk"))

    class PolicyScopedObjectMixin:
        """Answers 404 for a ``pk`` outside what the request may manage.

        It runs in ``setup()``, before the view loads anything: Wagtail's
        views load their object through ``get_object()`` with different
        signatures, and some without it.
        """

        def setup(self, request, *args, **kwargs):
            pk = kwargs.get("pk")
            if pk is not None:
                rows = admin_queryset(self.model, request)
                if not rows.filter(pk=unquote(str(pk))).exists():
                    raise Http404
            super().setup(request, *args, **kwargs)

    @cache
    def _scoped(view_class):
        return type(view_class.__name__, (PolicyScopedObjectMixin, view_class), {})

    class _LimitedObjectListMixin:
        def get_object_list(self):
            return limit_to_admin(super().get_object_list(), self.request)

    class PolicyChooseView(_LimitedObjectListMixin, ChooseView):
        pass

    class PolicyChooseResultsView(_LimitedObjectListMixin, ChooseResultsView):
        pass

    class PolicyChosenMultipleView(SnippetChosenMultipleView):
        def get_objects(self, pks):
            return limit_to_admin(super().get_objects(pks), self.request)

    class PolicySnippetChooserViewSet(SnippetChooserViewSet):
        """The snippet chooser, limited like its ``PolicySnippetViewSet``.

        ``chosen`` takes a ``pk``, which ``PolicyScopedObjectMixin`` checks.
        """

        choose_view_class = PolicyChooseView
        choose_results_view_class = PolicyChooseResultsView
        chosen_multiple_view_class = PolicyChosenMultipleView

        def construct_view(self, view_class, **kwargs):
            return super().construct_view(_scoped(view_class), **kwargs)

    class _RequestFormMixin:
        def get_form_kwargs(self):
            return {**super().get_form_kwargs(), "request": self.request}

    class PolicyCreateView(_RequestFormMixin, CreateView):
        pass

    class PolicyEditView(_RequestFormMixin, EditView):
        pass

    class PolicyCopyView(_RequestFormMixin, CopyView):
        pass

    class PolicySnippetViewSet(SnippetViewSet):
        """A snippet admin limited, on every view, to ``get_queryset(request)``.

        Its add, edit and copy views pass the form a ``request`` argument.
        """

        chooser_viewset_class = PolicySnippetChooserViewSet
        add_view_class = PolicyCreateView
        edit_view_class = PolicyEditView
        copy_view_class = PolicyCopyView

        def construct_view(self, view_class, **kwargs):
            return super().construct_view(_scoped(view_class), **kwargs)

    class CalendarAdminForm(WagtailAdminModelForm):
        """The calendar form: ``site`` offers only the policy's ``admin_sites``.

        When it holds one site, the field is left out and the calendar put on
        that site, as Wagtail's ``BaseCollectionMemberForm`` does for
        collections.
        """

        def __init__(self, *args, request, **kwargs):
            super().__init__(*args, **kwargs)
            sites = get_policy().admin_sites(request)
            if len(sites) == 1:
                del self.fields["site"]
                self.instance.site = sites[0]
            else:
                self.fields["site"].queryset = sites

        def _get_validation_exclusions(self):
            # Django leaves fields missing from the form out of the unique
            # checks. Keep an assigned site in them, so that a duplicate slug
            # on it is a form error rather than an IntegrityError.
            exclude = super()._get_validation_exclusions()
            if "site" not in self.fields:
                exclude.discard("site")
            return exclude

    class EventCategoryAdminForm(WagtailAdminModelForm):
        """The category form: ``calendar`` offers only the policy's calendars."""

        def __init__(self, *args, request, **kwargs):
            super().__init__(*args, **kwargs)
            self.fields["calendar"].queryset = get_policy().admin_calendars(request)

    class CalendarSnippetViewSet(PolicySnippetViewSet):
        """Snippet viewset for Calendar, limited to the policy's calendars."""

        model = Calendar
        panels = [
            FieldPanel("name"),
            FieldPanel("slug"),
            FieldPanel("site"),
            FieldPanel("views"),
            FieldPanel("default_view"),
            FieldPanel("template_set"),
            FieldPanel("label_providers"),
            FieldPanel("label_display"),
            FieldPanel("visible_start_hour"),
            FieldPanel("visible_end_hour"),
        ]

        def get_queryset(self, request):
            """Return the calendars the policy lets ``request`` manage."""
            return get_policy().admin_calendars(request)

        def get_edit_handler(self):
            """Leave out the options ``CALENDAR_EDITABLE_OPTIONS`` locks."""
            editable = editable_options()
            panels = [
                panel
                for panel in self.panels
                if panel.field_name not in OPTION_NAMES or panel.field_name in editable
            ]
            return ObjectList(panels, base_form_class=CalendarAdminForm).bind_to_model(
                self.model,
            )

    register_snippet(CalendarSnippetViewSet)

    class EventCategorySnippetViewSet(PolicySnippetViewSet):
        """Snippet viewset for EventCategory, limited to the categories of the
        policy's calendars."""

        model = EventCategory
        list_display = ["name", "calendar", "colour", "order"]
        panels = [
            FieldPanel("calendar"),
            FieldPanel("name"),
            FieldPanel("slug"),
            FieldPanel("colour"),
            FieldPanel("order"),
        ]

        def get_queryset(self, request):
            """Return the categories of the calendars ``request`` may manage."""
            return EventCategory.objects.filter(
                calendar__in=get_policy().admin_calendars(request),
            )

        def get_edit_handler(self):
            return ObjectList(
                self.panels,
                base_form_class=EventCategoryAdminForm,
            ).bind_to_model(self.model)

    register_snippet(EventCategorySnippetViewSet)

    class PolicyDeleteBulkAction(DeleteBulkAction):
        """Wagtail's snippet bulk delete, acting only on what the request may
        manage. Wagtail's own checks the model permission only."""

        models = [Calendar, EventCategory]

        def get_queryset(self, model, object_ids):
            rows = admin_queryset(model, self.request)
            return get_list_or_404(rows, pk__in=object_ids)

    # After wagtail.snippets' own delete action, which it replaces for these models.
    hooks.register("register_bulk_action", PolicyDeleteBulkAction, order=1)

    @hooks.register("register_permissions")
    def register_event_permissions():
        """List the Event permissions in Wagtail's group permissions screen."""
        return Permission.objects.filter(
            content_type__app_label="htmx_calendar",
            codename__in=[
                "add_event",
                "change_event",
                "delete_event",
                "publish_event",
            ],
        )

except (ImportError, RuntimeError):
    pass
