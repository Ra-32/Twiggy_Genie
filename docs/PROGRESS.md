# Progress

## Phase 1: inspection and architecture

- Dataset present at `data/raw/twiggy_genie_v1/`: 120 restaurants, 3,000 dishes, 40 intents. CSV and JSON row counts agree.
- Python 3.13.7, uv 0.10.7, Node 24.14.0, npm 11.9.0, and Docker/Compose CLI are installed.
- Existing `backend/.venv/Scripts/python.exe` works. `pip` is absent in that environment; use `uv pip` with its explicit Python path.
- Docker initially needed elevated pipe access. Existing containers were inspected; none were running or using ports 5432/5050.
- Git repository has no commits and no remote.
- Architecture documented in `docs/ARCHITECTURE.md`.

## Phase 2: local database setup

- Added `docker-compose.yml` with PostgreSQL 16 and pgAdmin, bound to local ports 5432 and 5050.
- Added `pgadmin/servers.json` so the local database is listed in pgAdmin.
- Created an ignored local `.env` with unique passwords. `.env.example` documents the required variables.
- Both containers are running. PostgreSQL is healthy and accepted a `twiggy` database connection. The pgAdmin login page returned HTTP 200.
- Initial pgAdmin startup failed because the login address used a reserved `.local` domain; corrected it to `admin@twiggygenie.com`.

## Next

Implement schema, migrations, seed import, auth and commerce services without recreating the backend virtual environment. Then add MCP and the web app in small, tested milestones.
