# Assessment readiness (local build)

This is a local verification record. It does not claim a public deployment.

| Requirement | Current evidence | Remaining check |
|---|---|---|
| M1 Auth/profile | Signup, login and test-token endpoints; per-user cart/order tests; dashboard edits city, address, diet, allergens and budget | Manual browser form pass |
| M2 Commerce | Seeded 120 restaurants/3,000 dishes; filter, ETA, closed-restaurant, cart, preview, lifecycle and cancellation tests; live API order/bill/cancel flow | Manual order tracking through all simulator stages |
| M3 MCP | Eight typed Streamable HTTP tools at `/mcp`; bearer auth; real Python MCP client smoke passed | Connect external MCP client to public HTTPS deployment |
| M4 Genie | MCP tool loop, multi-turn history, clarification prompt and code-managed confirmation; live backup-model chat call succeeded after primary 429 | Manual multi-turn and language pass with available quota |
| M5 Guardrails | Backend cart/preview/place validation, budget approval, closed-restaurant rules, catalogue-description stripping, profile-change invalidation; tests | Hidden evaluation tasks |
| M6 Evals | Reproducible 25-intent script and recorded 25/25 deterministic result in README/`docs/eval-results.json` | Rerun after deployment; subjective suitability needs human review |
| G1 Streaming | Genie SSE replies and visible tool trace | Manual long-reply visual check |
| G2 Preference memory | Past-order usual endpoint, storefront card and Genie context | Manual repeat-order check |
| G3 Tracking in chat | Authenticated order SSE stream pushes stage changes into chat; polling fallback remains | Wait through simulator stages in browser |
| Bonus | Voice draft UI, Hinglish prompt, group links, time/weather picks; simulated speech reaches editable chat draft | Physical microphone check and more language samples |

The 25-intent result predates the latest dashboard work. It was not rerun here to preserve the user's model quota. The local production web build, 14 backend tests, MCP smoke client and one live API order path were run after the latest changes. A headless Chrome UI smoke covers profile, bill, microphone button, group invite/guest contribution/refresh/cart, and mobile overflow. Physical speech input and the complete timed delivery lifecycle still need manual observation.

## One-minute live walkthrough

1. Open the storefront, sign up or Explore, then change delivery city using the header selector. Open the avatar to edit address, diet, allergens and budget.
2. Filter restaurants by cuisine, price, rating and ETA. Add a safe dish; review and confirm the order.
3. Open **Track order & view bill**. The receipt lists quantities, item prices, total and simulator stage. Cancel while PLACED or ACCEPTED if demonstrating cancellation.
4. Use a short Genie prompt. If the primary model is limited, the 20b model is tried once. If both are limited, demonstrate manual ordering and explain the provider rate limit.
5. Use two browsers for group links: owner creates, guest signs in and adds, owner refreshes choices and moves them into their cart, then reviews and confirms.

The group **Refresh choices** button only fetches newer guest contributions. Order tracking is a separate automatic poll in the receipt panel.
