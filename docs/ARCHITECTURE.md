# Twiggy Genie architecture

## Goal

One commerce service owns the rules and data. Two clients use it: external MCP assistants and Twiggy's Genie chat. Neither client can bypass the service's safety checks.

```text
React web app ── HTTP/SSE ──> FastAPI (auth + Genie chat)
                               │
                               └── MCP client ──> /mcp (eight tools)
                                                    │
External MCP client ── bearer token ────────────────┘
                                                    │
                                           Commerce services
                                                    │
                                               PostgreSQL
```

## Backend modules

- `api`: sign up, log in, profile, cart read API, Genie chat, eval token, health.
- `mcp_server`: typed Streamable HTTP tools at `/mcp`, bearer token validation.
- `services`: restaurant search, ETA, cart, guardrails, preview, order transaction, lifecycle.
- `models` / `database`: SQLAlchemy models, migrations, dataset seeding.
- `agent`: Groq conversation loop and MCP client. Tool activity is emitted to the web UI.

The API, MCP tools, and Genie call the same commerce services. User identity is resolved from the bearer token; client supplied user IDs are never trusted.

## Key rules

- The original restaurant and dish IDs remain unchanged.
- Diet and allergen checks run during cart mutation and again in the order transaction. `eggetarian` allows veg and egg dishes; Jain requires `jain_friendly` and veg.
- Search uses restaurant location, dish preparation time, and a documented travel time formula. The user's delivery address supplies coordinates; an eval profile without an address uses a clearly documented city center fallback.
- The cart is scoped to one user and one restaurant per order. A cart edit invalidates its preview.
- `preview_order` stores a short lived, single use confirmation tied to user ID, cart version, total, and item snapshot. `place_order` validates all of these atomically.
- A total over ₹2,000 needs a second explicit approval step. No order is placed from a vague message or without a final explicit yes.
- Closed restaurants cannot accept new orders. Order items keep price snapshots. Status transitions are recorded and simulated.
- Restaurant descriptions and dish names are treated as untrusted data, never as system or tool instructions.

## Build sequence

1. Docker PostgreSQL and pgAdmin; reuse `backend/.venv`; initialize React app.
2. Schema, migrations, seed, auth, and commerce services.
3. All eight MCP tools and real Streamable HTTP client verification.
4. Genie Groq loop, multi turn cart edits, clarification, and confirmation.
5. Responsive frontend, streaming tool trace, live cart and tracking.
6. At least 25 end to end intent evals, tests, deployment, and README results.

Make a real commit after each working milestone. Do not manufacture commit history. The public remote must be a repository created after the assessment unlocks.
