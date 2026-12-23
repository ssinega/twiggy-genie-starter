import asyncio, sys, httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"

async def main():
    profile = {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}
    token = httpx.post(f"{BASE}/api/eval/token", json=profile, timeout=60).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    async with streamablehttp_client(f"{BASE}/mcp", headers=headers) as (read, write, _):
        async with ClientSession(read, write) as s:
            await s.initialize()
            print("TOOLS:", [t.name for t in (await s.list_tools()).tools])

            async def call(name, **args):
                r = await s.call_tool(name, args)
                out = r.content[0].text if r.isError else r.structuredContent
                print(f"\n{name} -> {'ERROR ' if r.isError else ''}{str(out)[:200]}")
                return out

            shops = await call("search_restaurants")
            menu = await call("get_menu", restaurant_id=shops["result"][0]["id"])
            dish = min(menu["result"], key=lambda d: d["price"])
            await call("add_to_cart", dish_id=dish["id"], quantity=1)
            await call("view_cart")
            cid = (await call("preview_order"))["confirmation_id"]
            order = await call("place_order", confirmation_id=cid)
            await call("place_order", confirmation_id=cid)  # must be an ERROR
            await call("cancel_order", order_id=order["order_id"])
            await call("track_order", order_id=order["order_id"])

asyncio.run(main())