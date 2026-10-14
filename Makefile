# Use the project virtualenv so every target works with or without
# `source .venv/bin/activate`.
PYTHON = .venv/bin/python
PYTEST = $(PYTHON) -m pytest
MANAGE = $(PYTHON) manage.py
# Interpreter used to create .venv. Must be Python 3.12 or later.
BOOTSTRAP_PYTHON ?= python3.12

.DEFAULT_GOAL := help

# ── Help ──────────────────────────────────────────────────────────────────────

.PHONY: help
help:  ## Show available targets
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  %-20s %s\n", $$1, $$2}'

# ── Setup ─────────────────────────────────────────────────────────────────────

.PHONY: install
install:  ## Create .venv (if missing) and install all dev dependencies
	test -d .venv || $(BOOTSTRAP_PYTHON) -m venv .venv
	$(PYTHON) -m pip install -e ".[dev]" -q

# ── Tests ─────────────────────────────────────────────────────────────────────

.PHONY: test-core
test-core:  ## Run core unit tests (tests/core/)
	$(PYTEST) tests/core/ -q

.PHONY: test-wagtail
test-wagtail:  ## Run Wagtail integration tests (tests/integration/wagtail/)
	DJANGO_SETTINGS_MODULE=tests.settings.wagtail $(PYTEST) tests/integration/wagtail/ -q

.PHONY: test
test: test-core test-wagtail  ## Run the core and Wagtail suites in the dev virtualenv

.PHONY: test-matrix
test-matrix:  ## Run every supported Python/Django/Wagtail combination through tox
	$(PYTHON) -m tox

# ── Sandbox databases ─────────────────────────────────────────────────────────

.PHONY: migrate
migrate:  ## Apply migrations to the plain and Wagtail sandbox databases
	$(MANAGE) migrate --settings=sandbox.plain.settings
	$(MANAGE) migrate --settings=sandbox.wagtail.settings

.PHONY: seed
seed:  ## Seed demo Site, Calendar, and Events in the plain and Wagtail sandboxes (idempotent)
	$(MANAGE) create_sample_data --settings=sandbox.plain.settings
	$(MANAGE) create_sample_data --settings=sandbox.wagtail.settings

# ── First-time setup ──────────────────────────────────────────────────────────

.PHONY: dev
dev: install migrate seed  ## Full first-time setup: install + migrate + seed

# ── Sandbox servers ───────────────────────────────────────────────────────────

.PHONY: serve
serve:  ## Start the plain sandbox server  →  /cal/demo/monthly/
	$(MANAGE) runserver --settings=sandbox.plain.settings

.PHONY: serve-wagtail
serve-wagtail:  ## Start the Wagtail sandbox server  →  /cal/demo/monthly/ + /wagtail/
	$(MANAGE) runserver --settings=sandbox.wagtail.settings

.PHONY: check-sandbox
check-sandbox:  ## Request the demo calendar and post an event in both sandboxes
	$(MANAGE) check_sandbox --settings=sandbox.plain.settings
	$(MANAGE) check_sandbox --settings=sandbox.wagtail.settings

# ── django CMS (frozen: not maintained, not part of `make test` or CI) ───────

.PHONY: setup-cms
setup-cms:  ## Install the cms extra, then migrate and seed the CMS sandbox
	$(PYTHON) -m pip install -e ".[cms]" -q
	$(MANAGE) migrate --settings=sandbox.djangocms.settings
	$(MANAGE) create_sample_data --settings=sandbox.djangocms.settings

.PHONY: test-cms
test-cms:  ## Run the frozen CMS tests (needs `make setup-cms`)
	DJANGO_SETTINGS_MODULE=tests.settings.cms $(PYTEST) tests/integration/cms/ -q

.PHONY: serve-cms
serve-cms:  ## Start the CMS sandbox server  →  /fr/cal/demo/monthly/
	$(MANAGE) runserver --settings=sandbox.djangocms.settings
