.PHONY: help build push up up-dev rebuild format lint formatl lintl typecheck typecheck-sync test test-alembic test-ci test-pdb test-coverage update check-all migration migrate upgrade-core switch-core
REGISTRY ?= localhost:5000
VERSION ?= latest
INSTALL_DEV ?= false
UID:=$(shell id -u)
GID:=$(shell id -g)
TEST ?= # used to add testpath as argument to pytest, e.g. TEST=tests/api/v1/endpoints/test_melding.py
CORE_BRANCH ?= main

dc = docker compose
api = $(dc) run --rm --user=root meldingen
testdc = COMPOSE_TEST_PORT=0 IMGPROXY_OPEN_TELEMETRY_ENABLE=false $(dc) -p meldingen-test --profile test

help:
	@fgrep -h "##" $(MAKEFILE_LIST) | fgrep -v fgrep | sed -e 's/\\$$//' | sed -e 's/##//'

### DEV ###

up: ## Start Docker Compose stack (detached)
	$(dc) --profile full up -d

up-dev: ## Start only dependencies for the locally running API
	$(dc) --profile dev up -d --build

rebuild: ## Rebuild and start Docker Compose stack (detached)
	$(dc) --profile full up -d --build

format: ## Auto-fix formatting (ruff)
	$(api) uv run ruff format .

lint: ## Auto-fix linting issues (ruff)
	$(api) uv run ruff check --fix .

formatl: ## Auto-fix formatting (ruff)
	uv run ruff format .

lintl: ## Auto-fix linting issues (ruff)
	uv run ruff check --fix .

typecheck: ## Run mypy type checking
	$(api) sh -c "rm -rf .mypy_cache && uv run mypy --strict . | uv run mypy-baseline filter"

typecheck-sync: ## Run mypy type checking and update baseline
	$(api) sh -c "rm -rf .mypy_cache && uv run mypy --strict . | uv run mypy-baseline sync"

test: ## Run pytest (optional: make test TEST=tests/...)
	$(testdc) build tests
	$(testdc) run --rm tests pytest -v $(TEST)

test-alembic: ## Run migration tests separately from application tests
	$(testdc) build tests
	$(testdc) run --rm tests pytest --test-alembic -m alembic -v

test-ci: ## Run CI tests with coverage and JUnit output, then clean up
	@status=0; \
	$(testdc) up --build --abort-on-container-exit --exit-code-from tests || status=$$?; \
	$(testdc) down --volumes --remove-orphans || exit $$?; \
	exit $$status

test-pdb: ## Run pytest with python debugger on failure (optional: make test-pdb TEST=tests/...)
	$(testdc) build tests
	$(testdc) run --rm tests pytest -v --pdb $(TEST)

test-coverage: ## Run pytest with coverage and enforce minimum threshold
	$(testdc) build tests
	$(testdc) run --rm tests pytest --cov --cov-fail-under=95 --cov-precision=2 --cov-report=html:test-results/htmlcov -v $(TEST)

update: ## Update dependencies (uv)
	$(api) uv lock --upgrade

upgrade-core: ## Upgrade only meldingen-core
	$(api) uv lock --upgrade-package meldingen-core

switch-core: ## Switch meldingen-core to a specific branch or otherwise main, e.g. make switch-core CORE_BRANCH=feature/my-branch
	$(api) uv add meldingen-core --branch "$(CORE_BRANCH)"

check-all: ## Run all checks (format, lint, typecheck, test)
	$(MAKE) format
	$(MAKE) lint
	$(MAKE) typecheck
	$(MAKE) test-alembic
	$(MAKE) test

migration: ## Create a new Alembic migration (usage: make migration NAME="add new column")
	@if [ -z "$(NAME)" ]; then \
		echo "Error: NAME is required. Usage: make migration NAME=\"add new column\""; \
		exit 1; \
	fi
	$(api) alembic revision --autogenerate -m "$(NAME)"

migrate: ## Run Alembic migrations
	$(api) alembic upgrade head

lock: ## Create a new Poetry lock file
	$(api) uv lock

### CI ###

build/%:
	cp .env.example .env
	$(dc) build $*

push/%:
	$(dc) push $*
