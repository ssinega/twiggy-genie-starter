"""Postgres when DATABASE_URL is set, SQLite otherwise (local testing)."""
import os, sqlite3, threading

URL = os.getenv("DATABASE_URL")
LOCK = threading.Lock()
_conn = None

def connect():
    if URL:
        import psycopg
        return psycopg.connect(URL, autocommit=True)
    return sqlite3.connect("twiggy.db", check_same_thread=False, isolation_level=None)

def q(sql, *args):
    """Run one parameterised statement and return its rows."""
    global _conn
    with LOCK:
        for attempt in (1, 2):
            try:
                _conn = _conn or connect()
                cur = _conn.execute(sql.replace("?", "%s") if URL else sql, args)
                return cur.fetchall() if cur.description else []
            except Exception as e:
                # Neon drops idle connections: reconnect once
                if not URL or type(e).__name__ != "OperationalError" or attempt == 2:
                    raise
                _conn = None

for table in (
    "users(id text primary key, email text unique, password text, address text, diet text not null, "
    "allergens text not null, city text not null, budget real not null, lat double precision, lng double precision)",
    "tokens(hash text primary key, user_id text not null references users(id), expires double precision not null)",
    "cart_items(user_id text references users(id), dish_id text, qty integer, primary key(user_id, dish_id))",
    "confirmations(id text primary key, user_id text references users(id), cart_hash text, expires double precision, "
    "high_value_refused integer default 0)",
    "orders(id text primary key, user_id text references users(id), total double precision, "
    "items text, placed double precision, cancelled integer default 0)",
):
    q(f"create table if not exists {table}")
for stmt in (
    "alter table confirmations add column high_value_refused integer default 0",
    "alter table users add column lat double precision",
    "alter table users add column lng double precision",
):
    try:
        q(stmt)
    except Exception:
        pass
