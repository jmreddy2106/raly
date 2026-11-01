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

- Protected branches: `main` (production releases) and `dev` (active integration).
- Collaborators pull only from `dev`. Direct push to `main` is reserved for repository owners; direct push to `dev` is prohibited for all.
- Each collaborator creates their own feature branch off `dev` (`<type>/<username>/<task>`).
- Push personal branches to remote and raise Pull Requests targeting `dev`.
- Require code review approvals and passing CI before merging.
- Link branches and pull requests to ClickUp tasks.
- Full details: see [Git Collaboration & Branching Rules](docs/setup/git-collaboration-rules.md).

## Responsible data collection

Use approved metadata APIs and download full text only when access terms
and licenses permit. Protect uploaded manuscripts and never commit them to Git.
