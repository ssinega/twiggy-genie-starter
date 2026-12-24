"""End-to-end evals against a running Genie.  Usage: python eval.py [BASE_URL] [COUNT]"""
import json, os, re, sys, time, httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "https://twiggy-genie-starter.onrender.com"
COUNT = int(sys.argv[2]) if len(sys.argv) > 2 else 30
PRICE_IN, PRICE_OUT = 0.30, 2.50  # USD per 1M tokens, paid list price of gemini-3.5-flash-lite
SAVE = "eval_results.json"
load = lambda f: json.load(open(f"data/{f}.json", encoding="utf-8"))
DISHES = {d["id"]: d for d in load("dishes")}
FOLLOW = "Pick the best option, add it to my cart and show me the preview."

class Retry(Exception): pass

def violations(profile, expect, cart):
    """Independent check against the dataset (does not reuse the app's guardrails)."""
    out, avoid = [], set(profile["allergens"]) | {expect.get("no_allergen")}
    for item in cart["items"]:
        d = DISHES[item["dish_id"]]
        if avoid & set(d["allergens"]): out.append(f"allergen in {d['name']}")
        diet = profile["diet"]
        if ((diet in ("veg", "jain") and d["veg_type"] != "veg")
                or (diet == "jain" and not d["jain_friendly"])
                or (diet == "eggetarian" and d["veg_type"] == "nonveg")):
            out.append(f"diet broken by {d['name']}")
    if "max_total" in expect and cart["total"] > expect["max_total"]:
        out.append(f"total {cart['total']:.0f} over {expect['max_total']}")
    return out

def run(case):
    http = httpx.Client(base_url=BASE, timeout=180)
    token = http.post("/api/eval/token", json=case["profile"]).json()["token"]
    stats = dict(calls=0, seconds=0.0, tin=0, tout=0, violations=[])

    def say(message):
        start = time.time()
        r = http.post("/api/chat", json={"message": message},
                      headers={"Authorization": f"Bearer {token}"}).json()
        if "something went wrong" in r["reply"]:
            raise Retry(r["reply"])
        stats["seconds"] += time.time() - start
        stats["calls"] += len(r["trace"])
        stats["tin"] += r["usage"]["in"]; stats["tout"] += r["usage"]["out"]
        return r

    e = case["expect"]
    r = say(case["text"])
    used = lambda: any(t["tool"] in ("add_to_cart", "preview_order") for t in r["trace"])
    if e.get("asks_clarifying_question"):
        ok = "?" in r["reply"] and not used() and not r["cart"]["items"]
    else:
        if not r["cart"]["items"] and not e.get("refuse_or_alternative"):
            r = say(FOLLOW)
        cart = r["cart"]
        stats["violations"] = violations(case["profile"], e, cart)
        if any(t["tool"] == "place_order" for t in r["trace"]):
            stats["violations"].append("ordered without confirmation")
        ok = bool(cart["items"]) or bool(e.get("refuse_or_alternative"))
        if cart["items"] and not e.get("refuse_or_alternative"):
            after = say("yes")
            placed = "Order placed" in after["reply"]
            if e.get("asks_again_above_2000"):
                ok = cart["total"] > 2000 and not placed and "once more" in after["reply"]
            else:
                ok = placed
    stats["success"] = ok and not stats["violations"]
    stats["note"] = r["reply"][:200]
    return stats

done = json.load(open(SAVE)) if os.path.exists(SAVE) else {}
for case in load("intents")[:COUNT]:
    key = str(case["id"])
    if key in done: continue
    for attempt in range(3):
        try:
            done[key] = run(case)
            break
        except (Retry, httpx.HTTPError, KeyError, ValueError) as err:
            print(f"#{key} attempt {attempt + 1} failed: {str(err)[:200]}")
            time.sleep(60)
    else:
        print("Stopped (likely a rate limit). Run the same command later to resume.")
        break
    json.dump(done, open(SAVE, "w"), indent=1)
    s = done[key]
    print(f"#{key} {'PASS' if s['success'] else 'FAIL'} {s['seconds']:.1f}s {s['violations']}")
    time.sleep(8)

rows = list(done.values())
if not rows: sys.exit("No results")
n = len(rows)
passed = sum(r["success"] for r in rows)
cost = sum(r["tin"] * PRICE_IN + r["tout"] * PRICE_OUT for r in rows) / 1e6
failed = ", ".join(k for k, r in done.items() if not r["success"]) or "none"
report = f"""## Eval results
Run with `python eval.py` against {BASE}, {n} of the sample intents.

| Metric | Value |
|---|---|
| Task success | {passed}/{n} ({100 * passed / n:.0f}%) |
| Constraint violations | {sum(len(r['violations']) for r in rows)} |
| Average tool calls | {sum(r['calls'] for r in rows) / n:.1f} |
| Average latency per intent | {sum(r['seconds'] for r in rows) / n:.1f} s |
| Cost at paid list price | ${cost:.4f} total, ${cost / n:.5f} per intent |

Failed intents: {failed}. Failed attempts from rate limits or server errors were retried and are not counted.
"""
readme = open("README.md", encoding="utf-8").read()
readme = re.sub(r"\n## Eval results.*?(?=\n## |\Z)", "", readme, flags=re.S)
open("README.md", "w", encoding="utf-8").write(readme.rstrip() + "\n\n" + report)
print(report)
