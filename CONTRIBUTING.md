# Contributing to Raly

Welcome! We appreciate contributions from developers, researchers, and journal editors.

## Quick Rules Summary

1. Always pull from and branch off **`dev`** (never commit directly to `dev` or `main`).
2. Create a descriptive branch: `<type>/<your-username>/<task-desc>` (e.g., `feature/alex/physics-domain-profile`).
3. Open a Pull Request targeting **`dev`**.
4. All PRs require code review approval and passing CI checks.

## External Open-Source Contributors (Fork & PR)

1. Click **Fork** on GitHub to fork `jmreddy2106/raly` to your account.
2. Clone your fork and add `upstream`:
   ```bash
   git clone https://github.com/<your-username>/raly.git
   cd raly
   git remote add upstream https://github.com/jmreddy2106/raly.git
   git fetch upstream
   git checkout -b feature/<your-username>/<task-name> upstream/dev
   ```
3. Run tests locally before opening a Pull Request:
   - **Backend (`pytest`)**:
     ```bash
     PYTHONPATH=. pytest apps/api/tests services/ingestion/tests services/search/tests services/review-engine/tests -v
     ```
   - **Web (`apps/web`)**:
     ```bash
     cd apps/web && npm ci && npm run build
     ```
   - **Mobile (`apps/mobile`)**:
     ```bash
     cd apps/mobile && npm ci && npx tsc --noEmit
     ```
4. Push to your fork and open a Pull Request against `jmreddy2106/raly:dev`.

## Additional Docs

- [Git Collaboration & Branching Setup Rules](docs/setup/git-collaboration-rules.md)
- [Contribution Guide](docs/contribution-guide.md)
- [Code of Conduct](CODE_OF_CONDUCT.md)
