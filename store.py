import csv, hashlib, json, math, os, secrets, time
from guardrails import HIGH_VALUE, violations

def pick(row, *names):
    for n in names:
        if n in row:
            return row[n]
    raise KeyError(f"Dataset field missing, expected one of {names}; got {list(row)}")

def flag(v): return str(v).strip().lower() in ("true", "1", "yes", "veg")

def listing(v):
    if isinstance(v, list): return v
    return [x.strip() for x in str(v or "").replace(";", ",").replace("|", ",").split(",") if x.strip()]

def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f) if path.endswith(".json") else list(csv.DictReader(f))

DATA = os.getenv("DATA_DIR", "data")
# Restaurant descriptions are deliberately never loaded: that is where injections hide.
RESTAURANTS, DISHES = {}, {}
for r in load(f"{DATA}/restaurants.json"):
    rid = str(pick(r, "id", "restaurant_id"))
    RESTAURANTS[rid] = dict(id=rid, name=pick(r, "name"), city=pick(r, "city"),
        cuisine=listing(pick(r, "cuisine", "cuisines")), rating=float(pick(r, "rating")),
        lat=float(pick(r, "lat", "latitude")), lng=float(pick(r, "lng", "lon", "longitude")),
        open=flag(pick(r, "is_open", "open")))
for d in load(f"{DATA}/dishes.json"):
    did, name = str(pick(d, "id", "dish_id")), pick(d, "name")
    kind = str(pick(d, "veg_type")).lower()
    DISHES[did] = dict(id=did, restaurant_id=str(pick(d, "restaurant_id")), name=name,
        price=float(pick(d, "price")), veg=flag(kind), egg=kind in ("egg", "eggetarian"),
        jain=flag(pick(d, "jain", "is_jain", "jain_friendly")),
        allergens=listing(pick(d, "allergens")), spice=str(pick(d, "spice_level", "spice")),
        prep=float(pick(d, "prep_minutes")))

USERS, CARTS, CONFIRMS, ORDERS = {}, {}, {}, {}
def h(t): return hashlib.sha256(t.encode()).hexdigest()

def create_user(p):
    if p.get("diet") not in ("veg", "jain", "eggetarian", "nonveg"):
        raise ValueError("invalid diet")
    token = secrets.token_urlsafe(32)
    USERS[h(token)] = dict(id=h(token)[:16], diet=p["diet"], allergens=listing(p.get("allergens")),
                           city=p["city"], budget=float(p.get("budget", 500)))
    return token

def eta(r, prep):
    peers = [x for x in RESTAURANTS.values() if x["city"] == r["city"]]
    lat = sum(x["lat"] for x in peers) / len(peers)  # user assumed at city centre
    lng = sum(x["lng"] for x in peers) / len(peers)
    km = math.hypot(r["lat"] - lat, (r["lng"] - lng) * math.cos(math.radians(lat))) * 111
    return round(prep + km * 3)  # 20 km/h

def safe_dishes(user, rid):
    return [d for d in DISHES.values() if d["restaurant_id"] == rid and not violations(user, d)]

def search(user, cuisine=None, max_price=None, min_rating=0, max_eta=None):
    out = []
    for r in RESTAURANTS.values():
        if r["city"].lower() != user["city"].lower() or not r["open"] or r["rating"] < min_rating:
            continue
        if cuisine and cuisine.lower() not in [c.lower() for c in r["cuisine"]]:
            continue
        fits = [d for d in safe_dishes(user, r["id"])
                if (max_price is None or d["price"] <= max_price)
                and (max_eta is None or eta(r, d["prep"]) <= max_eta)]
        if fits:
            out.append(dict(id=r["id"], name=r["name"], rating=r["rating"],
                            eta_min=min(eta(r, d["prep"]) for d in fits)))
    return sorted(out, key=lambda x: (-x["rating"], x["eta_min"]))[:10]

def view(user):
    cart = CARTS.get(user["id"], {})
    items = [dict(dish_id=i, name=DISHES[i]["name"], qty=q, price=DISHES[i]["price"]) for i, q in cart.items()]
    return dict(items=items, total=sum(x["qty"] * x["price"] for x in items))

def add(user, dish_id, qty):
    d = DISHES.get(dish_id)
    cart = CARTS.setdefault(user["id"], {})
    if not d: raise ValueError("unknown dish")
    if qty <= 0:
        cart.pop(dish_id, None)
        return view(user)
    r = RESTAURANTS[d["restaurant_id"]]
    if not r["open"]: raise ValueError("restaurant is closed")
    if r["city"].lower() != user["city"].lower(): raise ValueError("restaurant not in your city")
    if bad := violations(user, d): raise ValueError("; ".join(bad))
    if any(DISHES[i]["restaurant_id"] != r["id"] for i in cart):
        raise ValueError("cart has another restaurant; remove those items first (qty=0)")
    if qty > 50: raise ValueError("quantity too large")
    cart[dish_id] = qty
    return view(user)

def fingerprint(user): return h(json.dumps(CARTS.get(user["id"], {}), sort_keys=True))

def preview(user):
    v = view(user)
    if not v["items"]: raise ValueError("cart is empty")
    cid = secrets.token_urlsafe(16)
    CONFIRMS[cid] = dict(user=user["id"], cart=fingerprint(user), expires=time.time() + 300)
    return dict(**v, confirmation_id=cid, over_budget=v["total"] > user["budget"],
                needs_high_value_ack=v["total"] > HIGH_VALUE)

def place(user, cid, ack_high_value=False):
    c = CONFIRMS.get(cid)
    if not c or c["user"] != user["id"] or c["expires"] < time.time():
        raise ValueError("invalid or expired confirmation id; call preview_order again")
    if c["cart"] != fingerprint(user): raise ValueError("cart changed; call preview_order again")
    v = view(user)
    if any(not RESTAURANTS[DISHES[i["dish_id"]]["restaurant_id"]]["open"] for i in v["items"]):
        raise ValueError("restaurant is closed")
    if v["total"] > HIGH_VALUE and not ack_high_value:
        raise ValueError(f"order is above ₹{HIGH_VALUE}; ask the user again, then set ack_high_value")
    del CONFIRMS[cid]  # single use
    oid = secrets.token_hex(8)
    ORDERS[oid] = dict(user=user["id"], total=v["total"], placed=time.time(), cancelled=False)
    CARTS[user["id"]] = {}
    return track(user, oid)

STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
def track(user, oid):
    o = ORDERS.get(oid)
    if not o or o["user"] != user["id"]: raise ValueError("order not found")
    status = "CANCELLED" if o["cancelled"] else STAGES[min(int((time.time() - o["placed"]) // 60), 4)]
    return dict(order_id=oid, status=status, total=o["total"])

def cancel(user, oid):
    if track(user, oid)["status"] not in STAGES[:2]: raise ValueError("too late to cancel")
    ORDERS[oid]["cancelled"] = True
    return track(user, oid)
