"""Lists that come in parts (26 Dec): the app never asked for the second part of about 20 lists, and four lists said "that was all" too early,
because they counted the lines after people and other kinds were left out. Every line can be reached, once."""
import pytest
from app import glow_lists as G, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.town_kit import people, heads, hood, OWNER, MEM


def _walk(client, h, path, key, lines):
    """All lines of a list, part by part, as the app asks for them."""
    got, more, n = [], "", 0
    while n < 20:
        r = client.get(path + more, headers=h); assert r.status_code == 200, r.text
        r = r.json(); got += lines(r); n += 1; at = r.get("nextCursor") if r.get("nextCursor") is not None else r.get("next")
        if at is None: return got, n
        more = f"{'&' if '?' in path else '?'}{key}={at}"
    raise AssertionError("the list never ends")


def test_every_poll_of_a_group_can_be_reached(client, monkeypatch):
    monkeypatch.setitem(BASE["features"], "townPolls", True); ids = people("tnp"); h = heads(client, ids); tid = hood(client, ids, h); now = M.now_ms()
    with SessionLocal() as db:
        for i in range(45): db.add(M.KV(ns="townpoll", key=f"{tid}:p{i}", value={"q": f"Question {i}?", "options": [{"text": "Yes", "votes": 0}, {"text": "No", "votes": 0}], "voters": {}, "at": now - i * 1000, "by": ids[OWNER]}))
        db.commit()
    got, parts = _walk(client, h[MEM], f"/towns/{tid}/polls", "before", lambda r: [x["id"] for x in r["items"]])
    assert got == [f"p{i}" for i in range(45)] and parts == 3
    with SessionLocal() as db: [db.delete(db.get(M.KV, ("townpoll", f"{tid}:p{i}"))) for i in range(20, 45)]; db.commit()
    assert client.get(f"/towns/{tid}/polls", headers=h[MEM]).json()["next"] is None, "exactly one part: no button that brings nothing"


def test_a_blocked_person_does_not_end_the_answers_of_the_day(client, riya):
    client.post("/addons/spark", headers=riya, json={"text": "Mine"}); me = client.get("/me", headers=riya).json()["id"]; day = client.get("/addons/spark", headers=riya).json()["day"]
    who = [f"usr_np{i}" for i in range(35)]; now = M.now_ms()
    with SessionLocal() as db:
        for i, w in enumerate(who):
            if not db.get(M.User, w): db.add(M.User(id=w, email=f"{w}@x.test", name=w, handle=f"@{w}", state="TN", password_hash="x"))
        db.flush()
        for i, w in enumerate(who): db.add(M.SparkAnswer(day=day, user_id=w, text=f"Answer {i}", at=now + 60_000 - i * 1000))
        db.add(M.Edge(user_id=me, kind="block", target=who[3])); db.commit()
    got, parts = _walk(client, riya, "/addons/spark", "cursor", lambda r: [a["text"] for a in r["answers"]])
    assert parts == 2 and "Answer 3" not in got and {f"Answer {i}" for i in range(35) if i != 3} <= set(got) and len(got) == len(set(got))


def test_paid_orders_behind_many_others_are_found(client):
    ids0 = people("tno"); h = login(client, f"{ids0[MEM]}@example.com"); uid = ids0[MEM]; now = M.now_ms()
    with SessionLocal() as db:
        ids = []
        for i in range(26):
            o = M.Order(user_id=uid, kind="tip", ref_id="x", amount=100 + i, currency="INR", provider="razorpay", status="paid" if i >= 22 else "failed", at=now - i * 1000, paid_at=now if i >= 22 else None); db.add(o); db.flush(); ids.append(o.id)
        db.commit()
    got, _ = _walk(client, h, "/me/orders?status=paid&limit=3", "before", lambda r: [o["id"] for o in r["orders"]]); assert [i for i in got if i in ids] == ids[22:]
    got, _ = _walk(client, h, "/me/orders?limit=10", "before", lambda r: [o["id"] for o in r["orders"]]); assert [i for i in got if i in ids] == ids


def test_a_search_by_emoji_goes_on_behind_posts_that_may_not_be_seen(client, riya, monkeypatch):
    from app import config, routes_feed as F
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear(); monkeypatch.setitem(BASE["features"], "lookSearch", True); monkeypatch.setattr(G, "SCAN", 5); now = M.now_ms(); real = F.viewable_posts
    with SessionLocal() as db:
        for i in range(7): db.merge(M.Post(id=f"p_npl{i}", author_id="u4", kind="thought", text="a pear \U0001F350", interest="Life", tags=[], hue=1, mood="Calm", audience="public", at=now - i * 1000))
        db.commit()
    monkeypatch.setattr(F, "viewable_posts", lambda db, ids, u: [i for i in real(db, ids, u) if i not in {f"p_npl{n}" for n in range(5)}])
    got, parts = _walk(client, riya, "/glow/look?emoji=\U0001F350", "cursor", lambda r: [p["id"] for p in r["items"]])
    assert got == ["p_npl5", "p_npl6"] and parts == 2
