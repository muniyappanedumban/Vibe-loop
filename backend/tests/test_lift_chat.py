"""The chat of one lift, its alerts and its calls: only these two, only after both said yes, closed by itself; and every address of Lift asks who is there."""
import re
from app import lift as F, lift_chat as X, models as M, models_lift as L
from app.db import SessionLocal
from app.routes_groups import G
from tests.test_lift import A, B, do, k, lift, ok, pay, pick, see, want, yes      # noqa: F401
from tests.test_shop_drivers import people      # noqa: F401

def booked(x):
    o = want(x); yes(x, o); pick(x, o); assert "chat" not in see(x, o); pay(o); return see(x, o)
def words(x, c, h): return [m["text"] for m in ok(x.c.get(f"/conv/{c}/messages", headers=h))["items"]] if isinstance(ok(x.c.get(f"/conv/{c}/messages", headers=h)), dict) else [m["text"] for m in ok(x.c.get(f"/conv/{c}/messages", headers=h))]
def send(x, c, h): return x.c.post(f"/conv/{c}/messages", headers=h, json={"text": "I stand at the tea shop"}).status_code
def shift(oid, **f):
    with SessionLocal() as db:
        o = db.get(L.LiftOrder, oid)
        for a, v in f.items(): setattr(o, a, v)
        db.commit()

def test_one_chat_for_the_two_and_it_closes(lift):      # noqa: F811
    x = lift; o = booked(x); c = o["chat"]; assert o["chatOpen"] and see(x, o, x.d)["chat"] == c
    assert send(x, c, x.u) == 200 and send(x, c, x.d) == 200 and send(x, c, x.u2) in (403, 404) and send(x, c, x.d2) in (403, 404)
    r = x.c.post(f"/conv/{c}/members", headers=x.u, json={"ids": ["u5"], "userId": "u5"}); assert r.status_code != 200 or "u5" not in str(ok(x.c.get(f"/conv/{c}/group", headers=x.u))["members"])
    for body in ({"title": "Mine now"}, {"endsAt": 9_999_999_999_999}): assert x.c.patch(f"/conv/{c}/group", headers=x.u, json=body).status_code in (403, 422)
    do(x, o, "here"); do(x, o, "riding", code=o["code"]); do(x, o, "done"); s = see(x, o); assert s["state"] == "done" and s["chatOpen"] and send(x, c, x.u) == 200
    assert {"The driver is at the pick up.", "On the way.", "Arrived."} <= set(words(x, c, x.u))
    with SessionLocal() as db:
        v = db.get(M.Conv, c); g = dict(v.state[G]); assert g["endsAt"] > M.now_ms() + 3_500_000; v.state = {**v.state, G: {**g, "endsAt": M.now_ms() - 1}}; db.commit()
        from app.group_calls import handle
        from app.group_calls import active_for
        r = handle(db, db.get(M.User, x.uid), "call.group.start", {"convId": c, "media": "audio"}); assert r["type"] == "error" and active_for(db, c) is None
    assert send(x, c, x.u) == 403 and send(x, c, x.d) == 403 and see(x, o)["chatOpen"] is False and words(x, c, x.d)      # it can still be read

def test_no_chat_before_the_yes(lift):      # noqa: F811
    x = lift; o = want(x); yes(x, o); ok(x.c.post(f"/lift/orders/{o['id']}/cancel", headers=x.u, json={}))
    with SessionLocal() as db: assert X.chat(db, o["id"]) is None

def test_late_is_told_a_few_times_only(lift):      # noqa: F811
    x = lift; o = booked(x)
    def n(title):
        with SessionLocal() as db: return len([1 for y in db.query(M.Notice).filter(M.Notice.title == title, M.Notice.user_id.in_([x.uid, x.did])) if y.params.get("id") == o["id"]])
    def go():
        with SessionLocal() as db: return X.alerts(db)
    def back():      # as if the minutes between two had passed
        with SessionLocal() as db:
            c = X.chat(db, o["id"]); g = dict(c.state[G]); b = g["lift"]; c.state = {**c.state, G: {**g, "lift": {**b, "told": {a: [z[0], 0] for a, z in b["told"].items()}}}}; db.commit()
    go(); assert n("Your lift is late") == 0
    shift(o["id"], begin_at=M.now_ms() - 11 * 60_000); go(); go(); assert n("Your lift is late") == 2      # both, once
    for _ in range(5): back(); go()
    assert n("Your lift is late") == 6      # admin's three for each
    do(x, o, "here"); do(x, o, "riding", code=o["code"]); go(); assert n("Is everything all right?") == 0
    shift(o["id"], state_at=M.now_ms() - 20 * 3_600_000); go(); go(); assert n("Is everything all right?") == 2

def test_every_address_asks_who_is_there(lift):      # noqa: F811
    """Without a sign-in: nothing. A stranger: not this order. Read from the routes themselves, so a new address is tested too."""
    x = lift; o = booked(x); seen = 0; body = {"to": "here", "yes": True, "why": "changed my mind", "stars": 5, "words": "", "off": [], "key": k(), "service": "bike", "from": A, "to_": B}
    for r in F.router.routes:
        if not r.path.startswith("/lift"): continue
        path = re.sub(r"\{\w+\}", o["id"], r.path)
        for m in r.methods - {"HEAD"}:
            seen += 1; assert x.c.request(m, path, json=body if m != "GET" else None).status_code == 401, (m, path)
            if "/lift/orders/{" in r.path:
                for h in (x.u2, x.d2): q = x.c.request(m, path, headers=h, json=body if m != "GET" else None); assert q.status_code in (403, 404, 409, 422) and "TN30" not in q.text and "Lake" not in q.text, (m, path, q.status_code)
    assert seen > 10 and see(x, o)["state"] == "booked"
