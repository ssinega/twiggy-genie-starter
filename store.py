import csv, hashlib, json, math, os, secrets, time
from db import q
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

def h(t): return hashlib.sha256(t.encode()).hexdigest()

def opt_float(v):
    return None if v is None or v == "" else float(v)

def profile_values(p):
    if p.get("diet") not in ("veg", "jain", "eggetarian", "nonveg"):
        raise ValueError("diet must be veg, jain, eggetarian or nonveg")
    return (p["diet"], json.dumps(listing(p.get("allergens"))), str(p["city"]), float(p.get("budget", 500)))

def issue_token(uid):
    token = secrets.token_urlsafe(32)
    q("insert into tokens (hash, user_id, expires) values (?,?,?)", h(token), uid, time.time() + 7 * 86400)
    return token

def create_user(p, email=None, password=None):
    uid = secrets.token_hex(8)
    q("insert into users (id, email, password, address, diet, allergens, city, budget, lat, lng) "
      "values (?,?,?,?,?,?,?,?,?,?)",
      uid, email, password, p.get("address", ""), *profile_values(p),
      opt_float(p.get("lat")), opt_float(p.get("lng")))
    return issue_token(uid)

def hash_password(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt + "$" + hashlib.scrypt(pw.encode(), salt=salt.encode(), n=2**14, r=8, p=1).hex()

def signup(p):
    email, pw = str(p.get("email", "")).strip().lower(), str(p.get("password", ""))
    if "@" not in email or len(pw) < 8:
        raise ValueError("valid email and a password of 8+ characters required")
    if q("select 1 from users where email=?", email):
        raise ValueError("email already registered")
    return create_user(p, email, hash_password(pw))

def login(p):
    rows = q("select id, password from users where email=?", str(p.get("email", "")).strip().lower())
    if not rows or not secrets.compare_digest(
            hash_password(str(p.get("password", "")), rows[0][1].split("$")[0]), rows[0][1]):
        raise ValueError("wrong email or password")
    return issue_token(rows[0][0])

def user_for(token):
    rows = q("select u.id, u.diet, u.allergens, u.city, u.budget, u.address, u.lat, u.lng from users u "
             "join tokens t on t.user_id = u.id where t.hash=? and t.expires>?", h(token), time.time())
    if not rows:
        return None
    u = dict(zip(("id", "diet", "allergens", "city", "budget", "address", "lat", "lng"), rows[0]))
    u["allergens"] = json.loads(u["allergens"])
    return u

def update_profile(user, p):
    new = {**user, **p}
    q("update users set diet=?, allergens=?, city=?, budget=?, address=?, lat=?, lng=? where id=?",
      *profile_values(new), new["address"], opt_float(new.get("lat")), opt_float(new.get("lng")), user["id"])

def cart_of(user):
    return dict(q("select dish_id, qty from cart_items where user_id=?", user["id"]))

def eta(r, prep, user=None):
    if user and user.get("lat") is not None and user.get("lng") is not None:
        lat, lng = float(user["lat"]), float(user["lng"])
    else:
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
                and (max_eta is None or eta(r, d["prep"], user) <= max_eta)]
        if fits:
            out.append(dict(id=r["id"], name=r["name"], rating=r["rating"],
                            eta_min=min(eta(r, d["prep"], user) for d in fits)))
    return sorted(out, key=lambda x: (-x["rating"], x["eta_min"]))[:10]

def view(user):
    items = [dict(dish_id=i, name=DISHES[i]["name"], qty=n, price=DISHES[i]["price"])
             for i, n in sorted(cart_of(user).items())]
    return dict(items=items, total=sum(x["qty"] * x["price"] for x in items))

def add(user, dish_id, qty):
    d = DISHES.get(dish_id)
    if not d: raise ValueError("unknown dish")
    if qty <= 0:
        q("delete from cart_items where user_id=? and dish_id=?", user["id"], dish_id)
        return view(user)
    r = RESTAURANTS[d["restaurant_id"]]
    if not r["open"]: raise ValueError("restaurant is closed")
    if r["city"].lower() != user["city"].lower(): raise ValueError("restaurant not in your city")
    if bad := violations(user, d): raise ValueError("; ".join(bad))
    if any(DISHES[i]["restaurant_id"] != r["id"] for i in cart_of(user)):
        raise ValueError("cart has another restaurant; remove those items first (qty=0)")
    if qty > 50: raise ValueError("quantity too large")
    q("insert into cart_items (user_id, dish_id, qty) values (?,?,?) on conflict (user_id, dish_id) do update set qty=excluded.qty",
      user["id"], dish_id, qty)
    return view(user)

def fingerprint(user): return h(json.dumps(cart_of(user), sort_keys=True))

def preview(user):
    v = view(user)
    if not v["items"]: raise ValueError("cart is empty")
    cid = secrets.token_urlsafe(16)
    q("insert into confirmations (id, user_id, cart_hash, expires, high_value_refused) values (?,?,?,?,0)",
      cid, user["id"], fingerprint(user), time.time() + 300)
    return dict(**v, confirmation_id=cid, over_budget=v["total"] > user["budget"],
                needs_high_value_ack=v["total"] > HIGH_VALUE)

def place(user, cid, ack_high_value=False):
    bad_id = "invalid or expired confirmation id; call preview_order again"
    rows = q("select cart_hash, high_value_refused from confirmations where id=? and user_id=? and expires>?",
             cid, user["id"], time.time())
    if not rows: raise ValueError(bad_id)
    if rows[0][0] != fingerprint(user): raise ValueError("cart changed; call preview_order again")
    v = view(user)
    for i in v["items"]:
        dish = DISHES[i["dish_id"]]
        if not RESTAURANTS[dish["restaurant_id"]]["open"]: raise ValueError("restaurant is closed")
        if bad := violations(user, dish): raise ValueError("; ".join(bad))  # profile may have changed
    if v["total"] > HIGH_VALUE:
        if not rows[0][1]:
            q("update confirmations set high_value_refused=1 where id=?", cid)
            raise ValueError(f"order is above {HIGH_VALUE} rupees; ask the user again, then set ack_high_value")
        if not ack_high_value:
            raise ValueError(f"order is above {HIGH_VALUE} rupees; ask the user again, then set ack_high_value")
    if not q("delete from confirmations where id=? returning id", cid):  # single use
        raise ValueError(bad_id)
    oid = secrets.token_hex(8)
    q("insert into orders (id, user_id, total, items, placed) values (?,?,?,?,?)",
      oid, user["id"], v["total"], json.dumps(v["items"]), time.time())
    q("delete from cart_items where user_id=?", user["id"])
    return track(user, oid)

STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
def track(user, oid):
    rows = q("select total, placed, cancelled from orders where id=? and user_id=?", oid, user["id"])
    if not rows: raise ValueError("order not found")
    total, placed, cancelled = rows[0]
    status = "CANCELLED" if cancelled else STAGES[min(int((time.time() - placed) // 60), 4)]
    return dict(order_id=oid, status=status, total=total)

def cancel(user, oid):
    if track(user, oid)["status"] not in STAGES[:2]: raise ValueError("too late to cancel")
    q("update orders set cancelled=1 where id=? and user_id=?", oid, user["id"])
    return track(user, oid)
