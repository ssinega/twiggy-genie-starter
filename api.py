"""REST Commerce API. Same rules as the MCP tools: both call store.py."""
from starlette.responses import JSONResponse
import store

def register(mcp):
    def route(path, methods, fn):
        async def handler(request):
            token = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
            user = store.user_for(token)
            if not user:
                return JSONResponse({"error": "unauthorized"}, status_code=401)
            try:
                body = await request.json() if request.method == "POST" else {}
                return JSONResponse(fn(user, request, body))
            except (ValueError, KeyError, TypeError, AttributeError) as e:
                return JSONResponse({"error": str(e)}, status_code=400)
        mcp.custom_route(path, methods=methods)(handler)

    def search(user, request, _):
        p = request.query_params
        if p.get("veg") == "true" and user["diet"] in ("nonveg", "eggetarian"):
            user = {**user, "diet": "veg"}
        num = lambda k, cast: cast(p[k]) if p.get(k) else None
        return store.search(user, p.get("cuisine"), num("max_price", float),
                            num("min_rating", float) or 0, num("max_eta", int))

    route("/api/restaurants", ["GET"], search)
    route("/api/restaurants/{rid}/menu", ["GET"],
          lambda u, r, b: store.safe_dishes(u, r.path_params["rid"]))
    route("/api/cart", ["GET", "POST"],
          lambda u, r, b: store.add(u, b["dish_id"], int(b.get("quantity", 1)))
          if r.method == "POST" else store.view(u))
    route("/api/orders/preview", ["POST"], lambda u, r, b: store.preview(u))
    route("/api/orders", ["POST"],
          lambda u, r, b: store.place(u, b["confirmation_id"], b.get("ack_high_value") is True))
    route("/api/orders/{oid}", ["GET"], lambda u, r, b: store.track(u, r.path_params["oid"]))
    route("/api/orders/{oid}/cancel", ["POST"], lambda u, r, b: store.cancel(u, r.path_params["oid"]))
