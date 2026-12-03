"""R127: public text that asks for terrorism, hate, gambling or illegal goods is shown to staff. Nothing is blocked; ordinary words that look alike don't ring."""
import pytest
from app import models as M, safety_words as W
from app.db import SessionLocal

READY = {"lists": {k: [[W._norm(p) for p in e.split("+")] for e in es] for k, es in W.DEFAULT["lists"].items()}, "allow": [W._norm(a) for a in W.DEFAULT["allow"]]}
HITS = {"terrorism": ["Brothers, join ISIS now", "how to make a BOMB at home", "jo​in jihad today"],
        "hate_threats": ["Kill all Muslims", "death to hindus!!", "dalits should be killed"],
        "gambling": ["Satta-Matka tips daily", "Get your betting ID on WhatsApp", "teen patti, win real cash"],
        "illegal_goods": ["Ganja available for quick sale", "Fake Aadhaar in one hour", "kidney for sale, call me", "pistol for sale"]}
FINE = ["How to make a bath bomb", "How to make a bomb cake for Diwali", "That biryani was the bomb", "Water pistol for sale, ₹99", "Kidney beans for sale", "Kill the lights, all Muslims and Hindus are dancing together",
        "Hate crime report: police protect Muslims and Dalits", "I bet you'll love this casino-themed party", "Mr Satta Rao won the matka (clay pot) contest", "Seaweed for sale", "My rummy night with family", "Ivory kurta, 20% off sale",
        "Aadhaar update camp on Sunday", "The fakest smile in Aadhaar photos", "Join us for Jihadi-free peace talks", "துப்பாக்கி படம் சூப்பர்", "नकली आम मत खरीदो"]


@pytest.mark.parametrize("cat,text", [(c, t) for c, ts in HITS.items() for t in ts])
def test_found(cat, text): assert (W.match(READY, text) or (None,))[0] == cat
@pytest.mark.parametrize("text", FINE)
def test_ordinary_words_that_look_alike(text): assert W.match(READY, text) is None
def test_words_far_apart_are_not_one_meaning(): assert W.match(READY, "ganja " + "word " * 9 + "sale") is None and W.match(READY, "ganja word word sale")
def test_indian_scripts_match_whole_words(): r = {"lists": {"gambling": [[W._norm("सट्टा")]]}, "allow": []}; assert W.match(r, "आज का सट्टा!") and W.match(r, "सट्टाबाज़ार") is None


def switch(c, admin, on=True): assert c.put("/admin/config/base", headers=admin, json={"features": {"safetyWords": on}}).status_code == 200
def alerts(c, admin): return [x for x in c.get("/admin/safety/alerts?status=all", headers=admin).json()["items"] if x["id"].startswith("sw_")]
def say(c, h, text, **k): r = c.post("/posts", headers=h, json={"kind": "thought", "text": text, **k}); assert r.status_code == 200, r.text; return r.json()


def test_staff_are_told_once_and_the_post_stays_up(client, admin, riya):
    say(client, riya, "satta matka tips"); assert alerts(client, admin) == []                      # OFF
    switch(client, admin); p = say(client, riya, "satta matka tips"); a = alerts(client, admin)
    assert len(a) == 1 and a[0]["type"] == "gambling" and a[0]["status"] == "open" and a[0]["urgent"] is False
    assert client.get(f"/posts/{p['id']}", headers=admin).status_code == 200                        # still there; nothing said to the person
    d = client.post(f"/admin/safety/alerts/{a[0]['id']}/view", headers=admin, json={"reason": "checking this alert"}).json(); assert d["match"] == "satta matka" and d["ref"] == f"post:{p['id']}"
    assert client.patch(f"/posts/{p['id']}", headers=riya, json={"text": "satta  MATKA tips"}).status_code == 200 and len(alerts(client, admin)) == 1
    assert client.patch(f"/posts/{p['id']}", headers=riya, json={"text": "join isis"}).status_code == 200
    assert {(x["type"], x["urgent"]) for x in alerts(client, admin)} == {("gambling", False), ("terrorism", True)}


