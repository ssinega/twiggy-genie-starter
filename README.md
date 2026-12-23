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
