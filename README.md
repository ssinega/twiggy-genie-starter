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
Done: auth and profile, commerce API, 8 MCP tools, Genie with visible tool calls and cart panel, guardrails, evals.
Not done: streaming replies, preference memory, live tracking push, bonus features.

## AI usage log
- 23 Dec: Claude generated the MCP server, store, guardrails, test client, database and auth. I ran and deployed them.
- 24 Dec: Claude generated Genie, the eval script, the REST API and the docs. I deployed them and ran the evals.

## Eval results
Run with `python eval.py` against https://twiggy-genie-starter.onrender.com, 30 of the sample intents.

| Metric | Value |
|---|---|
| Task success | 27/30 (90%) |
| Constraint violations | 0 |
| Average tool calls | 6.9 |
| Average latency per intent | 15.9 s |
| Cost at paid list price | $0.1646 total, $0.00549 per intent |

Failed intents: 9, 15, 29. Failed attempts from rate limits or server errors were retried and are not counted.
Known issue: an intermittent "TaskGroup" error in chat, seen twice on intent 30 before it passed.
