import time
import pytest
import db, store


def _veg_user_and_dish():
    tok = store.create_user({"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 5000})
    user = store.user_for(tok)
    shop = store.search(user)[0]
    dish = store.safe_dishes(user, shop["id"])[0]
    return user, dish


def test_high_value_requires_two_place_calls():
    user, dish = _veg_user_and_dish()
    qty = int(2000 // dish["price"]) + 1
    store.add(user, dish["id"], qty)
    prev = store.preview(user)
    assert prev["needs_high_value_ack"] is True
    cid = prev["confirmation_id"]

    with pytest.raises(ValueError, match="2000"):
        store.place(user, cid, ack_high_value=True)
    with pytest.raises(ValueError, match="2000"):
        store.place(user, cid, ack_high_value=False)

    order = store.place(user, cid, ack_high_value=True)
    assert order["status"] == "PLACED"


def test_confirmation_expired():
    user, dish = _veg_user_and_dish()
    store.add(user, dish["id"], 1)
    cid = store.preview(user)["confirmation_id"]
    db.q("update confirmations set expires=? where id=?", time.time() - 10, cid)

    with pytest.raises(ValueError, match="invalid or expired confirmation id"):
        store.place(user, cid)


def test_confirmation_reused():
    user, dish = _veg_user_and_dish()
    store.add(user, dish["id"], 1)
    cid = store.preview(user)["confirmation_id"]
    assert store.place(user, cid)["status"] == "PLACED"

    with pytest.raises(ValueError, match="invalid or expired confirmation id"):
        store.place(user, cid)


def test_confirmation_changed_cart():
    user, dish = _veg_user_and_dish()
    store.add(user, dish["id"], 1)
    cid = store.preview(user)["confirmation_id"]
    store.add(user, dish["id"], 2)

    with pytest.raises(ValueError, match="cart changed"):
        store.place(user, cid)
