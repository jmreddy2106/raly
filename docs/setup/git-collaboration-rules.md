# Git Collaboration & Branching Setup Rules

This document outlines the branching model, rules, and daily workflow for the Raly repository. All contributors and maintainers are required to follow these guidelines to ensure code quality, branch safety, and seamless team collaboration.

---

## 1. Branch Strategy & Architecture

The repository maintains two persistent central branches alongside contributor personal/feature branches:

```mermaid
flowchart TD
    subgraph Central["Protected Central Branches"]
        main["main (Production / Stable Releases)"]
        dev["dev (Active Integration / Development)"]
    end

    subgraph FeatureBranches["Contributor Personal / Feature Branches"]
        branchA["feature/alex/pdf-extractor"]
        branchB["bugfix/priya/auth-header"]
    end

    owner["Repository Owner"] -->|"Direct push permitted"| main
    main -->|Branched from| dev
    dev -->|Collaborators pull & branch from| branchA
    dev -->|Collaborators pull & branch from| branchB

    branchA -->|"Push & Open PR (dev only)"| dev
    branchB -->|"Push & Open PR (dev only)"| dev

    dev -->|"Release PR (or Owner sync)"| main
```

### Branch Definitions

| Branch | Purpose | Permissions & Access | Direct Push Allowed? |
| :--- | :--- | :--- | :--- |
| **`main`** | Production releases and stable releases only. Code here must always be deployable and thoroughly tested. | Restricted to repository owner / release managers. | **YES (Repository Owner Only)**<br>❌ Collaborators: Strictly prohibited |
| **`dev`** | Integration branch. All active development, tested features, and bug fixes converge here. Base branch for all PRs. | Collaborators pull from here. Changes land via approved Pull Requests. | **NO (PR Only)**<br>Direct push prohibited |
| **`feature/*`**, **`bugfix/*`**, etc. | Contributor working branches. Each developer creates their own branch off `dev`. | Owned by the respective contributor. Pushed to remote to raise a PR. | **YES** (by branch owner) |

---

## 2. Core Collaboration Rules (Non-Negotiable)

1. **Pull Only from `dev`**:
   - Every collaborator must start their work from the latest `dev` branch.
   - Do **NOT** branch off `main` for standard feature or bugfix development.

2. **Branch Push Rules (`main` vs `dev`)**:
   - **`main` Branch**: **Repository Owner ONLY** is authorized to push directly to `main` (e.g. for release publishing, tagging, hotfixes, or configuration). Collaborators cannot push directly to `main`.
   - **`dev` Branch**: Direct pushes to `dev` are prohibited for collaborators. All code must enter `dev` through a GitHub Pull Request (PR) after passing peer review and automated CI checks.

3. **Every User Works on Their Own Branch**:
   - Before writing or committing code, create your own dedicated branch off `dev`.
   - Never commit changes directly onto your local `dev` branch.

4. **Push to Personal Branch and Target `dev` in PRs**:
   - Push your working branch to GitHub (`git push -u origin <your-branch-name>`).
   - Create a Pull Request with the base branch set to **`dev`** (never target `main` directly for feature work).

5. **Code Review & Automated CI Required**:
   - Every PR targeting `dev` requires at least one approving review and passing CI tests before merging.
   - Keep pull requests small, focused, and linked to relevant tasks or issue tickets.

6. **Promotions to `main`**:
   - Production releases are merged from `dev` into `main` via a Release PR or synced by the repository owner.

---

## 3. Branch Naming Conventions

Branches must clearly indicate their intent and the author's handle:

```
<type>/<contributor-name>/<short-description>
```

### Allowed Types

- `feature/` : New capabilities or features (e.g., `feature/alex/pdf-extractor`)
- `bugfix/` : Bug fixes or defect patches (e.g., `bugfix/priya/token-expiry`)
- `hotfix/` : Urgent fixes for critical issues (e.g., `hotfix/sam/db-connection-leak`)
- `chore/` : Build, dependencies, tooling, or refactoring (e.g., `chore/alex/docker-update`)
- `docs/` : Documentation-only changes (e.g., `docs/priya/api-spec`)
- `test/` : Adding or updating test suites (e.g., `test/sam/search-service-tests`)

