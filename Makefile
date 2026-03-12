.DEFAULT_GOAL := help
SHELL := /bin/bash

# ── Bootstrap ────────────────────────────────────────────────────────────────

.PHONY: install
install: ## Install package with dev extras via uv
	uv sync --extra dev

.PHONY: bootstrap
bootstrap: install pre-commit-install ## Full local setup: install + pre-commit
	@echo "Done. Run commands with: uv run <cmd> or make <target>"

# ── Quality ──────────────────────────────────────────────────────────────────

.PHONY: fmt
fmt: ## Format code with ruff
	uv run ruff format src/ tests/ jobs/

.PHONY: lint
lint: ## Lint code with ruff
	uv run ruff check src/ tests/ jobs/

.PHONY: lint-fix
lint-fix: ## Lint + auto-fix
	uv run ruff check --fix src/ tests/ jobs/

.PHONY: typecheck
typecheck: ## Run mypy type checks
	uv run mypy src/

.PHONY: check
check: lint typecheck ## Run all static checks

# ── Tests ────────────────────────────────────────────────────────────────────

.PHONY: test
test: ## Run all tests (excluding integration)
	uv run pytest

.PHONY: test-unit
test-unit: ## Run unit tests only
	uv run pytest tests/unit/

.PHONY: test-spark
test-spark: ## Run Spark tests only
	uv run pytest tests/spark/

.PHONY: test-all
test-all: ## Run all tests including integration
	uv run pytest -m "" --tb=short

.PHONY: coverage
coverage: ## Run tests with coverage report
	uv run pytest --cov=openspark --cov-report=html --cov-report=term

# ── Run ──────────────────────────────────────────────────────────────────────

.PHONY: run
run: ## Run sample pipeline locally
	OPENSPARK_ENV=local uv run python -m jobs.run_customer_orders

.PHONY: demo
demo: ## Run demo pipeline with pretty terminal output
	OPENSPARK_ENV=local uv run python -m jobs.demo

.PHONY: run-docker
run-docker: ## Run sample pipeline in Docker
	docker compose run --rm spark-app python -m jobs.run_customer_orders

# ── Docker ───────────────────────────────────────────────────────────────────

.PHONY: docker-build
docker-build: ## Build Docker image
	docker compose build

.PHONY: docker-shell
docker-shell: ## Open shell in Docker container
	docker compose run --rm spark-app bash

# ── JDBC Drivers ─────────────────────────────────────────────────────────────

.PHONY: fetch-jars
fetch-jars: ## Download JDBC jars declared in jars/manifest.yaml
	uv run python scripts/fetch_jars.py

.PHONY: verify-jars
verify-jars: ## Verify downloaded jars match manifest checksums
	uv run python scripts/fetch_jars.py --verify

# ── Package ──────────────────────────────────────────────────────────────────

.PHONY: build
build: ## Build wheel and sdist
	uv build

.PHONY: clean
clean: ## Remove build artifacts and caches
	rm -rf dist/ build/ *.egg-info src/*.egg-info
	rm -rf .pytest_cache .mypy_cache .ruff_cache htmlcov .coverage
	rm -rf metastore_db derby.log spark-warehouse
	find . -type d -name __pycache__ -exec rm -rf {} +

# ── Pre-commit ───────────────────────────────────────────────────────────────

.PHONY: pre-commit-install
pre-commit-install: ## Install pre-commit hooks
	uv run pre-commit install

# ── Diagnostics ──────────────────────────────────────────────────────────────

.PHONY: doctor
doctor: ## Check environment health (proxy, Java, SSL, disk)
	uv run python scripts/doctor.py

# ── Help ─────────────────────────────────────────────────────────────────────

.PHONY: help
help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'
