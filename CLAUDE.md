# django-htmx-calendar

## Testing

- Use **pytest-django** fixtures — do not manually instantiate `RequestFactory`, `Client`, etc. in tests. Use the built-in fixtures: `rf` (RequestFactory), `client`, `settings`, `mailoutbox`, etc. See https://pytest-django.readthedocs.io/en/latest/helpers.html#fixtures
- Use the `settings` fixture (not `override_settings` context managers) to override Django settings in tests.
- All imports must be at the **top level** of each module. Do not import inside functions or methods unless there is a clear, documented reason.

### Running tests

```bash
make test-core      # core unit tests (tests/core/)
make test-cms       # CMS integration tests (tests/integration/cms/)
make test-wagtail   # Wagtail integration tests (tests/integration/wagtail/)
make test           # all three suites
```
