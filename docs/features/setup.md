# M0 Setup

## Goal

M0 is done when all of these pass on a fresh clone:

- [ ] `cp .env.example .env` then `docker compose up` starts Postgres and the API with no errors
- [ ] `curl localhost:8000/health` returns `{"status": "ok"}`
- [ ] `CREATE EXTENSION vector;` succeeds in the local database
- [ ] `cd frontend && npm run dev` shows a placeholder page with the "Not affiliated" disclaimer
- [ ] `uv run pytest` passes (one test for `/health`)
- [ ] Opening a PR runs CI, and CI goes red if lint, types, or tests fail

Out of scope for M0: Alembic migrations, database tables, R2, auth, Sentry, deployment.

## Repo Layout

One repo for backend and frontend (a monorepo).

```
badger-research-finder/
├── backend/
│   ├── pyproject.toml          # Python deps + ruff/mypy/pytest config
│   ├── uv.lock                 # exact pinned versions (committed)
│   ├── .python-version         # 3.12
│   ├── Dockerfile              # builds the API image
│   ├── src/
│   │   └── brf/                # the one Python package (import brf)
│   │       ├── __init__.py
│   │       ├── config.py       # reads env vars (pydantic-settings)
│   │       ├── api/
│   │       │   └── main.py     # FastAPI app, /health
│   │       ├── pipeline/       # crawl, parse, resolve, score (M1+)
│   │       ├── ranking/        # hybrid search, scoring (M3)
│   │       └── db/             # SQLAlchemy models, session (M2)
│   └── tests/
│       └── test_health.py
├── frontend/                   # Vite + React + TypeScript
│   ├── package.json
│   ├── package-lock.json
│   └── src/
├── .github/
│   └── workflows/
│       └── ci.yml
├── docker-compose.yml          # db + api for local dev
├── .env.example                # variable names, fake values (committed)
├── .nvmrc                      # Node version
├── docs/
│   ├── features/
│   └── decisions/
└── README.md
```

Why:
- Monorepo: one PR can change an API endpoint and the screen that uses it together. CI and docs live in one place.
- `src/` layout: tests import the installed package, not whatever files happen to be in the current folder. This catches packaging mistakes early.
- One package `brf` holding `api/` and `pipeline/`: they share models, config and embedding code (see check-question Q3).
- Tests live in `backend/tests/`, outside `src/`, so they never ship inside the Docker image.
- `pipeline/`, `ranking/`, `db/` are created when their milestone starts, not as empty folders now.

## Python Tooling

- **uv** manages Python 3.12, the virtualenv, and dependencies. It is fast, has one lockfile, and works the same locally, in CI, and in Docker.
- **pyproject.toml** holds dependencies *and* tool config, so one file replaces requirements.txt + setup.cfg + tool-specific files.
- M0 runtime deps: `fastapi`, `uvicorn` (the server that runs FastAPI), `pydantic-settings` (typed env-var loading).
- M0 dev deps: `ruff`, `mypy`, `pytest`, `httpx` (needed by FastAPI's test client).
- **ruff**: linter + formatter in one tool (replaces flake8, black, isort). Catches unused imports, likely bugs, inconsistent style.
- **mypy --strict**: checks type hints. Strict from day one, because adding strictness to an existing codebase means fixing hundreds of errors at once; with an empty codebase it costs nothing.
- **pytest**: test runner.

## Frontend Tooling

- **npm**, not pnpm. It ships with Node (no extra install in CI or Docker) and matches every tutorial. pnpm's speed and disk savings matter most with many packages or many projects; this is one app. Can switch later if needed.
- **Node 24 LTS**, pinned in `.nvmrc` so everyone uses the same version.
- Created from Vite's `react-ts` template. The template now ships **oxlint** instead of ESLint (a faster linter, like ruff for JavaScript); `npm run lint` runs it. `tsc` checks types, with `"strict": true` added to match strict mypy on the backend.
- M0 frontend is one placeholder page with the project name and the disclaimer. Real screens are M5.

## Local Database

- **Image: `pgvector/pgvector:pg16`.** Official Postgres 16 with pgvector already compiled in. Matches Neon in production (Postgres 16 + pgvector), so local behaves like prod.
- **Runs in docker-compose** as service `db`. No local Postgres install needed; everyone gets the same version.
- **Named volume `pgdata`** so data survives `docker compose down`. `docker compose down -v` wipes it for a clean start.
- **Healthcheck** with `pg_isready`; the `api` service waits until `db` is healthy before starting.
- **Port 5432** exposed to the host so tools (psql, a DB GUI) can connect. Bound to `127.0.0.1` only, so other devices on the same wifi can't reach the database.
- **Connection string** comes from `DATABASE_URL` in `.env`, read by `config.py`. Inside compose the host is `db`, not `localhost`.
- Local credentials are throwaway values (`brf` / `brf`), but still live only in `.env`, never in code.
- Settings are checked when the server starts, not on import, so tests that don't use a database don't need `DATABASE_URL`.

### Deviation from spec: frontend not in docker-compose (for now)

The spec says compose runs API, Postgres, and frontend. For M0, the frontend runs natively with `npm run dev` instead.
- Why: Vite's hot reload relies on file-change events, which are slow and unreliable through Docker on macOS. Natively, edits show instantly.
- Cost: one extra terminal. Revisit when we write the Playwright end-to-end test (M6), which may want the whole stack in compose.

## CI Skeleton

One workflow, `.github/workflows/ci.yml`, runs on every pull request and every push to `main`. Two jobs run in parallel:

**backend**: install uv → `uv sync --locked` → `ruff check` → `ruff format --check` → `mypy` → `pytest`

**frontend**: install Node from `.nvmrc` → `npm ci` → `npm run lint` → `npm run build`

- No separate `tsc --noEmit` step: the root `tsconfig.json` only points to other config files, so plain `tsc` checks zero files. `npm run build` runs `tsc -b`, which follows those pointers and checks everything.

- `uv sync --locked` and `npm ci` fail if the lockfile is out of date, so "works on my machine" dependency drift is caught.
- No database in CI yet: M0 has no DB tests. testcontainers arrives in M2.
- No deploy job yet: deploy is M7.

## Failure Cases

| What goes wrong | What happens / how we handle it |
|---|---|
| Port 5432 already used (Postgres installed on the Mac) | `docker compose up` fails with "port already allocated". Stop the local Postgres or map to `5433:5432`. |
| API starts before Postgres is ready | Prevented by the healthcheck + `depends_on: condition: service_healthy`. |
| `.env` missing or a variable missing | `config.py` (pydantic-settings) fails at startup with a message naming the missing variable, instead of failing later at a random line. |
| `DATABASE_URL` uses `localhost` inside compose | Connection refused, because inside a container `localhost` is that container. Use host `db`. |
| Someone adds a dependency without updating the lockfile | CI fails at `uv sync --locked` / `npm ci`. |
| Different Python/Node versions across machines | Pinned by `.python-version` and `.nvmrc`; CI reads the same files. |

## Resolved Questions

- **Package name:** `brf`. Short to type in every import; the code is never published, so a name clash with another library doesn't matter.
- **Frontend in docker-compose:** no, keep it outside for now so saving a file refreshes the site instantly. May revisit later (likely M6, when the end-to-end test needs the whole app running).
- **Decision record:** yes, written as `docs/decisions/0001-repo-and-tooling.md`.
