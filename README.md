# Raly

**Research Reviewed. Insights Revealed.**

Raly is an AI-assisted research intelligence platform for paper discovery,
metadata indexing, evidence-backed paper review, literature search,
similarity analysis, and research analytics.

## Development strategy

1. Build and validate a local proof of concept.
2. Evaluate results against human-reviewed papers.
3. Deploy to AWS after the POC meets its acceptance criteria.

## Modules

- `apps/web`: frontend
- `apps/api`: backend API
- `services/ingestion`: paper discovery and metadata
- `services/document-processing`: PDF extraction and parsing
- `services/review-engine`: paper review and scoring
- `services/search`: semantic retrieval and similarity
- `services/analytics`: research graphs and trends
- `packages/contracts`: shared data contracts
- `packages/database`: models and migrations
- `infrastructure`: local Docker and future AWS resources

## Prerequisites

- Python 3.12
- Node.js 22+
- Docker and Docker Compose
- Git

## Start locally

```bash
cp .env.example .env
# Edit .env and set POSTGRES_PASSWORD to a local development password.
docker compose -f infrastructure/compose.yaml --env-file .env up --build
```

Services:
- Frontend: http://localhost:3000
- API health: http://localhost:8000/health
- API documentation: http://localhost:8000/docs
- PostgreSQL: localhost:5432

## Run backend tests

```bash
python3 -m venv .venv
source .venv/bin/activate
make install
make test
```

## Team workflow

- Protect `main`.
- Work on short-lived feature branches.
- Link branches and pull requests to ClickUp tasks.
- Require code review and passing CI.
- Agree on API and schema changes before integration.

## Responsible data collection

Use approved metadata APIs and download full text only when access terms
and licenses permit. Protect uploaded manuscripts and never commit them to Git.
