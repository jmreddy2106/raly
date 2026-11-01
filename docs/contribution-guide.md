# Contributing to Raly

Thank you for contributing to Raly! To maintain a clean and reliable codebase, all contributors must adhere to our branching and contribution model.

> **Detailed Setup & Rules Guide**: Please read the complete [Git Collaboration & Branching Rules](docs/setup/git-collaboration-rules.md) for full commands, naming conventions, and admin policies.

---

## Contribution Workflow

1. **Pull the latest `dev` branch**:
   - Collaborators work against `dev` only. Do not branch off `main`.
   - `git checkout dev && git pull origin dev`

2. **Create your own personal branch**:
   - Branch naming format: `<type>/<your-name>/<task-description>`
   - Example: `git checkout -b feature/alex/pdf-extractor`

3. **Develop and follow module ownership boundaries**:
   - Check `.github/CODEOWNERS` for domain-specific responsibilities.
   - Respect service contracts in `packages/contracts`.

4. **Add or update tests and documentation**:
   - Run tests locally with `make test` and linter with `make lint`.

5. **Rebase against `dev` before pushing**:
   - `git fetch origin dev && git rebase origin/dev`

6. **Push your personal branch to GitHub**:
   - `git push -u origin feature/<your-name>/<task-description>`
   - Collaborator direct push to `main` or `dev` is strictly prohibited.

7. **Open a Pull Request targeting `dev`**:
   - Fill out the PR template (`.github/pull_request_template.md`).
   - Link the relevant ClickUp task or issue ID.
   - Base branch must be set to `dev` (never `main`).

8. **Review and Merge**:
   - Merge only after automated CI checks pass and required peer approvals are received.

---

## Important Rules

- **Never commit secrets**: No credentials, API keys, private manuscripts, or generated datasets.
- **Collaborators cannot push directly to `main` or `dev`**: Direct push to `main` is reserved for repository owners; collaborators must submit contributions through Pull Requests targeting `dev`.
- **Install the pre-push safety hook**: Run `make setup-hooks` to prevent accidental direct pushes.
