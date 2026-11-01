.PHONY: install test lint up down logs setup-hooks

install:
	cd apps/api && python -m pip install -e ".[dev]"

setup-hooks:
	mkdir -p .git/hooks
	cp scripts/hooks/pre-push .git/hooks/pre-push
	chmod +x .git/hooks/pre-push
	@echo "Git pre-push hook installed successfully."

test:
	cd apps/api && pytest

lint:
	cd apps/api && ruff check app tests

up:
	docker compose -f infrastructure/compose.yaml --env-file .env up --build

down:
	docker compose -f infrastructure/compose.yaml --env-file .env down

logs:
	docker compose -f infrastructure/compose.yaml --env-file .env logs -f