### Examples
- `feature/djmr/metadata-extraction`
- `bugfix/alex/cors-headers`
- `docs/priya/setup-guide`

---

## 4. Step-by-Step Collaborator Daily Workflow

Follow these exact commands during your day-to-day development.

### Step 1: Initial Setup (First Time Only)

Clone the repository and track the `dev` branch:

```bash
# Clone the repository
git clone https://github.com/jmreddy2106/raly.git
cd raly

# Fetch all remote branches
git fetch --all

# Switch to the dev branch
git checkout dev

# Install pre-push safety hook
make setup-hooks
```

---

### Step 2: Start a New Task (Pull Latest `dev` & Create Branch)

Always pull the freshest code from `dev` before starting new work:

```bash
# Switch to dev and pull latest changes
git checkout dev
git pull origin dev

# Create and switch to your own dedicated branch
git checkout -b feature/<your-name>/<feature-description>
```

*Example:*
```bash
git checkout -b feature/alex/ingestion-service-cli
```

---

### Step 3: Develop, Test, and Commit

Make your changes locally, write or update unit tests, and commit with meaningful messages:

```bash
# Stage files
git add <files>

# Commit using descriptive conventional commit messages
git commit -m "feat(ingestion): parse author and citation metadata"
```

---

### Step 4: Sync with Latest `dev` Before Pushing

Before pushing your branch, ensure your code incorporates the latest changes merged into `dev`:

```bash
# Fetch latest dev changes
git fetch origin dev

# Rebase your branch onto latest dev (cleanest history)
git rebase origin/dev

# If there are conflicts, resolve them, then:
# git add <resolved-files>
# git rebase --continue
```

---

### Step 5: Push Your Personal Branch to Remote

Push your branch to GitHub. **Never attempt to push to `dev` directly.**

```bash
# Push your branch (sets upstream tracking on first push)
git push -u origin feature/<your-name>/<feature-description>
```

---

### Step 6: Open a Pull Request (PR) on GitHub

1. Navigate to the repository on GitHub: `https://github.com/jmreddy2106/raly`
2. You will see a banner prompting: **"Compare & pull request"**. Click it.
3. **Verify the Base Branch**:
   - **Base branch**: `dev` *(CRITICAL: ensure this is set to `dev`, NOT `main`)*
   - **Compare branch**: `feature/<your-name>/<feature-description>`
4. Fill out the PR template:
   - Provide a concise summary of changes.
   - Link the relevant ClickUp task or issue ID.
   - Confirm testing checklist.
5. Submit the Pull Request and notify your team for review.

---

### Step 7: Review, Approval & Merge

1. Automated CI workflows will run against your PR.
2. A reviewer will inspect the code and approve or request adjustments.
3. If changes are requested:
   ```bash
   # Make adjustments on your branch, commit, and push
   git add <modified-files>
   git commit -m "refactor: apply reviewer suggestions"
   git push origin feature/<your-name>/<feature-description>
   ```
4. Once approved and CI passes, merge into `dev` using **Squash and Merge** (or Rebase and Merge per repository policy).

---

### Step 8: Post-Merge Local Cleanup

After your PR is merged, switch back to `dev` and delete your local branch:

```bash
# Return to dev and pull the updated code
git checkout dev
git pull origin dev

# Delete the local feature branch
git branch -d feature/<your-name>/<feature-description>

# Prune remote branch references
git fetch --prune origin
```

---

## 5. Repository Administrator Setup (GitHub Settings)

To enforce these rules technically on GitHub and prevent accidental mistakes, repository owners/admins should apply the following configurations in **GitHub Repository Settings**:

### A. Set Default Branch to `dev`

1. Go to **Settings** > **General** (or **Branches**).
2. Under **Default branch**, click the switch icon.
3. Select **`dev`** as the default branch and click **Update**.
   > *Why?* This ensures that when contributors clone, view code, or open PRs, GitHub defaults to `dev` instead of `main`.

---

### B. Configure Branch Protection Rule for `main` (Allow Owner Push, Restrict Collaborators)

