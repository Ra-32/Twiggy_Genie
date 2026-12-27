# Twiggy Genie

Food discovery and ordering through a web chat or any MCP client. The same FastAPI commerce services enforce the rules for both paths.

## Current status

- 120 restaurants and 3,000 dishes seeded with original IDs.
- Auth, profiles, carts, order preview, confirmation, cancellation and status simulation work locally.
- Eight typed Streamable HTTP MCP tools are live at `/mcp`.
- React storefront has search, menus, live cart, chat trace, and confirmation UI.
- Genie chat requires a Groq key to produce AI replies. API and MCP work without one.
- Local verification: **8 backend integration tests passed**, frontend production build passed, and a real MCP client discovered all eight tools and rejected an invalid confirmation.
- Dataset evaluation: **25/25 passed (100%)**, zero detected violations; average 1.6 tool calls and 21.69 seconds. Groq rate limits affected latency. Token counts are in `docs/eval-results.json`; dollar cost is unavailable because no verified model rate was recorded. Checks are deterministic and do not prove subjective food quality.
- Distinctive feature: “A little right now” uses India local time to recommend breakfast, lunch, snack or dinner dishes. Suggestions are filtered by the user's city, diet, allergens and budget.
- Docker packaging: API and web images build locally. They have not been pushed to Docker Hub.

## Local start (Windows PowerShell)

For a concise folder map, learning notes, Docker Hub steps and the MCP client setup, read [docs/PROJECT_GUIDE.md](docs/PROJECT_GUIDE.md).

From the repository root:

```powershell
docker compose up -d
& 'backend/.venv/Scripts/alembic.exe' -c backend/alembic.ini upgrade head
& 'backend/.venv/Scripts/python.exe' backend/scripts/seed.py
& 'backend/.venv/Scripts/uvicorn.exe' app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

To run all packaged services locally, build and start them with `docker compose up -d --build`. The packaged web app runs on port 8080; host development mode below uses port 5173.

Open a second terminal:

```powershell
npm install --prefix frontend
npm run dev --prefix frontend
```

Open the web app at <http://127.0.0.1:5173>. FastAPI docs are at <http://127.0.0.1:8000/docs>. Local pgAdmin is at <http://127.0.0.1:5050>; see [docs/LOCAL_SETUP.md](docs/LOCAL_SETUP.md) for its password and table-view steps.

The Python environment already exists at `backend/.venv`; do not recreate it. If dependencies are missing, install into that exact environment with `uv pip install --python backend/.venv/Scripts/python.exe -r backend/requirements.txt`. Do not commit `.env`; copy `.env.example` and fill local passwords if this is a fresh checkout.

## Test token and MCP

Create a fresh test user:

```powershell
$body = @{diet='veg'; allergens=@('peanut'); city='Bengaluru'; budget=500} | ConvertTo-Json
$token = (Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/api/eval/token' -ContentType 'application/json' -Body $body).token
$token
```

The response is `{ "token": "..." }`. Send `Authorization: Bearer <token>` to `http://127.0.0.1:8000/mcp` in a Streamable HTTP MCP client. Each token is scoped to one user's profile, cart and orders. A reproducible real-client check is:

```powershell
& 'backend/.venv/Scripts/python.exe' backend/scripts/smoke_mcp.py
```

The tools are `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, and `cancel_order`. `add_to_cart` sets an absolute dish quantity; zero removes it. `place_order` requires a valid, unexpired, unused confirmation ID from `preview_order`. A changed cart invalidates the ID. Above ₹2,000, preview asks for an additional approval before it issues an ID.

## Rules and data

- Vegetarian permits only `veg`; eggetarian permits `veg` and `egg`; Jain requires `veg` and `jain_friendly`; nonveg permits all types. All profiles exclude their allergens.
- Carts use one restaurant at a time. User budget is a hard cart and order limit. Closed restaurants cannot receive new orders.
- ETA is dish preparation time plus `ceil(5 + haversine_distance_km / 25 * 60)` minutes of travel. A delivery address with coordinates is used when provided; eval profiles without coordinates use the center of their city.
- Restaurant descriptions are untrusted catalogue text. Genie strips them before sending tool results to Groq. Backend rules are rechecked when an order is placed.
- Orders progress `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` on the 15-second simulator loop, with each stage reached after two elapsed minutes. Cancellation is allowed only during `PLACED` or `ACCEPTED`.

## Tests and evaluation

```powershell
$env:PYTHONPATH='backend'
& 'backend/.venv/Scripts/pytest.exe' -q -p no:cacheprovider backend/tests/test_commerce.py
& 'backend/.venv/Scripts/python.exe' backend/scripts/smoke_mcp.py
& 'backend/.venv/Scripts/python.exe' backend/scripts/evaluate.py --count 25
```

The evaluation script creates a fresh test token for every sample intent, sends it through Genie, checks the resulting cart and response against the dataset expectations, and writes `docs/eval-results.json`. It reports task success based on those explicit checks, constraint violations, average tool calls, average latency and token usage. It marks LLM cost unavailable until a verified rate for the configured Groq model is supplied. Subjective food suitability still needs human review.

## Deployment plan

- **Vercel:** `frontend/` as a Vite project; `VITE_API_URL=https://<backend-host>`.
- **Render Web Service:** repository root, build `pip install -r backend/requirements.txt`, start `alembic -c backend/alembic.ini upgrade head && python backend/scripts/seed.py && uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port $PORT`.
- **Neon PostgreSQL:** set `DATABASE_URL=postgresql+psycopg://...` in Render.
- **Render environment:** `GROQ_API_KEY`, `GROQ_MODEL`, `FRONTEND_ORIGIN=https://<vercel-host>`, `MCP_ALLOWED_HOSTS=<backend-host>`, and `MCP_ALLOWED_ORIGINS=https://<vercel-host>`. Genie uses the local service port for its own MCP client unless `TWIGGY_MCP_URL` is explicitly set.

Do not deploy pgAdmin. It is only for local database inspection. Public deployment is not complete until the GitHub remote, Groq key, Neon connection and hosting accounts are available.

## Walkthrough notes

The confirmation ID lives in the backend so a model cannot bypass user approval. Genie asks one clarifying question when a request lacks a usable item or preference; it uses MCP tools when enough detail is present. A backend test initially failed because a generic JSON column did not support the test's array containment query; the test now selects a matching dish from the dataset and verifies the actual cart guardrail. Another test issue came from starting the MCP session manager multiple times in one process; a shared test client now starts it once. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/PROGRESS.md](docs/PROGRESS.md).
