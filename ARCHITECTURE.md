# Architecture

```mermaid
flowchart LR
  B[Genie web page] -->|/api/chat| G[Genie agent]
  G --> L[Gemini]
  G -->|MCP, user token| M[MCP server /mcp]
  C[External MCP client] --> M
  M --> S[store.py + guardrails.py]
  R[REST Commerce API] --> S
  S --> D[(Neon Postgres)]
  S --> J[Dataset JSON in memory]
```

## Data model
users (profile) 1-n tokens, cart_items, confirmations, orders. Order items are stored as JSON on the order.
Restaurants and dishes are read-only and loaded from the dataset at start.

## Key decisions
- **Confirmation id in code:** tied to the user and a hash of the cart, expires in 5 minutes, single use.
- **Ask vs act:** the prompt tells the model to ask one question when a request is vague. Ordering is not left to
  the model: `place_order` is hidden from it, and code places the order only after a "yes" to a preview.
- **Guardrails:** allergen and diet checks run on add to cart and again on order. Chat can only tighten them.
- **Injection:** restaurant descriptions are never loaded.

## Trade-offs and limits
- ETA assumes the user is at the centre of their city and travels at 20 km/h.
- Order status is derived from elapsed time (one stage per minute) instead of a background worker.
- `is_open` decides closed restaurants; `open_hours` is not used.
- Chat history and pending confirmations for Genie are in memory and reset on restart.
- On `/mcp`, the second confirmation above ₹2,000 is a flag the client sets; only Genie enforces a second "yes".
- No rate limiting on login.
