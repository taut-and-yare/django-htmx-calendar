# Changelog

## [Unreleased]

### Planned

- **Drop `django-htmx` dependency** — the package declares `django-htmx` as a dependency but only
  uses `request.htmx` in one place (`get_template_for_mode` in `views.py`). Replace with a direct
  header check: `request.headers.get("HX-Request") == "true"`. Also remove `django_htmx` from
  test settings middleware and `INSTALLED_APPS`. No library needed for the `HX-Trigger` response
  headers — those are already plain `json.dumps()` calls.

- **Drop Alpine.js dependency** — Alpine.js is currently used in `forms.py` (duration picker,
  conditional field visibility), `templates/calendrier/modal_form.html` (recurrent/unavailability
  toggles), and UI chrome templates (`header_section.html`, `mode_toggle.html`). Replace all
  usages with vanilla JS before publication so the package has no implicit frontend framework
  dependency.

- **Rename package from `calendrier` to `htmx_calendar`** — `calendrier` is a French placeholder.
  The target importable name is `htmx_calendar` (no hyphen — `hx-calendar` is not a valid Python
  identifier, and `calendar` shadows the stdlib). At rename time, a `RunSQL` data migration must
  update `django_migrations` rows from `app_label='calendrier'` to `app_label='htmx_calendar'`
  to avoid Django re-applying already-applied migrations.
