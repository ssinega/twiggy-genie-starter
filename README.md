# Twiggy Genie

## Setup
    pip install -r requirements.txt
    # the dataset is already in ./data
    python server.py

## Test token
    curl -X POST localhost:8000/api/eval/token -H "content-type: application/json" \
      -d '{"diet":"veg","allergens":["peanut"],"city":"<city from dataset>","budget":500}'

MCP endpoint: `/mcp`, header `Authorization: Bearer <token>`.

## Status
Done (untested): 8 MCP tools, eval token, guardrails, confirmation flow.
Pending: signup/login, database, REST commerce API, Genie web app, evals, deployment.

## AI usage log
- 23 Dec: Claude generated the first backend and MCP scaffold.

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
