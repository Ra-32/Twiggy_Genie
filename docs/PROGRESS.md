# Twiggy Genie checkpoint

Saved December 26, 2026. Work paused at the user's request.

## Completed

- Dataset is present at `data/raw/twiggy_genie_v1/`: 120 restaurants, 3,000 dishes and 40 intents. IDs are preserved.
- Existing `backend/.venv` was reused. Python dependencies are listed in `backend/requirements.txt`.
- Docker Compose has PostgreSQL 16 and pgAdmin on local ports 5432 and 5050. The local `.env` is ignored by Git. pgAdmin's registered server is `Twiggy Genie local`.
- PostgreSQL was confirmed to contain 12 tables, including restaurants (120 rows) and dishes (3,000 rows).
- FastAPI API includes eval-token auth, signup/login, profile, restaurant search, menu, cart, preview, order, tracking and cancellation.
- The eight required typed MCP tools are served over authenticated Streamable HTTP at `/mcp`.
- Backend enforces diet, allergen, budget, requested price/ETA, closed restaurant, user isolation, confirmation expiry, single use, cart snapshot invalidation and high-value approval.
- React/Vite app includes restaurant discovery, menus, Genie chat UI with SSE tool trace, live cart and confirmation UI. It includes a generated 3D dosa hero asset.
- Eight backend integration tests passed. Frontend production build passed. Real MCP client smoke test discovered all eight tools and rejected an unsafe dish and invalid confirmation.
- Git commits: `56ad347` local setup, `aa076bc` commerce/MCP, `d66d231` frontend/docs.

## Pending

1. Backend and frontend processes were stopped for this pause. Database and pgAdmin were left as they were; Docker status could not be checked during checkpoint because Docker API access was denied.
2. Port 8000 was not listening at the user's last check. Start backend with the commands below.
3. Add a Groq key to the ignored `.env` at `GROQ_API_KEY=`. Do not put the key in Git or chat.
4. Run `backend/scripts/evaluate.py --count 25`, inspect actual failures, improve agent behavior, and record real results.
5. Verify UI flows in a browser and improve as requested.
6. Connect the user's new public GitHub repository (no Git remote currently configured), push the real commit history.
7. Deploy Vite frontend to Vercel, FastAPI plus MCP to Render, and PostgreSQL to Neon. Credentials and accounts are not yet available.
8. Recheck MCP host/origin settings and production database migrations/seed before go-live.

## Resume commands (PowerShell, repo root)

```powershell
docker compose up -d
& 'backend/.venv/Scripts/alembic.exe' -c backend/alembic.ini upgrade head
& 'backend/.venv/Scripts/python.exe' backend/scripts/seed.py
& 'backend/.venv/Scripts/uvicorn.exe' app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

In another terminal:

```powershell
npm run dev --prefix frontend
```

- Frontend: <http://127.0.0.1:5173>
- API health: <http://127.0.0.1:8000/api/health>
- MCP: <http://127.0.0.1:8000/mcp>
- pgAdmin: <http://127.0.0.1:5050>
- pgAdmin login and database password values are in `.env` (`PGADMIN_DEFAULT_EMAIL`, `PGADMIN_DEFAULT_PASSWORD`, `POSTGRES_PASSWORD`).

## Walkthrough notes

- Allergen/diet checks are in backend code at cart mutation and order placement; the LLM cannot override them.
- Preview creates a five-minute, single-use confirmation tied to user, cart version and contents.
- Cart changes invalidate the earlier preview; the backend compares current cart state to the saved snapshot.
- Closed restaurants are checked during add and order placement.
- Catalogue descriptions are removed before sending tool results to Groq; backend rules are authoritative. Avoid claiming there is a general-purpose injection detector.
- Learn the request path, Groq tool-call loop through MCP, confirmation snapshot, and one real bug/fix from commit/test history.

## December 27 continuation

- Groq key is configured locally. Docker PostgreSQL/pgAdmin restarted successfully; database still has 120 restaurants and 3,000 dishes.
- Completed 25-intent evaluation: 25/25 pass, zero detected constraint violations, average 1.6 tool calls, average 21.69s. Groq returned HTTP 429 rate limits on several requests. Token counts and per-intent output live in `docs/eval-results.json`; cost is unavailable. Evaluator checks are deterministic and cannot prove subjective food suitability.
- Limited Groq client retries and added small spacing between eval cases to reduce repeated request bursts.
- Added personalized time-of-day picks: India-time breakfast/lunch/snack/dinner suggestions filtered by user city, diet, allergens and budget.
- Added `docs/PROJECT_GUIDE.md`, API and frontend Dockerfiles, Nginx SPA config and `.dockerignore`.
- Vite production build passed. Both Docker images built locally. Containerized API, web app and pgAdmin returned HTTP 200; API seeded expected catalogue counts.
- Local packaged app URLs: web `http://127.0.0.1:8080`, API `http://127.0.0.1:8000`, MCP `http://127.0.0.1:8000/mcp`, pgAdmin `http://127.0.0.1:5050`.
- Not done: public GitHub push, Docker Hub push, remote HTTPS deployment, Claude Desktop connection to a public MCP endpoint, voice/ speech input, group ordering, weather suggestions, and manual viewport walkthrough. No remote is set.
- User asked not to push to GitHub. Keep all credentials private. Only source, dataset, Docker definitions and docs should be committed; `.env`, caches, logs and generated build/dependency folders must stay ignored.

