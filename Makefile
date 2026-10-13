# Use the project virtualenv so every target works with or without
# `source .venv/bin/activate`.
PYTHON = .venv/bin/python
PYTEST = $(PYTHON) -m pytest
MANAGE = $(PYTHON) manage.py

.DEFAULT_GOAL := help

# ── Help ──────────────────────────────────────────────────────────────────────

.PHONY: help
help:  ## Show available targets
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  %-20s %s\n", $$1, $$2}'

# ── Setup ─────────────────────────────────────────────────────────────────────

.PHONY: install
install:  ## Create .venv (if missing) and install all dev dependencies
	test -d .venv || python -m venv .venv
	$(PYTHON) -m pip install -e ".[dev]" -q

# ── Tests ─────────────────────────────────────────────────────────────────────

.PHONY: test-core
test-core:  ## Run core unit tests (tests/core/)
	$(PYTEST) tests/core/ -q

.PHONY: test-cms
test-cms:  ## Run CMS integration tests (tests/integration/cms/)
	DJANGO_SETTINGS_MODULE=tests.settings.cms $(PYTEST) tests/integration/cms/ -q

.PHONY: test-wagtail
test-wagtail:  ## Run Wagtail integration tests (tests/integration/wagtail/)
	DJANGO_SETTINGS_MODULE=tests.settings.wagtail $(PYTEST) tests/integration/wagtail/ -q

.PHONY: test
test: test-core test-cms test-wagtail  ## Run all test suites (core + cms + wagtail)

# ── Sandbox databases ─────────────────────────────────────────────────────────

.PHONY: migrate
migrate:  ## Apply migrations to all three sandbox databases
	$(MANAGE) migrate --settings=sandbox.plain.settings
	$(MANAGE) migrate --settings=sandbox.djangocms.settings
	$(MANAGE) migrate --settings=sandbox.wagtail.settings

.PHONY: seed
seed:  ## Seed demo Site, Calendar, and Events in all three sandbox databases (idempotent)
	$(MANAGE) create_sample_data --settings=sandbox.plain.settings
	$(MANAGE) create_sample_data --settings=sandbox.djangocms.settings
	$(MANAGE) create_sample_data --settings=sandbox.wagtail.settings

# ── First-time setup ──────────────────────────────────────────────────────────

.PHONY: dev
dev: install migrate seed  ## Full first-time setup: install + migrate + seed all sandboxes

# ── Sandbox servers ───────────────────────────────────────────────────────────

.PHONY: serve
serve:  ## Start the plain sandbox server  →  /cal/demo/monthly/
	$(MANAGE) runserver --settings=sandbox.plain.settings

.PHONY: serve-cms
serve-cms:  ## Start the CMS sandbox server  →  /fr/cal/demo/monthly/
	$(MANAGE) runserver --settings=sandbox.djangocms.settings

.PHONY: serve-wagtail
serve-wagtail:  ## Start the Wagtail sandbox server  →  /cal/demo/monthly/ + /wagtail/
	$(MANAGE) runserver --settings=sandbox.wagtail.settings
