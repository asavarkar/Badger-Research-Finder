# 0001: Repo and tooling

Date: 2026-10-28
Status: Accepted

## Decision

- One repo for backend and frontend (a monorepo).
- Python code is one package named `brf`, under `backend/src/brf/`.
- uv manages Python and its libraries.
- npm manages the website's libraries.
- The website runs outside docker-compose for now; only the database and API run in Docker.

## Options considered

- **Monorepo vs two repos** (one for backend, one for frontend)
- **uv vs poetry vs pip + venv** for Python
- **npm vs pnpm** for the website
- **`brf` vs `badger_research_finder`** as the package name
- **Website inside vs outside docker-compose**

## Why

- **Monorepo:** most features change both the API and the screen that uses it. One repo means one pull request to review, one CI setup, one place for docs.
- **uv:** fast, one lockfile, and works the same on a laptop, in CI, and in Docker. Poetry is slower; pip + venv has no built-in lockfile.
- **npm:** comes with Node, so there's nothing extra to install anywhere. pnpm's speed and disk savings matter for big projects; this is one small app.
- **`brf`:** short to type in every import. The code is never published, so a name clash with another library isn't a real risk.
- **Website outside Docker:** on macOS, Docker makes the website slow to refresh after saving a file. Running it natively keeps refresh instant.

## Downsides we accept

- **Monorepo:** the repo holds two languages and two sets of tools; CI must run both.
- **uv:** newer than pip and poetry, so fewer tutorials and Stack Overflow answers.
- **npm:** slower installs and lets code accidentally import libraries it didn't list (pnpm would block that).
- **`brf`:** the name means nothing to someone new until they read the README.
- **Website outside Docker:** local dev needs two terminals, and it differs from the original plan in CLAUDE.md. Revisit by M6, when the end-to-end test needs the whole app running together.