## Bonus continuation

- Added a Hindi/Hinglish response instruction to the existing Groq agent. English, Hindi and Hinglish requests reached chat in the live container, but Groq returned HTTP 429 for each, so multilingual reply quality remains unverified.
- Added browser-native microphone input, language choice and optional spoken replies. Frontend production build passed; a physical microphone/browser check is still needed.
- Added shareable group orders, authenticated guest contributions, server-side diet/allergen checks for guest and owner, owner-only checkout into the normal cart, and a refresh button for combined items. Migration `0003` is applied locally. Integration test and live HTTP workflow passed.
- Added Open-Meteo weather suggestions with time-based fallback. Live API returned suggestions; the weather strip is included in the web build.
- After the bonus changes, backend tests passed 9/9 and the real MCP smoke client found all eight tools. Docker web and API images rebuilt, and the storefront returned HTTP 200. No remote push or deployment was done.

## Dashboard and fallback follow-up

- Added editable dashboard profile, city selector, address, food preference, allergens and budget. Backend clears cart after city/diet/allergen changes and invalidates old confirmations.
- Added price, rating, delivery ETA and veg filters to restaurant discovery.
- Moved microphone control into chat. The transcript stays in the editable input until the user presses Send; a listening pulse gives visible feedback.
- Added private order history, receipt with itemized bill, tracking stages and early cancellation control.
- Kept the existing primary Groq model and added `openai/gpt-oss-20b` as a single backup after HTTP 429. Rate-limited models cool down for five minutes; no provider name appears in the user-facing unavailable message. A live call saw primary 429 and backup 200.
- Production Docker web build passed, 13 backend tests passed, and a live HTTP flow passed filters, add, preview, place, bill, cancel and profile update. See `docs/ASSESSMENT_CHECKLIST.md` for unverified browser and deployment items.

- Added past-order usual suggestions, clickable weather dish picks, group invite copy guidance, and bearer-authenticated order SSE updates in chat. Backend tests now pass 14/14. Headless Chrome checked profile, bill, microphone control and mobile width; physical speech recognition and external MCP client on public HTTPS remain to be checked.
- Expanded the no-dependency Chrome smoke to create a group link, add a guest item, click Refresh choices, and move the item into the owner's cart. It passed on the local Docker build. Adjusted the bonus area into a clearer two-column panel on desktop that stacks on mobile.
- Fixed voice input visibility: the chat composer now fits in the desktop viewport, recognized words appear in a visible “Heard” line and editable input, and speech errors explain what failed. Chrome smoke injected a simulated recognition result and verified that it reaches the draft without auto-sending. A real microphone check still needs the user's device/browser.
