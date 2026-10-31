.PHONY: install test lint up down logs

install:
	cd apps/api && python -m pip install -e ".[dev]"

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
