# Raly

**Research Reviewed. Insights Revealed.**

Raly is an AI-assisted research intelligence platform for paper discovery,
metadata indexing, evidence-backed paper review, literature search,
similarity analysis, and research analytics.

## Demo

![Raly Demo](docs/assets/raly-demo.gif)

## Development strategy

1. Build and validate a local proof of concept.
2. Evaluate results against human-reviewed papers.
3. Deploy to AWS after the POC meets its acceptance criteria.

## Key Capabilities

- **Multi-Format Upload, Document-Type Selector & Structural Gate**: Supports `.pdf`, `.md`, `.txt`, `.doc`, `.docx`, `.rtf`, `.tex`, `.html`, `.htm`, enforces a 30-character Paper Identifier cap, rejects image-only/scanned PDFs lacking selectable text, defaults to **Research Paper** (`research_paper`) with dropdown selection (`term_paper`, `thesis`, `survey_review`, `technical_report`, `auto`) via `GET /api/v1/reviews/document-types`, and classifies manuscripts using section signals (`Abstract`, `Introduction`, `Literature / Related Work`, `Methodology`, `Results / Results and Discussions`, `Conclusion`, `References`) and genre cues.
- **Domain-Aware Contextual Heuristics**: Fast, deterministic review across 10 research domains (`ai_ml`, `biomedical`, `systems`, `social_hci`, `finance_econ`, `physics_chem`, `climate_env`, `law_policy`, `robotics`, `general`) with auto-detection (`GET /api/v1/reviews/domains`), paper-specific quoted evidence, and optional local LLM synthesis (Ollama / LM Studio).
- **6-Dimension Quality Review & Exports**: Weighted 0–100 scoring, 1–5 evidence-backed questionnaire, editor decision workflow (`accept`, `minor_revision`, `major_revision`, `reject`) with email notifications, and `.pdf` / `.md` / `.json` report exports.
- **Semantic Search, Similarity Links & Admin Collector**: `pgvector` semantic search with clickable similarity match URLs (`doi.org`, `arxiv.org`, PDF) and topic-rotating **Admin Collect / Stop** controls (`GET/POST /api/v1/papers/collect/*`).
- **Interactive D3 v7 Author Collaboration Graph (Web)**: Search any author in the database (`GET /api/v1/authors/graph`) with Force/Tree layouts, hop filtering, drag-to-pin/double-click-to-unpin nodes, and a Bootstrap 5 + Bootstrap Icons inspector drawer.

## Architecture

![Raly Architecture Diagram](docs/architecture/raly-architecture.jpg)

## Modules

- `apps/web`: frontend
- `apps/mobile`: React Native (Expo) mobile app (Upload & Review)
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

## Test Mobile App (React Native / Expo)

The mobile app (`apps/mobile`) is focused on **Upload & Review** (file upload or pasted text, 30-character Paper Identifier cap, and PDF report download). Heavy tasks such as corpus collection, semantic search, and LLM inference run on the backend server—the mobile client only sends the manuscript and chosen `llm_model` ID to the API.

1. **Start the backend stack** (includes API on port `8000`):
   ```bash
   docker compose -f infrastructure/compose.yaml --env-file .env up -d --build api web
   ```
   *(Optional)* Ensure Ollama is running on your host (`ollama serve`) with a pulled model (e.g., `ollama pull deepseek-r1:1.5b`) so the server LLM selector lists it.

2. **Start the Expo dev server**:
   ```bash
   cd apps/mobile
   npm install
   npx expo start
   ```

3. **Connect a device or emulator**:
   - **Android physical device over USB** (recommended for local testing):
     ```bash
     adb reverse tcp:8000 tcp:8000
     ```
     Scan the Expo QR code with **Expo Go**, and keep the API URL in the app's **Settings** gear icon at `http://localhost:8000`.
   - **Android physical device / iPhone over Wi-Fi**:
     Open the **Settings** gear icon in the top-right of the Raly mobile app and set the API URL to `http://<YOUR_COMPUTER_LAN_IP>:8000`.
   - **Android Emulator**:
     Tap the `10.0.2.2:8000` preset in the app's **Settings** modal.
   - **iOS Simulator**:
     Press `i` in the Expo terminal; `http://localhost:8000` works directly.

4. **Typecheck and build `.apk` / `.ipa`**:
   - **TypeScript check**:
     ```bash
     cd apps/mobile && npx tsc --noEmit
     ```
   - **Local Android `.apk`** (requires JDK 17/21 + Android SDK; point `apps/mobile/android/local.properties` to `sdk.dir=$HOME/Library/Android/sdk`):
     ```bash
     cd apps/mobile
     npx expo prebuild --platform android
     cd android && ./gradlew assembleRelease
     ```
     Install via USB (`adb install -r app/build/outputs/apk/release/app-release.apk`) or over Wi-Fi (`python3 -m http.server 8090` in `app/build/outputs/apk/release` and open `http://<YOUR_COMPUTER_LAN_IP>:8090/app-release.apk` on your phone).
   - **Cloud `.apk` / `.ipa` via EAS** (uses `apps/mobile/eas.json`):
     ```bash
     cd apps/mobile
     npx eas build -p android --profile preview
     npx eas build -p ios --profile preview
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
