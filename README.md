# Twiggy Genie

Food discovery and ordering through a web chat or any MCP client. The same FastAPI commerce services enforce the rules for both paths.

## Current status

- 120 restaurants and 3,000 dishes seeded with original IDs.
- Auth, profiles, carts, order preview, confirmation, cancellation and status simulation work locally.
- Eight typed Streamable HTTP MCP tools are live at `/mcp`.
- React storefront has search, menus, live cart, chat trace, and confirmation UI.
- Genie uses Groq 20B by default and can fall back to Groq 120B or Gemini when configured. Set `GROQ_API_KEY` on the backend; API and MCP work without an AI key.
- Local verification: **25 backend tests passed**, frontend production build passed, and a real MCP client called all eight tools through search, safe cart, preview, placement, tracking and cancellation. It rejected an unsafe dish and an invalid confirmation. A streamed Genie chat request returned a reply after one MCP tool call with the Groq 20B model; a separate live chat test confirmed preview, explicit “yes”, placement and receipt delivery.
- Dataset evaluation: **25/25 passed (100%)**, zero detected violations; average 1.6 tool calls and 21.69 seconds. Groq rate limits affected latency. Token counts are in `docs/eval-results.json`; dollar cost is unavailable because no verified model rate was recorded. Checks are deterministic and do not prove subjective food quality.
- Distinctive feature: “A little right now” uses India local time to recommend breakfast, lunch, snack or dinner dishes. Suggestions are filtered by the user's city, diet, allergens and budget.
- Docker packaging: API and web images build locally. They have not been pushed to Docker Hub.

## Bonus workflows

1. **Hindi and Hinglish:** Type a request in English, Hindi, or Hinglish in Genie chat. The existing model receives the same MCP tools and is instructed to answer in the user's language. The backend still validates every dish. Live language quality needs more browser review; one English test received a Hindi reply from the backup model, so the instruction was tightened.
2. **Voice:** In the signed-in chat, select English/Hinglish or Hindi next to **Speak**, allow microphone access, and speak. The heard words appear below the voice controls and as an editable draft in the message box. Correct the draft, then press the orange **Send** arrow; voice never sends automatically. **Replies on** uses browser speech synthesis. The control reports permission, network, microphone and silence errors. A Chrome smoke test verifies a simulated recognition result reaches the draft, but a physical microphone still needs manual checking in a supported browser.
3. **Group orders:** Sign in, select an open restaurant under **Group order**, and create an invite link. Share `/?group=<code>`. Each guest signs in, chooses a safe dish, and clicks **Add**. The owner clicks **Refresh choices** to see everyone's items, then **Move group items to my cart**. Refresh only reloads contributions; it does not place or track an order. Normal preview and explicit confirmation are still required before placing the order. The server validates each signed-in guest's diet and allergens and also validates the owner's profile. Only the owner can move items to checkout. Shared lists update on refresh rather than in real time.
4. **Time and weather picks:** The storefront shows time-of-day suggestions after sign-in. The small weather strip calls `/api/recommendations/weather`, using Open-Meteo for the user's city. It picks safe dishes from the existing menu. If weather is unavailable, time-of-day picks remain usable. No weather key is required.

Group orders add `group_orders` and `group_items` via migration `0003`. On an existing database run `& 'backend/.venv/Scripts/alembic.exe' -c backend/alembic.ini upgrade head`, then rebuild the API and web containers with `docker compose up -d --build api web`.

**Render migration recovery:** Old `0001` used current metadata and could create later tables early. The migration now limits `0001` to its original commerce tables; `0002` and `0003` verify compatible existing tables before skipping creation. No table or row is deleted and no Alembic revision is stamped manually. An incompatible existing table stops deployment with a specific error for inspection. Run `backend/tests/test_migrations.py` to check fresh and legacy schemas without touching Neon.

## Dashboard and Genie controls

- Use the city selector in the header to switch among the six supported cities. Click the food preference pill or avatar to edit city, address, diet, allergens and default budget after login. City, diet or allergen changes clear the current cart for safety; all profile changes invalidate an earlier preview. A budget lower than the current cart total is rejected until the cart changes.
- Search supports cuisine, maximum dish price, minimum restaurant rating, maximum delivery ETA and vegetarian-only dishes. The backend applies those filters and the user's profile.
- After an order, click **Track order & view bill** in the cart area. The receipt shows line items, total and current simulator stage. Recent receipts also appear in the profile panel. The panel polls tracking every 10 seconds and offers cancellation while the order is PLACED or ACCEPTED.
- Genie answers “How many orders have I placed?” from the signed-in user's stored orders. Orders placed through Genie also appear in the cart's **Track order & view bill** control immediately. If the count is zero, check that you are signed in to the same account used for checkout.
- **Your usual** uses past non-cancelled orders to suggest a safe dish from an open restaurant in the current city. It needs no extra database table. The order-status SSE endpoint `/api/orders/{id}/events` pushes changes into the chat; the 10-second poll remains a fallback. Each stream requires the user's bearer token.
- Weather dish names are clickable and open their restaurant's menu. The group **Copy invite** button gives explicit sharing instructions; **Refresh choices** reloads guests' selections before checkout.
- `AI_PROVIDER` selects Groq or Gemini as the primary provider. Groq defaults to `openai/gpt-oss-20b`, with `openai/gpt-oss-120b` as its backup; Gemini defaults to `gemini-4-hydrogen`. When a provider is unavailable, Genie tries the other configured provider and gives a provider-neutral message if neither can respond. Rate-limited providers are temporarily skipped. Provider quotas remain account-specific.
- Local end-to-end API check passed search → cart → preview → order → bill → cancellation → profile update. A headless Chrome smoke test checks profile, bill, microphone control and mobile width with `node frontend/scripts/smoke_browser.mjs`; actual speech input still needs a microphone check. The 25-intent evaluation below was recorded before these dashboard changes and was not rerun to preserve model quota.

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
- **Render environment:** `AI_PROVIDER=groq`, `GROQ_API_KEY`, `GROQ_MODEL=openai/gpt-oss-20b`, `GROQ_FALLBACK_MODEL=openai/gpt-oss-120b`, `FRONTEND_ORIGIN=https://<vercel-host>`, `MCP_ALLOWED_HOSTS=<backend-host>`, and `MCP_ALLOWED_ORIGINS=https://<vercel-host>`. Optionally set `GEMINI_API_KEY` and `GEMINI_MODEL=gemini-4-hydrogen` for a second provider. Keep provider keys on the backend only. Genie uses the local service port for its own MCP client unless `TWIGGY_MCP_URL` is explicitly set.

Do not deploy pgAdmin. It is only for local database inspection. Public deployment is not complete until the GitHub remote, Groq key, Neon connection and hosting accounts are available.

## Walkthrough notes

The confirmation ID lives in the backend so a model cannot bypass user approval. Genie asks one clarifying question when a request lacks a usable item or preference; it uses MCP tools when enough detail is present. A backend test initially failed because a generic JSON column did not support the test's array containment query; the test now selects a matching dish from the dataset and verifies the actual cart guardrail. Another test issue came from starting the MCP session manager multiple times in one process; a shared test client now starts it once. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/PROGRESS.md](docs/PROGRESS.md).
