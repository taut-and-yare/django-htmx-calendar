# django-htmx-calendar

## Testing

- Use **pytest-django** fixtures — do not manually instantiate `RequestFactory`, `Client`, etc. in tests. Use the built-in fixtures: `rf` (RequestFactory), `client`, `settings`, `mailoutbox`, etc. See https://pytest-django.readthedocs.io/en/latest/helpers.html#fixtures
- Use the `settings` fixture (not `override_settings` context managers) to override Django settings in tests.
- All imports must be at the **top level** of each module. Do not import inside functions or methods unless there is a clear, documented reason.

### Running tests

```bash
make test-core      # core unit tests (tests/core/)
make test-wagtail   # Wagtail integration tests (tests/integration/wagtail/)
make test           # both suites, in the dev virtualenv
make test-matrix    # every supported Python/Django/Wagtail combination (tox)
```

django CMS support is frozen: `tests/integration/cms/` is not part of
`make test` or CI. `make setup-cms`, then `make test-cms`, runs it by hand.
