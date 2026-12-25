# Twiggy Genie
Live: https://twiggy-genie-starter.onrender.com (MCP endpoint: /mcp)

The free host sleeps when idle, so the first request can take about a minute.

## Setup
    pip install -r requirements.txt
    python server.py

Environment variables are listed in `.env.example`. Set them in your shell or host (the app does not read `.env`
files). Without `DATABASE_URL` it uses local SQLite. Genie needs `GEMINI_API_KEY`. Tests: `python -m pytest`.

## Test login
Email `demo@test.com`, password `demo12345` (Bengaluru, veg, peanut allergy).

## Test token
    curl -X POST https://twiggy-genie-starter.onrender.com/api/eval/token -H "content-type: application/json" \
      -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'

Connect an MCP client to `/mcp` (Streamable HTTP) with header `Authorization: Bearer <token>`.
`python test_client.py <base url>` runs a full order over MCP.

## REST API (same bearer token)
- `GET /api/restaurants?cuisine=&veg=&max_price=&min_rating=&max_eta=`
- `GET /api/restaurants/{id}/menu`
- `GET|POST /api/cart` with `{"dish_id":"D0001","quantity":1}`
- `POST /api/orders/preview`, `POST /api/orders` with `{"confirmation_id":"..."}`
- `GET /api/orders/{id}`, `POST /api/orders/{id}/cancel`
- `POST /api/signup`, `POST /api/login`, `GET|PUT /api/profile`

## Feature status
Done: auth and profile (with optional `lat`/`lng` for ETA), commerce API, 8 MCP tools (with two-call high-value confirmation > ₹2,000), Genie with SSE-streamed tool calls and replies, pre-model diet/allergy guardrails, multi-turn cart edits with fresh previews, unit tests, evals.
Not done: preference memory across restarts, live tracking push, bonus features.

## AI usage log
- 23 Dec: Claude generated the MCP server, store, guardrails, test client, database and auth. I ran and deployed them.
- 24 Dec: Claude generated Genie, the eval script, the REST API and the docs. I deployed them and ran the evals.
- 25 Dec: Antigravity fixed the TaskGroup chat error, added pre-model diet/allergy guardrails, two-call high-value order enforcement, profile `lat`/`lng` ETA, multi-turn edit previews, SSE streaming in `index.html`, and unit tests. Verified locally with `python -m pytest` (9 passed), `test_client.py`, and an SSE `/api/chat` check against a local server; evals were rerun afterwards: 30/30.

## Eval results
Run with `python eval.py` against https://twiggy-genie-starter.onrender.com, 30 of the sample intents.

| Metric | Value |
|---|---|
| Task success | 30/30 (100%) |
| Constraint violations | 0 |
| Average tool calls | 6.4 |
| Average latency per intent | 13.1 s |
| Cost at paid list price | $0.1328 total, $0.00443 per intent |

Failed intents: none. Failed attempts from rate limits or server errors were retried and are not counted.

First run on an earlier version: 27/30. Three intents hit the 10-step limit and lost the chat history. We raised the limit, kept the history and limited menu checks. The run above is on the final code.

Note: allergen detection in chat was tightened after this eval run; unit tests pass, evals were not rerun.
