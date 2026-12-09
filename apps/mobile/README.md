# Raly Mobile (`apps/mobile`)

Expo SDK 52 + React Native + TypeScript mobile client for the Raly AI Research Paper Quality Review & Intelligence Platform.

## Features

- **Upload & Review (`src/screens/UploadReviewScreen.tsx`)**
  - Pick manuscript files (`.pdf`, `.md`, `.txt`, `.doc`, `.docx`, `.rtf`, `.tex`, `.html`) via `expo-document-picker`, or paste manuscript text directly.
  - Toggle `paid_access` between **Free tier (2 pages)** and **Pay-as-you-go (full paper)**.
  - Displays the full review report: Overall Score, Descriptive Band, Calibration Disclaimer, SaaS Page Metering breakdown, 6 Dimension cards, and 14-field Question Evidence cards.
- **Semantic Search & DOI Ingestion (`src/screens/SearchScreen.tsx`)**
  - Query `pgvector` semantic search (`/api/v1/search/semantic`) with configurable `top_k`.
  - Ingest open-access papers by DOI (`/api/v1/papers/ingest/doi`) and index chunks into `pgvector`.
- **Scoring Rubric (`src/screens/RubricScreen.tsx`)**
  - Fetches `/api/v1/reviews/rubric` and displays the 6 dimensions, suggested/percentage/normalized weights, scoring formulas, and descriptive bands.

## Prerequisites

- Node.js 18+
- Raly FastAPI backend running (default `http://localhost:8000`)

## Setup & Run

```bash
cd apps/mobile
npm install
npm run typecheck
npm start
```

From the Expo CLI:
- Press `i` for iOS Simulator
- Press `a` for Android Emulator
- Scan the QR code with Expo Go on a physical device

## Configuring the API URL

By default, the app connects to `http://localhost:8000`. You can override this in three ways:

1. **In-app Settings**: Tap the gear icon in the top-right header to switch between `http://localhost:8000`, `http://10.0.2.2:8000` (Android Emulator), or a custom LAN IP (for physical devices).
2. **Environment variable**:
   ```bash
   EXPO_PUBLIC_RALY_API_URL=http://192.168.1.42:8000 npm start
   ```
3. **Programmatically**: Call `setApiBaseUrl(...)` or `resolveApiBaseUrl(lanIp)` from `src/services/api.ts`.