To allow the repository owner to push directly to `main` while requiring PRs for everyone else:

#### Option 1: Classic Branch Protection Rule
1. Go to **Settings** > **Branches** > **Add branch protection rule**.
2. Set **Branch name pattern**: `main`.
3. Check **Require a pull request before merging**.
4. Check **Require status checks to pass before merging** (`backend`).
5. **IMPORTANT (Allow Owner Push)**:
   - **Do NOT** check *"Do not allow bypassing the above settings"* (leaving this unchecked allows repository administrators/owners to push directly to `main`).
   - Alternatively, check **"Restrict who can push to matching branches"** and add ONLY the repository owner (`jmreddy2106`).
6. Click **Save changes**.

#### Option 2: Modern GitHub Rulesets (Recommended)
1. Go to **Settings** > **Rules** > **Rulesets** > **New branch ruleset**.
2. Name: `Protect Main`. Enforcement status: **Active**.
3. Target branches: Include **`main`**.
4. Under **Bypass list**, click **Add bypass** > Select **Repository admin** (or `jmreddy2106`) with status **Always allow**.
5. Under **Rules**:
   - Check **Restrict updates** (or **Require a pull request before merging** for all non-bypass contributors).
   - Check **Block force pushes** and **Block deletions**.
6. Save ruleset.

---

### C. Configure Branch Protection Rule for `dev` (Enforce PRs for All)

1. Go to **Settings** > **Branches** > **Add branch protection rule** (or **Rulesets**).
2. Set **Branch name pattern**: `dev`.
3. Check the following options:
   - [x] **Require a pull request before merging** (Require at least 1 approval)
   - [x] **Require status checks to pass before merging** (`backend`)
   - [x] **Require conversation resolution before merging**
   - [x] **Do not allow bypassing the above settings**
   - [x] **Block force pushes** (`git push --force`)
   - [x] **Block branch deletions**
4. Click **Create** / **Save changes**.

---

## 6. Client-Side Safety Guard (Local Pre-Push Hook)

To help collaborators avoid accidentally typing `git push origin dev` or `git push origin main` locally, install the repository pre-push hook:

```bash
# Run the setup script to install the hook locally
make setup-hooks
# or manually copy:
# cp scripts/hooks/pre-push .git/hooks/pre-push && chmod +x .git/hooks/pre-push
```

### How the Hook Operates:
- **Repository Owner (`jmreddy2106`)**:
  - Pushing to `main` is **authorized** and passes through automatically:
    `[PRE-PUSH INFO] Direct push to 'main' authorized for repository owner (jmreddy2106).`
- **Collaborators**:
  - Pushing to `main` is **blocked**:
    `[PRE-PUSH ERROR] Direct push to 'main' is restricted to the repository owner!`
  - Pushing to `dev` is **blocked** (all code must be submitted via PR):
    `[PRE-PUSH ERROR] Direct push to 'dev' is prohibited for all contributors!`
  - Pushing personal branches (`feature/*`, `bugfix/*`, etc.) is **allowed**.

---

## 7. Quick Reference: Do's and Don'ts

| Action | Allowed? | Proper Approach |
| :--- | :---: | :--- |
| Pulling code from `dev` | **YES** | `git checkout dev && git pull origin dev` |
| Pulling code from `main` | **NO** | Collaborators work from `dev` only. |
| Creating branch from `dev` | **YES** | `git checkout -b feature/<name>/<desc>` |
| Direct commit on `dev` | **NO** | Switch to your personal branch first. |
| Direct `git push origin dev` | **NO** | Blocked for all. Push personal branch and open PR targeting `dev`. |
| Direct `git push origin main` (Repository Owner) | **YES** | Owner authorized for releases and direct maintenance. |
| Direct `git push origin main` (Collaborators) | **NO** | Blocked. Collaborators submit PRs to `dev` only. |
| Pushing personal branch | **YES** | `git push -u origin feature/<name>/<desc>` |
| Pull Request targeting `dev` | **YES** | Required for all collaborator contributions. |
| Pull Request targeting `main` | **NO** | Collaborators target `dev`. Releases to `main` are managed by owner. |

