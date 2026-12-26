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

Add a Groq key to the ignored `.env`, then run the 25-intent Genie evaluation and fix observed failures. Review the storefront in a browser, verify CORS with the eventual Vercel domain, then deploy after the public GitHub remote and hosting credentials are available.

## Backend and web milestones

- Added SQLAlchemy models and two Alembic migrations. Imported 120 restaurants and 3,000 dishes.
- Added signup, login, eval token, profile, search, menu, cart, preview, place, tracking and cancellation API routes.
- Added eight MCP tools with typed inputs and outputs. Verified from a real Streamable HTTP client.
- Added backend diet, allergen, budget, requested price/ETA, closed-restaurant, confirmation and user-isolation checks. Eight integration tests pass.
- Added a Groq MCP-client agent with server-controlled confirmation and an SSE tool trace. Without a Groq key, chat reports its configuration need clearly.
- Added a responsive React storefront and an original 3D food hero image. `npm run build --prefix frontend` passes.
- Started local frontend and backend at ports 5173 and 8000. pgAdmin is available at port 5050.
- Evaluation script is written. Results are pending a Groq key; no success rate is claimed.
