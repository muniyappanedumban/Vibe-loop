"""Catch me up, Talk to RAJI, RAJI marketing helper (owner's yes, 16 Dec): OFF by default, the admin's limits hold, ask first, and no idea without real results."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.rji_ai import ENGINES
from app.rji_extra import DAY, ideas, proposal


@pytest.fixture()
def on(monkeypatch):
    from app import config, rji_models
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setattr(rji_models, "server_reply", lambda cfg, msgs: None)
    def _on(*keys):
        for k in ("rji", *ENGINES, *keys): monkeypatch.setitem(BASE["features"], k, True)
    return _on

def _uid(client, h): return client.get("/me", headers=h).json()["id"]


def test_off_by_default_and_limits_are_the_admins(client, riya, admin, on):
    for m, p, b in (("GET", "/raji/marketing", None), ("POST", "/raji/marketing/words", {"about": "fresh dosa"})): assert client.request(m, p, headers=riya, json=b).status_code == 404
    def cu(d):
        if isinstance(d, dict): return d["catchMeUp"] if isinstance(d.get("catchMeUp"), dict) else next((x for x in map(cu, d.values()) if x), None)
    assert cu(client.get("/app-config", headers=riya).json())["on"] is False
    on("rajiCatchUp"); assert client.put("/admin/raji/extra", headers=admin, json={"catchPerDay": 2, "catchMin": 40}).json()["catchMin"] == 40
    assert cu(client.get("/app-config", headers=riya).json()) == {"on": True, "perDay": 2, "min": 40}
    assert client.put("/admin/raji/extra", headers=riya, json={"catchPerDay": 9}).status_code in (401, 403)


def test_a_talk_asks_first_and_stops_at_the_admins_minutes(client, riya, admin, on):
    on("rajiTalk"); say = lambda t: client.post("/rji/chat", headers=riya, json={"text": t, "talk": True, "temporary": True})
    r = say("remind me to take my tablet at 9 pm every day").json(); c = r["reply"]["confirm"]
    assert r["reply"]["intent"] == "confirm" and c["text"] == "take my tablet" and c["trigger"] == "daily" and c["dueAt"] and r["talkSecondsLeft"] < 600
    t = say("remember I like tea").json()["reply"]; assert "confirm" not in t and "memory" in t["text"].lower()      # a talk that is not kept never offers to remember
    k = client.post("/rji/chat", headers=riya, json={"text": "remember I like tea", "talk": True}).json()["reply"]; assert k["confirm"] == {"do": "remember", "text": "I like tea"}
    assert client.get("/rji/reminders", headers=riya).json()["items"] == [] and client.get("/rji/memory", headers=riya).json()["items"] == []      # nothing saved before the yes
    client.put("/admin/raji/extra", headers=admin, json={"talkMinutes": 0}); r = say("hello"); assert r.status_code == 429 and "still type" in r.json()["detail"]
    assert client.post("/rji/chat", headers=riya, json={"text": "hello"}).status_code == 200


def test_the_time_a_talk_understood():
    assert proposal("call Ravi", "3 pm")["dueAt"] and proposal("call Ravi", "3 pm")["trigger"] == "at"
    assert proposal("buy milk", None) == {"do": "remind", "text": "buy milk", "when": None, "dueAt": None, "trigger": "at"}


def test_ideas_come_only_from_real_results(client, riya, u1=None):
    uid = _uid(client, riya); now = M.now_ms()
    with SessionLocal() as db:
        for p in db.query(M.Post).filter(M.Post.author_id == uid): p.at = now - 60 * DAY
        db.commit(); assert ideas(db, uid, now, 3) == []                                  # nothing in the last 30 days: no idea at all
        ps = [M.Post(author_id=uid, kind="thought", text=t, views=v, at=now - DAY) for t, v in (("Crispy dosa", 400), ("Idli", 30), ("Vada", 20))]; db.add_all(ps); db.flush()
        people = [x for x in db.query(M.User.id).filter(M.User.id != uid).limit(3)]
        for (who,) in people: db.add(M.Comment(post_id=ps[0].id, by=who, text="Do you deliver to Anna Nagar?"))
        for i in range(40): db.add(M.KV(ns="bizorder", key=f"t{i}", value={"shop": uid, "at": now - (i % 28 + 1) * DAY}))
        db.commit(); got = ideas(db, uid, now, 3); kinds = {x["kind"]: x for x in got}
        assert kinds["best"]["postId"] == ps[0].id and kinds["best"]["proof"]["views"] == 400 and kinds["asked"]["proof"]["people"] == 3 and "Anna Nagar" not in str(got)
        assert len(ideas(db, uid, now, 1)) == 1


def test_ad_words_keep_to_the_owners_words(client, riya, admin, on, monkeypatch):
    on("rajiBusiness", "rajiMarketing"); from app import rji_models
    go = lambda about, **b: client.post("/raji/marketing/words", headers=riya, json={"about": about, **b})
    r = go("Ghee dosa at 60 rupees").json(); assert r["lines"] == ["Ghee dosa at 60 rupees"] and r["byRaji"] is False
    monkeypatch.setattr(rji_models, "generate", lambda *a, **k: {"text": "1. Hot ghee dosa at 60 rupees\n2. Guaranteed best dosa\n3. Now only 40 rupees!", "model": "m", "source": "server"})
    r = go("Ghee dosa at 60 rupees").json(); assert r["lines"] == ["Hot ghee dosa at 60 rupees"] and r["byRaji"] is True
    assert go("100% cure for cough").status_code == 422
    client.put("/admin/raji/extra", headers=admin, json={"notAllowed": ["ghee"]}); assert go("Ghee dosa").status_code == 422
    assert client.get("/raji/marketing", headers=riya).status_code == 200


@pytest.mark.parametrize("q,has", [("how do I bring my WhatsApp chats here", "Export chat"), ("what is the gift for inviting friends", "never money"), ("catch me up on my group", "I can't read your chats"), ("give me marketing ideas", "last 30 days")])
def test_raji_knows_the_new_parts(q, has):
    from app.raji_basics import basic
    assert has in basic(q)["say"]


def test_a_group_opened_from_a_notice_still_says_how_many_were_unread(client, riya, on):
    get = lambda: next(c for c in client.get("/conv", headers=riya).json() if c["id"] == "cv_weekend"); msgs = lambda: client.get("/conv/cv_weekend/messages", headers=riya)
    def more():
        with SessionLocal() as db: db.add_all([M.ChatMsg(conv_id="cv_weekend", sender="u1", kind="text", text=f"hi {i}", at=M.now_ms()) for i in range(6)]); db.commit()
    msgs(); more(); msgs(); assert get()["unread"] == 0 and "openedUnread" not in get()                # OFF: nothing new in the answer
    on("rajiCatchUp"); more(); msgs(); assert get()["unread"] == 0 and get()["openedUnread"] == 6


def test_map_video_points_keep_to_what_was_typed(client, riya, on, monkeypatch):
    from app import rji_models
    body = {"stops": [{"name": "Marina Beach"}, {"name": "Guindy", "note": "lunch with Amma"}, {"name": "Home"}]}; go = lambda **b: client.post("/raji/map/points", headers=riya, json={**body, **b})
    assert go().status_code == 404
    on("rajiMapWords"); r = go().json(); assert r["byRaji"] is False and [p["text"] for p in r["points"]] == ["Start: Marina Beach", "Next: Guindy. lunch with Amma", "Last stop: Home"]
    monkeypatch.setattr(rji_models, "generate", lambda *a, **k: {"text": "1. Morning walk at Marina Beach\n2. Guindy, built in 1854 by Lord Clive\n3. Back home", "model": "m", "source": "server"})
    r = go().json(); assert r["byRaji"] is True and [p["text"] for p in r["points"]] == ["Morning walk at Marina Beach", "Next: Guindy. lunch with Amma", "Back home"]
    monkeypatch.setattr(rji_models, "generate", lambda *a, **k: {"text": "only one line"}); assert go(lang="ta").json()["points"][0]["text"].startswith("தொடக்கம்")


def test_raji_opens_the_new_pages():
    from app.rji_chat import take_me
    on = lambda k: True
    assert take_me("open the 3D map", on)["params"]["three"] is True and take_me("open the 3D map", lambda k: k != "travelCity3d") is None      # the 3D city's own switch, not the tilted flat map's
    assert take_me("open my profile")["route"] == "Profile" and take_me("open my hush profile")["route"] == "ChatMe" and take_me("open edit profile")["route"] == "EditProfile"
    assert take_me("show me what others see", on)["route"] == "WhatOthersSee" and take_me("show me what others see") is None and take_me("open who can find me", on)["route"] == "WhoFindsMe"
    assert take_me("find people")["route"] == "Friends" and take_me("find my friends")["route"] == "Friends" and take_me("find biryani")["route"] == "Search"


def test_each_engine_switch_closes_only_its_own_parts(client, riya, on, monkeypatch):
    """rjiVideo, rjiSocial, rjiIntegrations and the rest: the door itself is asked, with every other switch on."""
    from fastapi import HTTPException
    from app.rji_ai import CATALOGUE, gate
    on(); uid = _uid(client, riya)
    for key in sorted({v[1] for v in CATALOGUE.values()}):
        monkeypatch.setitem(BASE["features"], key, False)
        with SessionLocal() as db:
            u = db.get(M.User, uid)
            for fid, (_, engine, _, _) in CATALOGUE.items():
                try: gate(db, u, fid, count=False); closed = False
                except HTTPException as e: closed = e.status_code == 404
                assert closed is (engine == key), (key, fid)
        monkeypatch.setitem(BASE["features"], key, True)


def test_call_translation_has_its_own_switch(client, admin, on):
    on("rjiOnCall"); sw = lambda: client.get("/admin/rji/call", headers=admin).json()["switches"]
    assert sw()["rjiCallTranslate"] is False; on("rjiCallTranslate"); assert sw()["rjiCallTranslate"] is True


def test_more_ideas_honest_when_little_data(client, riya):
    from app.db import SessionLocal
    from app import rji_extra as X, models as M
    with SessionLocal() as db:
        uid = db.scalar(__import__("sqlalchemy").select(M.User.id).limit(1))
        assert X.more_ideas(db, uid, M.now_ms(), []) == []