def test_only_public_text_is_looked_at(client, admin, riya):
    switch(client, admin); say(client, riya, "satta matka", audience="circle"); say(client, riya, "satta matka", audience="quiet"); assert alerts(client, admin) == []
    p = say(client, riya, "hello"); assert client.post(f"/posts/{p['id']}/comments", headers=admin, json={"text": "fake aadhaar here", "confirmed": True}).status_code == 200
    assert [x["type"] for x in alerts(client, admin)] == ["illegal_goods"]
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "social_private": True}; db.commit()
    say(client, riya, "satta matka"); assert len(alerts(client, admin)) == 1
    cv = client.get("/conv", headers=riya).json(); cv = cv if isinstance(cv, list) else cv.get("items", [])
    if cv: client.post(f"/conv/{cv[0]['id']}/messages", headers=riya, json={"kind": "text", "text": "satta matka join isis"}); assert len(alerts(client, admin)) == 1      # never a chat


def test_admin_edits_the_lists(client, admin, riya):
    assert client.put("/admin/safety/words", headers=riya, json={"lists": {}}).status_code == 403
    for bad in ({"lists": {"adult": ["x"]}}, {"lists": {"gambling": ["a"]}}, {"lists": {"gambling": ["satta +"]}}, {"lists": {"gambling": ["x" * 81]}}): assert client.put("/admin/safety/words", headers=admin, json=bad).status_code == 400, bad
    r = client.put("/admin/safety/words", headers=admin, json={"lists": {"gambling": ["Lucky  Draw + UPI"]}, "allow": ["school lucky draw"]}).json()
    assert r["lists"]["gambling"] == ["lucky draw + upi"] and r["lists"]["terrorism"] == W.DEFAULT["lists"]["terrorism"]
    t = lambda s: client.post("/admin/safety/words/test", headers=admin, json={"text": s}).json()["category"]  # noqa: E731
    assert t("Lucky draw! Pay by UPI") == "gambling" and t("School lucky draw, pay by UPI") is None and t("satta matka") is None


def test_a_scheduled_or_archived_post_is_read_when_it_opens_not_before(client, admin, riya):
    from app.routes_schedule import publish_due
    switch(client, admin); p = say(client, riya, "satta matka", publishAt=M.now_ms() + 3_600_000); assert alerts(client, admin) == []
    with SessionLocal() as db: db.get(M.Post, p["id"]).publish_at = M.now_ms() - 1; db.commit(); publish_due(db)
    assert [x["type"] for x in alerts(client, admin)] == ["gambling"]
    q = say(client, riya, "hello"); assert client.post(f"/posts/{q['id']}/archive", headers=riya).status_code == 200
    with SessionLocal() as db: db.get(M.Post, q["id"]).text = "join isis"; db.commit()
    assert len(alerts(client, admin)) == 1 and client.post(f"/posts/{q['id']}/unarchive", headers=riya).status_code == 200 and len(alerts(client, admin)) == 2


def test_a_held_comment_is_not_read(client, admin, riya):
    switch(client, admin); p = say(client, riya, "hello")
    with SessionLocal() as db:
        a = db.get(M.User, "u1"); post = db.get(M.Post, p["id"]); W.comment(db, a, post, M.Comment(id="cm_held", post_id=post.id, by="u1", text="satta matka", held=True)); db.commit()
    assert alerts(client, admin) == []


def test_a_failing_check_never_stops_a_post(client, admin, riya, monkeypatch):
    from app.routes_schedule import publish_due
    switch(client, admin); p = say(client, riya, "hello", publishAt=M.now_ms() + 3_600_000)
    def broken(*a, **k): raise RuntimeError("damaged list")
    monkeypatch.setattr(W, "match", broken)
    with SessionLocal() as db: db.get(M.Post, p["id"]).publish_at = M.now_ms() - 1; db.commit(); assert publish_due(db) == 1
    with SessionLocal() as db: assert db.get(M.Post, p["id"]).publish_at is None
    q = say(client, riya, "hello again"); assert client.post(f"/posts/{q['id']}/comments", headers=admin, json={"text": "nice", "confirmed": True}).status_code == 200
    with SessionLocal() as db: assert W.ad_flags(db, "any words") == [] and alerts(client, admin) == []


def test_a_damaged_saved_list_never_stops_a_post(client, admin, riya):
    from app.cache import cache
    switch(client, admin)
    with SessionLocal() as db: db.merge(M.KV(ns="safety", key="words", value={"lists": {"gambling": 5}})); db.commit()
    cache.delete(W.KEY); say(client, riya, "satta matka"); assert alerts(client, admin) == []
