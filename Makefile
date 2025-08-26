# Makefile for Backend Development and Testing

.PHONY: help install test test-quick test-coverage test-e2e test-performance lint format security clean dev docs

# Colors
BLUE := \033[0;34m
GREEN := \033[0;32m
YELLOW := \033[1;33m
RED := \033[0;31m
NC := \033[0m # No Color

# Default target
help: ## Show this help message
	@echo "$(BLUE)Backend Development Commands$(NC)"
	@echo "================================"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "$(GREEN)%-20s$(NC) %s\n", $$1, $$2}'

# Development setup
install: ## Install all dependencies
	@echo "$(BLUE)Installing dependencies...$(NC)"
	pip install -r requirements.txt
	pip install -r tests/test_requirements.txt
	@echo "$(GREEN)Dependencies installed successfully$(NC)"

install-dev: ## Install development dependencies
	@echo "$(BLUE)Installing development dependencies...$(NC)"
	pip install -r requirements.txt
	pip install -r tests/test_requirements.txt
	pip install black isort flake8 mypy pre-commit
	pre-commit install
	@echo "$(GREEN)Development environment set up$(NC)"

# Database operations
db-upgrade: ## Run database migrations
	@echo "$(BLUE)Running database migrations...$(NC)"
	alembic upgrade head
	@echo "$(GREEN)Database migrations completed$(NC)"

db-migrate: ## Generate new migration
	@echo "$(BLUE)Generating new migration...$(NC)"
	@read -p "Migration message: " msg; \
	alembic revision --autogenerate -m "$$msg"
	@echo "$(GREEN)Migration generated$(NC)"

db-reset: ## Reset database (development only)
	@echo "$(YELLOW)Resetting database...$(NC)"
	alembic downgrade base
	alembic upgrade head
	@echo "$(GREEN)Database reset completed$(NC)"

# Testing
test: ## Run all tests with coverage
	@echo "$(BLUE)Running all tests...$(NC)"
	./scripts/run-tests.sh
	@echo "$(GREEN)All tests completed$(NC)"

test-quick: ## Run quick tests only (exclude slow tests)
	@echo "$(BLUE)Running quick tests...$(NC)"
	./scripts/run-tests.sh --quick
	@echo "$(GREEN)Quick tests completed$(NC)"

test-unit: ## Run unit tests only
	@echo "$(BLUE)Running unit tests...$(NC)"
	./scripts/run-tests.sh --unit
	@echo "$(GREEN)Unit tests completed$(NC)"

test-integration: ## Run integration tests only
	@echo "$(BLUE)Running integration tests...$(NC)"
	./scripts/run-tests.sh --integration
	@echo "$(GREEN)Integration tests completed$(NC)"

test-e2e: ## Run end-to-end tests
	@echo "$(BLUE)Running E2E tests...$(NC)"
	./scripts/run-tests.sh --e2e
	@echo "$(GREEN)E2E tests completed$(NC)"

test-performance: ## Run performance tests
	@echo "$(BLUE)Running performance tests...$(NC)"
	./scripts/run-tests.sh --performance
	@echo "$(GREEN)Performance tests completed$(NC)"

test-coverage: ## Generate and open coverage report
	@echo "$(BLUE)Generating coverage report...$(NC)"
	./scripts/run-tests.sh --coverage-only
	@if command -v open >/dev/null 2>&1; then \
		open coverage-reports/html/index.html; \
	elif command -v xdg-open >/dev/null 2>&1; then \
		xdg-open coverage-reports/html/index.html; \
	else \
		echo "$(GREEN)Coverage report available at: coverage-reports/html/index.html$(NC)"; \
	fi

test-parallel: ## Run tests in parallel
	@echo "$(BLUE)Running tests in parallel...$(NC)"
	./scripts/run-tests.sh --parallel
	@echo "$(GREEN)Parallel tests completed$(NC)"

# Code quality
lint: ## Run linting checks
	@echo "$(BLUE)Running linting checks...$(NC)"
	flake8 app/ tests/ --max-line-length=88 --extend-ignore=E203,W503
	@echo "$(GREEN)Linting completed$(NC)"

format: ## Format code with black and isort
	@echo "$(BLUE)Formatting code...$(NC)"
	black app/ tests/
	isort app/ tests/
	@echo "$(GREEN)Code formatting completed$(NC)"

format-check: ## Check code formatting without making changes
	@echo "$(BLUE)Checking code formatting...$(NC)"
	black --check --diff app/ tests/
	isort --check-only --diff app/ tests/

type-check: ## Run type checking with mypy
	@echo "$(BLUE)Running type checks...$(NC)"
	mypy app/ --ignore-missing-imports
	@echo "$(GREEN)Type checking completed$(NC)"

security: ## Run security checks
	@echo "$(BLUE)Running security checks...$(NC)"
	bandit -r app/
	safety check
	@echo "$(GREEN)Security checks completed$(NC)"

quality: format lint type-check security ## Run all code quality checks

# Development server
dev: ## Start development server
	@echo "$(BLUE)Starting development server...$(NC)"
	python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000

dev-debug: ## Start development server with debugging
	@echo "$(BLUE)Starting development server in debug mode...$(NC)"
	python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000 --log-level debug

# API documentation
docs: ## Generate and serve API documentation
	@echo "$(BLUE)API documentation available at:$(NC)"
	@echo "  Swagger UI: http://localhost:8000/docs"
	@echo "  ReDoc: http://localhost:8000/redoc"
	@echo "  OpenAPI JSON: http://localhost:8000/openapi.json"

# Cleanup
clean: ## Clean up temporary files and caches
	@echo "$(BLUE)Cleaning up...$(NC)"
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	find . -type f -name "*.pyo" -delete 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	rm -rf .pytest_cache/
	rm -rf .coverage
	rm -rf htmlcov/
	rm -rf coverage-reports/
	rm -rf test-results/
	rm -f test.db*
	@echo "$(GREEN)Cleanup completed$(NC)"

# Production
build: ## Build production image
	@echo "$(BLUE)Building production Docker image...$(NC)"
	docker build -t agente-investimentos-backend .
	@echo "$(GREEN)Docker image built$(NC)"

# Health checks
health-check: ## Check if the API is running and healthy
	@echo "$(BLUE)Checking API health...$(NC)"
	@if curl -f http://localhost:8000/health >/dev/null 2>&1; then \
		echo "$(GREEN)✅ API is healthy$(NC)"; \
	else \
		echo "$(RED)❌ API is not responding$(NC)"; \
		exit 1; \
	fi

# Load testing
load-test: ## Run load tests against running API
	@echo "$(BLUE)Running load tests...$(NC)"
	@if ! curl -f http://localhost:8000/health >/dev/null 2>&1; then \
		echo "$(RED)API is not running. Start it with 'make dev' first$(NC)"; \
		exit 1; \
	fi
	locust -f tests/load_tests/locustfile.py --host=http://localhost:8000
	@echo "$(GREEN)Load tests completed$(NC)"

# Database seeding (development)
seed-dev: ## Seed database with development data
	@echo "$(BLUE)Seeding database with development data...$(NC)"
	python scripts/seed_dev_data.py
	@echo "$(GREEN)Database seeded$(NC)"

# Backup and restore (development)
backup-dev: ## Backup development database
	@echo "$(BLUE)Backing up development database...$(NC)"
	@mkdir -p backups
	@timestamp=$$(date +%Y%m%d_%H%M%S); \
	cp agente_investimentos.db backups/agente_investimentos_$$timestamp.db && \
	echo "$(GREEN)Database backed up to: backups/agente_investimentos_$$timestamp.db$(NC)"

# Environment checks
check-env: ## Check if all required environment variables are set
	@echo "$(BLUE)Checking environment variables...$(NC)"
	@python -c "
import os
required_vars = ['SECRET_KEY', 'DATABASE_URL']
missing = [var for var in required_vars if not os.getenv(var)]
if missing:
    print('$(RED)Missing environment variables: ' + ', '.join(missing) + '$(NC)')
    exit(1)
else:
    print('$(GREEN)All required environment variables are set$(NC)')
"

# Pre-commit setup
setup-hooks: ## Set up pre-commit hooks
	@echo "$(BLUE)Setting up pre-commit hooks...$(NC)"
	pre-commit install
	pre-commit install --hook-type commit-msg
	@echo "$(GREEN)Pre-commit hooks installed$(NC)"

run-hooks: ## Run pre-commit hooks on all files
	@echo "$(BLUE)Running pre-commit hooks...$(NC)"
	pre-commit run --all-files
	@echo "$(GREEN)Pre-commit hooks completed$(NC)"

# CI/CD simulation
ci-test: ## Simulate CI/CD test pipeline
	@echo "$(BLUE)Simulating CI/CD pipeline...$(NC)"
	$(MAKE) format-check
	$(MAKE) lint
	$(MAKE) type-check
	$(MAKE) security
	$(MAKE) test-quick
	@echo "$(GREEN)CI/CD simulation completed successfully$(NC)"

# Monitoring and profiling
profile: ## Profile the application performance
	@echo "$(BLUE)Profiling application...$(NC)"
	python -m cProfile -o profile_output.prof -m uvicorn main:app --host 0.0.0.0 --port 8001 &
	sleep 5
	curl http://localhost:8001/health
	pkill -f "uvicorn main:app"
	python -c "import pstats; pstats.Stats('profile_output.prof').sort_stats('cumulative').print_stats(20)"
	rm profile_output.prof
	@echo "$(GREEN)Profiling completed$(NC)"

# Full development workflow
dev-setup: install-dev setup-hooks db-upgrade ## Complete development environment setup
	@echo "$(GREEN)🎉 Development environment is ready!$(NC)"
	@echo "$(BLUE)Next steps:$(NC)"
	@echo "  1. Copy .env.example to .env and configure"
	@echo "  2. Run 'make dev' to start the development server"
	@echo "  3. Visit http://localhost:8000/docs for API documentation"

# Quick commands for common workflows
quick-test: format lint test-quick ## Quick development test cycle

full-test: format lint type-check security test ## Complete test cycle

deploy-check: ci-test test-e2e ## Pre-deployment checks