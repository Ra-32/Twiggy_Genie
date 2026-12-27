# Project guide (short version)

## Folders and important files

| Path | What it does |
| --- | --- |
| `data/raw/twiggy_genie_v1/` | Original restaurants, dishes and 40 evaluation requests. Keep dataset IDs. |
| `backend/app/main.py` | FastAPI routes for auth, catalogue, cart, orders, chat and `/mcp`. |
| `backend/app/models.py` | PostgreSQL table definitions (users, food, carts, confirmations and orders). |
| `backend/app/services.py` | Commerce rules, ETA, cart changes, confirmation and order status. |
| `backend/app/mcp_server.py` | Eight tools exposed to external MCP clients. |
| `backend/app/agent.py` | Groq conversation loop. It calls tools through an authenticated MCP client. |
| `backend/migrations/` | Versioned database structure changes. |
| `backend/scripts/seed.py` | Idempotently imports the 120 restaurants and 3,000 dishes. |
| `backend/scripts/evaluate.py` | Runs sample intents and writes honest results to `docs/eval-results.json`. |
| `frontend/src/App.tsx` | React pages, restaurant search, menu, chat, cart and checkout UI. |
| `frontend/src/styles.css` | Responsive layout and visual styling for desktop, tablet and phone. |
| `docker-compose.yml` | Starts local PostgreSQL, pgAdmin, API and built web app together. |
| `.env` | Local secrets and database passwords. Git ignores this file; never share it. |

## How the pieces connect

1. The browser sends an HTTP request to FastAPI with a bearer token.
2. FastAPI resolves the token to one user and reads or updates that user's records in PostgreSQL.
3. The shared commerce service checks diet, allergens, budget, ETA, restaurant availability and confirmation.
4. Genie sends the user request to Groq. Groq can return a normal answer or a structured request to call a named tool.
5. Genie executes that requested tool through `/mcp` with the same user's bearer token, returns the result to Groq, and streams readable activity to the browser.
6. The backend issues a confirmation only after preview. Placement checks that the user, expiry and cart snapshot still match.

The model suggests which action to take. The backend controls whether that action is allowed.

## Local commands (PowerShell)

### Recommended: all services in Docker

```powershell
docker compose up -d --build
docker compose ps
```

- Web app: <http://127.0.0.1:8080>
- API health: <http://127.0.0.1:8000/api/health>
- API docs: <http://127.0.0.1:8000/docs>
- MCP endpoint: <http://127.0.0.1:8000/mcp>
- pgAdmin: <http://127.0.0.1:5050>

### Run backend and frontend on the host for development

Terminal 1:

```powershell
docker compose up -d postgres pgadmin
& 'backend/.venv/Scripts/alembic.exe' -c backend/alembic.ini upgrade head
& 'backend/.venv/Scripts/python.exe' backend/scripts/seed.py
& 'backend/.venv/Scripts/uvicorn.exe' app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Terminal 2:

```powershell
npm run dev --prefix frontend
```

Web app at port 5173. Stop each foreground dev process with Ctrl+C.

### Tests and evaluations

```powershell
$env:PYTHONPATH='backend'
& 'backend/.venv/Scripts/pytest.exe' -q -p no:cacheprovider backend/tests/test_commerce.py
& 'backend/.venv/Scripts/python.exe' backend/scripts/smoke_mcp.py
& 'backend/.venv/Scripts/python.exe' backend/scripts/evaluate.py --count 25
npm run build --prefix frontend
```

Groq quota can rate-limit the evaluation. Results must come from the actual run; do not invent success or cost figures.

## External MCP assistants

The current local MCP URL is `http://127.0.0.1:8000/mcp`. Claude Desktop or another computer cannot reach that URL over the public internet. Deploy the API with HTTPS first; then give Claude `https://<your-render-service>/mcp` and a test user's bearer token. In Claude Desktop, add an HTTP MCP server using that URL and token in its connector settings. Keep the token private. For public assessment tests, use the deployed HTTPS endpoint and document how the evaluator gets a fresh token from `/api/eval/token`.

## Sharing through Docker Hub

Images are packaged locally by `docker compose build`. To publish later, create your own Docker Hub repository names and run:

```powershell
docker login
docker build -f backend/Dockerfile -t <dockerhub-user>/twiggy-genie-api:latest .
docker build -f frontend/Dockerfile --build-arg VITE_API_URL=https://<backend-host> -t <dockerhub-user>/twiggy-genie-web:latest .
docker push <dockerhub-user>/twiggy-genie-api:latest
docker push <dockerhub-user>/twiggy-genie-web:latest
```

Do not put `.env`, API keys, database passwords, or bearer tokens in an image. Share the compose file and images after reviewing them. Each collaborator should use their own local secrets. MCP tokens grant account access and should be rotated or revoked if exposed.

## System design topics to learn

- **Separation of concerns:** routes handle HTTP; services implement rules; models describe stored data; React renders UI.
- **Single source of truth:** both Genie and MCP call the same commerce services.
- **Authentication and isolation:** bearer token maps to one user; all cart and order queries include that user.
- **Transactions:** order creation and confirmation use database transactions/locks to avoid partial placement or reusing an ID.
- **Idempotent seeding:** rerunning the seed script does not duplicate data.
- **Stateless API scaling:** API replicas can share PostgreSQL. Do not keep carts or confirmation state only in server memory.
- **External dependency limits:** Groq can fail or rate-limit; commerce APIs still work without the model.
- **Deployment boundaries:** Vercel hosts static React, Render hosts FastAPI/MCP, Neon hosts managed PostgreSQL. Docker images make API and web environments repeatable.

## Current design limits to discuss honestly

- Dataset ETA uses city center when an eval profile has no delivery coordinates.
- Order simulation is a local development timer; production should use a durable worker/queue.
- No multi-restaurant checkout, live group-order link, speech transcription, or weather feed is implemented yet.
- The existing interface uses responsive CSS breakpoints; manually inspect phone widths after restart.

## Implemented distinctive feature

“A little right now” is the time-of-day recommendation strip near the top of the storefront. It uses India local time to choose breakfast/lunch/snack/dinner-style dishes from the supplied dataset, then applies the same city, diet, allergen and budget checks as search. It needs no weather API or added secret.
