"""R164 (tab vibeloop9): threads, topics, roles with permissions and automod in groups. Every switch OFF until the admin turns it on."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_v5 import set_features

ALL = ("groupThreads", "groupTopics", "groupRoles", "groupAutomod", "groupBots", "voiceRooms", "groupStage", "groupBoost", "groupNicknames")


@pytest.fixture
def g(client, riya, admin):
    with SessionLocal() as db:
        if not db.get(M.Conv, "cv_r164"): db.add(M.Conv(id="cv_r164", title="R164", group=True, members=["usr_riya", "u1", "u2"], created_by="usr_riya"))
        db.commit()
    yield "cv_r164"
    set_features(client, admin, **{k: False for k in ALL})
    with SessionLocal() as db:
        for ns in ("group_meta", "groupHeld"):
            if (r := db.get(M.KV, (ns, "cv_r164"))): db.delete(r)
        db.commit()


def send(c, h, cid, **b): return c.post(f"/conv/{cid}/messages", headers=h, json={"text": "hi", **b})


def test_everything_is_off_by_default(client, riya, g):
    from app.config_resolver import BASE
    assert all(BASE["features"][k] is False for k in ALL)
    root = send(client, riya, g).json()["id"]
    assert send(client, riya, g, replyTo=root, thread=True).status_code == 403
    assert send(client, riya, g, topic="news").status_code == 403
    assert client.get(f"/conv/{g}/threads/{root}", headers=riya).status_code == 403
    assert client.put(f"/conv/{g}/topics", headers=riya, json={"topics": []}).status_code == 403
    assert client.put(f"/conv/{g}/group/roles", headers=riya, json={"roles": {}}).status_code == 403
    assert client.put(f"/conv/{g}/group/automod", headers=riya, json={"links": True}).status_code == 403


def test_a_thread_keeps_its_replies_under_the_first_message_and_counts_them(client, riya, admin, g):
    set_features(client, admin, groupThreads=True); u1 = login(client, "u1@demo.vibeloop.app")
    root = send(client, riya, g, text="plan for Sunday?").json()["id"]
    a = send(client, u1, g, text="I'm in", replyTo=root, thread=True).json()
    assert a["threadRoot"] == root
    b = send(client, riya, g, text="great", replyTo=a["id"], thread=True).json()      # a reply to a reply stays in the same thread
    assert b["threadRoot"] == root
    t = client.get(f"/conv/{g}/threads/{root}?limit=1", headers=u1).json()
    assert t["root"]["id"] == root and t["root"]["replies"] == 2 and [x["id"] for x in t["items"]] == [a["id"]] and t["next"]
    t2 = client.get(f"/conv/{g}/threads/{root}", headers=u1, params={"limit": 5, **t["next"]}).json()
    assert [x["id"] for x in t2["items"]] == [b["id"]] and t2["next"] is None
    assert client.get(f"/conv/{g}/threads/{root}", headers=login(client, "u3@demo.vibeloop.app")).status_code in (403, 404)   # not a member
    assert send(client, u1, g, thread=True).status_code == 400      # a thread reply needs replyTo


def test_topics_are_named_by_admins_and_read_newest_first(client, riya, admin, g):
    set_features(client, admin, groupTopics=True); u1 = login(client, "u1@demo.vibeloop.app")
    assert client.put(f"/conv/{g}/topics", headers=u1, json={"topics": [{"id": "news", "name": "News"}]}).status_code == 403
    assert client.put(f"/conv/{g}/topics", headers=riya, json={"topics": [{"id": "Bad Id", "name": "x"}]}).status_code == 400
    assert client.put(f"/conv/{g}/topics", headers=riya, json={"topics": [{"id": "news", "name": "News"}, {"id": "trips", "name": "Trips"}]}).status_code == 200
    assert send(client, u1, g, topic="nope").status_code == 400
    ids = [send(client, u1, g, text=f"n{i}", topic="news").json()["id"] for i in range(3)]; send(client, u1, g, text="t", topic="trips")
    p = client.get(f"/conv/{g}/topics/news/messages?limit=2", headers=u1).json()
    assert [x["id"] for x in p["items"]] == ids[1:] and p["older"]
    p2 = client.get(f"/conv/{g}/topics/news/messages", headers=u1, params={"limit": 2, **p["older"]}).json()
    assert [x["id"] for x in p2["items"]] == ids[:1] and p2["older"] is None
    assert client.get(f"/conv/{g}/topics/gone/messages", headers=u1).status_code == 404


def test_roles_take_away_links_and_give_a_member_mute_but_not_over_admins(client, riya, admin, g):
    set_features(client, admin, groupRoles=True); u1 = login(client, "u1@demo.vibeloop.app"); u2 = login(client, "u2@demo.vibeloop.app")
    assert client.put(f"/conv/{g}/group/roles", headers=u1, json={"roles": {"x": ["post"]}}).status_code == 403
    assert client.put(f"/conv/{g}/group/roles", headers=riya, json={"roles": {"x": ["fly"]}}).status_code == 400
    r = client.put(f"/conv/{g}/group/roles", headers=riya, json={"roles": {"quiet": ["post"], "mod": ["post", "links", "mute"]}, "roleOf": {"u2": "quiet", "u1": "mod"}})
    assert r.status_code == 200 and r.json()["roleOf"] == {"u2": "quiet", "u1": "mod"}
    assert send(client, u2, g, text="see www.example.com").status_code == 403 and send(client, u2, g, text="plain words").status_code == 200
    assert send(client, u1, g, text="see www.example.com").status_code == 200
    assert client.get(f"/conv/{g}/group/roles", headers=u1).json()["mine"] == ["links", "mute", "post"]
    assert client.put(f"/conv/{g}/group/members/u2", headers=u1, json={"muteMin": 5}).status_code in (200, 403)   # 403 only if the catalog mute item is off
    assert client.put(f"/conv/{g}/group/members/usr_riya", headers=u1, json={"muteMin": 5}).status_code == 403
    client.put(f"/conv/{g}/group/members/u2", headers=riya, json={"muteMin": 0})      # the mute above is a separate rule: lift it
    set_features(client, admin, groupRoles=False)
    assert send(client, u2, g, text="see www.example.com").status_code == 200      # switch off: roles are not applied


def test_automod_refuses_or_holds_links_and_an_admin_decides(client, riya, admin, g):
    set_features(client, admin, groupAutomod=True); u1 = login(client, "u1@demo.vibeloop.app")
    assert client.put(f"/conv/{g}/group/automod", headers=u1, json={"links": True}).status_code == 403
    assert client.put(f"/conv/{g}/group/automod", headers=riya, json={"links": True, "floodPerMin": 500}).status_code == 400
    assert client.put(f"/conv/{g}/group/automod", headers=riya, json={"links": True}).status_code == 200
    assert send(client, u1, g, text="buy at https://spam.example").status_code == 403
    assert send(client, riya, g, text="admins may: https://ok.example").status_code == 200
    client.put(f"/conv/{g}/group/automod", headers=riya, json={"links": True, "hold": True})
    assert send(client, u1, g, text="look https://maybe.example").status_code == 202
    assert client.get(f"/conv/{g}/group/held", headers=u1).status_code == 403
    q = client.get(f"/conv/{g}/group/held", headers=riya).json()["items"]; assert q[0]["text"] == "look https://maybe.example"
    assert "posted" in client.post(f"/conv/{g}/group/held/{q[0]['id']}", headers=riya, json={"post": True}).json()
    assert client.get(f"/conv/{g}/group/held", headers=riya).json()["items"] == []
    client.put(f"/conv/{g}/group/automod", headers=riya, json={"floodPerMin": 2})
    u2 = login(client, "u2@demo.vibeloop.app"); codes = [send(client, u2, g, text=f"m{i}").status_code for i in range(3)]
    assert codes[:2] == [200, 200] and codes[2] == 429


def test_bots_post_only_where_added_with_a_token_kept_as_a_hash(client, riya, admin, g):
    set_features(client, admin, groupBots=True); u1 = login(client, "u1@demo.vibeloop.app")
    b = client.post("/bots", headers=u1, json={"name": "Reminder"}).json(); tok = b["token"]
    with SessionLocal() as db: assert tok.split("_", 2)[2] not in str(db.get(M.KV, ("groupBot", b["id"])).value)    # only the HMAC is kept
    hdr = {"Authorization": f"Bot {tok}"}
    assert client.post("/bot/send", headers=hdr, json={"convId": g, "text": "hello"}).status_code == 403     # not added yet
    assert client.put(f"/conv/{g}/bots/{b['id']}", headers=u1, json={"on": True}).status_code == 403          # members can't add bots
    assert client.put(f"/conv/{g}/bots/{b['id']}", headers=riya, json={"on": True}).status_code == 200
    r = client.post("/bot/send", headers=hdr, json={"convId": g, "text": "hello"}); assert r.status_code == 200
    msgs = client.get(f"/conv/{g}/messages", headers=riya).json(); m = next(x for x in msgs if x["id"] == r.json()["id"])
    assert m["ref"]["type"] == "bot" and m["ref"]["name"] == "Reminder"
    assert client.post("/bot/send", headers={"Authorization": f"Bot {tok}x"}, json={"convId": g, "text": "x"}).status_code == 401
    new = client.post(f"/bots/{b['id']}/token", headers=u1).json()["token"]
    assert client.post("/bot/send", headers=hdr, json={"convId": g, "text": "old"}).status_code == 401             # rotated: the old one stops
    assert client.post("/bot/send", headers={"Authorization": f"Bot {new}"}, json={"convId": g, "text": "new"}).status_code == 200
    client.delete(f"/bots/{b['id']}", headers=u1)
    assert client.post("/bot/send", headers={"Authorization": f"Bot {new}"}, json={"convId": g, "text": "gone"}).status_code == 401


def test_a_voice_room_rings_nobody_and_stays_open_when_empty(client, riya, admin, g):
    from app import group_calls as GC, group_stage as S
    from app.models_group_calls import GroupCall
    assert client.put(f"/conv/{g}/voice-room", headers=riya, json={"on": True}).status_code == 403
    set_features(client, admin, voiceRooms=True)
    assert client.put(f"/conv/{g}/voice-room", headers=login(client, "u1@demo.vibeloop.app"), json={"on": True}).status_code == 403
    assert client.put(f"/conv/{g}/voice-room", headers=riya, json={"on": True}).json() == {"voiceRoom": True}
    with SessionLocal() as db:
        c = GroupCall(conv_id=g, started_by="usr_riya", media="audio", participants=[{"id": "usr_riya", "joinedAt": 1, "leftAt": 2}]); db.add(c); db.commit()
        assert S.standing(db, db.get(M.Conv, g)) and GC._end_if_empty(db, c) is False and c.ended_at is None
        cid = c.id
    assert client.get(f"/conv/{g}/voice-room", headers=riya).json()["callId"] == cid
    client.put(f"/conv/{g}/voice-room", headers=riya, json={"on": False})
    with SessionLocal() as db:
        c = db.get(GroupCall, cid); assert GC._end_if_empty(db, c) is True; db.commit()


def test_the_talk_room_says_who_is_in_and_never_names_somebody_blocked(client, riya, admin, g):
    import time
    from app import group_calls as GC
    from app.models_group_calls import GroupCall
    set_features(client, admin, voiceRooms=True); client.put(f"/conv/{g}/voice-room", headers=riya, json={"on": True}); now = int(time.time() * 1000)
    with SessionLocal() as db:
        c = GroupCall(conv_id=g, started_by="usr_riya", media="audio", participants=[{"id": x, "joinedAt": now, "leftAt": None} for x in ("usr_riya", "u1")]); db.add(c); db.commit(); cid = c.id
    u2 = login(client, "u2@demo.vibeloop.app"); room = lambda: client.get(f"/conv/{g}/voice-room", headers=u2).json()   # noqa: E731
    r = room(); assert r["inRoom"] == ["usr_riya", "u1"] and [(p["id"], p["host"]) for p in r["people"]] == [("usr_riya", True), ("u1", False)] and set(r["people"][0]) == {"id", "name", "hue", "avatar", "host"}
    with SessionLocal() as db:
        st = GC._state(db, db.get(GroupCall, cid), "u2"); assert st["room"] is True and [p["host"] for p in st["participants"]] == [True, False]
        db.add(M.Edge(user_id="u1", target="u2", kind="block")); db.commit()
    try: r = room(); assert r["inRoom"] == ["usr_riya"] and [p["id"] for p in r["people"]] == ["usr_riya"]
    finally:
        with SessionLocal() as db:
            for e in db.query(M.Edge).filter_by(user_id="u1", target="u2", kind="block"): db.delete(e)
            db.get(GroupCall, cid).ended_at = now; db.commit()
    client.put(f"/conv/{g}/voice-room", headers=riya, json={"on": False})
    with SessionLocal() as db: assert "room" not in GC._state(db, db.get(GroupCall, cid), "u2")


def test_the_club_page_names_the_talk_room_only_as_its_people_wish(client, riya, admin, g):
    """Members of the group only; whoever waits for erasure or is suspended is not named or counted; a private account is named; a hidden Hush photo stays hidden, its Glow one too."""
    import time
    from app.models_group_calls import GroupCall
    set_features(client, admin, voiceRooms=True, communityGroups=True, publicGroups=True); client.put(f"/conv/{g}/voice-room", headers=riya, json={"on": True}); now = int(time.time() * 1000)
    t = client.post("/towns", headers=riya, json={"name": "Talk club"}).json()["id"]; assert client.put(f"/conv/{g}/community", headers=riya, json={"townId": t}).status_code == 200
    client.put(f"/conv/{g}/visibility", headers=riya, json={"visibility": "public", "category": "friends"}); u2, u5 = (login(client, f"{x}@demo.vibeloop.app") for x in ("u2", "u5"))
    row = lambda h: next(x for x in client.get(f"/towns/{t}/groups", headers=h).json()["items"] if x["id"] == g)   # noqa: E731
    with SessionLocal() as db:
        c = GroupCall(conv_id=g, started_by="usr_riya", media="audio", participants=[{"id": x, "joinedAt": now, "leftAt": None} for x in ("usr_riya", "u1")]); db.add(c); db.commit(); cid = c.id
        p = db.get(M.User, "u1"); was = {k: getattr(p, k) for k in ("settings", "profile", "suspended", "avatar_chat", "avatar_social")}

    shown = lambda rule: {**(was["settings"] or {}), "hush": {**((was["settings"] or {}).get("hush") or {}), "photoVisibility": rule}}   # noqa: E731

    def u1(**kw):
        with SessionLocal() as db:
            p = db.get(M.User, "u1")
            for k, v in {**was, **kw}.items(): setattr(p, k, v)
            db.commit()
    names = lambda h: [x["id"] for x in row(h)["talk"]["people"]]   # noqa: E731
    try:
        assert names(u2) == ["usr_riya", "u1"] and "talk" not in row(u5)      # somebody outside the group sees the group, not who is in its room
        for kw in ({"settings": {**(was["settings"] or {}), "deleteAt": 2**45}}, {"settings": {**(was["settings"] or {}), "deletedAt": 1}}, {"suspended": True}):
            u1(**kw); assert names(u2) == ["usr_riya"] and row(u2)["talk"]["n"] == 1, kw
            assert client.get(f"/conv/{g}/voice-room", headers=u2).json()["inRoom"] == ["usr_riya"], kw
        u1(profile={**(was["profile"] or {}), "social_private": True}); assert names(u2) == ["usr_riya", "u1"]
        pics = {"avatar_chat": "/media/hush.jpg", "avatar_social": "/media/glow.jpg"}; pic = lambda: row(u2)["talk"]["people"][1]["avatar"]   # noqa: E731
        u1(**pics, settings=shown("everyone")); assert "hush.jpg" in pic()
        u1(**pics, settings=shown("nobody")); assert pic() is None
    finally:
        u1()
        with SessionLocal() as db: db.get(GroupCall, cid).ended_at = now; db.commit()
        client.put(f"/conv/{g}/community", headers=riya, json={"townId": None}); client.put(f"/conv/{g}/visibility", headers=riya, json={"visibility": "private"})
        client.put(f"/conv/{g}/voice-room", headers=riya, json={"on": False}); set_features(client, admin, communityGroups=False, publicGroups=False)


def test_on_a_stage_only_speakers_may_send(client, riya, admin, g):
    from app import group_call_rooms as R
    from app.models_group_calls import GroupCall
    with SessionLocal() as db:
        c = GroupCall(conv_id=g, started_by="usr_riya", media="audio", participants=[{"id": i, "joinedAt": 1, "leftAt": None} for i in ("usr_riya", "u1", "u2")]); db.add(c); db.commit(); cid = c.id
    set_features(client, admin, groupCallRooms=True)
    assert client.put(f"/calls/group/{cid}/stage", headers=riya, json={"on": True}).status_code == 403          # groupStage off
    set_features(client, admin, groupStage=True)
    assert client.put(f"/calls/group/{cid}/stage", headers=login(client, "u1@demo.vibeloop.app"), json={"on": True}).status_code == 403   # host only
    assert client.put(f"/calls/group/{cid}/stage", headers=riya, json={"on": True, "speakers": ["u3"]}).status_code == 400   # not a member
    assert client.put(f"/calls/group/{cid}/stage", headers=riya, json={"on": True, "speakers": ["u1"]}).json()["speakers"] == ["usr_riya", "u1"]
    with SessionLocal() as db:
        d = R.state(db, cid)
        assert R.perms(d, "u1")["mic"] and R.perms(d, "usr_riya")["mic"] and R.perms(d, "u2") == {"mic": False, "cam": False, "screen": False}
    assert client.get(f"/calls/group/{cid}/stage", headers=login(client, "u2@demo.vibeloop.app")).json()["speaking"] is False
    client.put(f"/calls/group/{cid}/stage", headers=riya, json={"on": False})
    with SessionLocal() as db: assert R.perms(R.state(db, cid), "u2")["mic"] is True
    set_features(client, admin, groupCallRooms=False)


def test_a_boost_needs_the_entitlement_counts_while_it_lasts_and_gives_more_topics(client, riya, admin, g):
    from app import entitlements as E
    assert client.post(f"/conv/{g}/boost", headers=riya).status_code == 403      # switch off
    set_features(client, admin, groupBoost=True, groupTopics=True); u1 = login(client, "u1@demo.vibeloop.app")
    assert client.post(f"/conv/{g}/boost", headers=u1).status_code == 402        # no plan, no grant: nothing to boost with (payments stay off)
    with SessionLocal() as db:
        for i in ("usr_riya", "u1"): E.grant(db, i, "community_boost", f"ord_r164_{i}", None, "admin")
        db.commit()
    try:
        client.post(f"/conv/{g}/boost", headers=riya); r = client.post(f"/conv/{g}/boost", headers=u1).json()
        assert r["boosts"] == 2 and r["level"] == 1
        many = [{"id": f"t{i}", "name": f"T{i}"} for i in range(110)]
        assert client.put(f"/conv/{g}/topics", headers=riya, json={"topics": many}).status_code == 200      # 100 + 25 at level 1
        assert client.put(f"/conv/{g}/topics", headers=riya, json={"topics": many + [{"id": f"x{i}", "name": "x"} for i in range(20)]}).status_code == 400
        with SessionLocal() as db: E.revoke(db, "u1", "community_boost", "ord_r164_u1"); db.commit()
        assert client.get(f"/conv/{g}/boost", headers=riya).json()["boosts"] == 1      # the entitlement ended: it stops counting
        assert client.delete(f"/conv/{g}/boost", headers=riya).json()["boosts"] <= 1
    finally:
        with SessionLocal() as db:
            for i in ("usr_riya", "u1"):
                for ns, k in (("ent", i), ("groupBoostOf", i)):
                    if (x := db.get(M.KV, (ns, k))): db.delete(x)
            if (x := db.get(M.KV, ("groupBoost", g))): db.delete(x)
            db.commit()


def test_a_nickname_is_per_group_and_for_its_members(client, riya, admin, g):
    u1 = login(client, "u1@demo.vibeloop.app")
    assert client.put(f"/conv/{g}/nickname", headers=u1, json={"nickname": "Captain"}).status_code == 403
    set_features(client, admin, groupNicknames=True)
    assert client.put(f"/conv/{g}/nickname", headers=u1, json={"nickname": "x" * 40}).status_code == 400
    assert client.put(f"/conv/{g}/nickname", headers=u1, json={"nickname": "  Captain   Cool "}).json() == {"nickname": "Captain Cool"}
    assert client.get(f"/conv/{g}/nicknames?ids=u1,u2,stranger", headers=riya).json() == {"items": {"u1": "Captain Cool"}}
    assert client.get(f"/conv/{g}/nicknames?ids=u1", headers=login(client, "u3@demo.vibeloop.app")).status_code in (403, 404)
    assert client.put(f"/conv/{g}/nickname", headers=u1, json={"nickname": None}).json() == {"nickname": None}
    assert client.get(f"/conv/{g}/nicknames?ids=u1", headers=riya).json() == {"items": {}}


def test_a_bot_stops_with_its_owner_and_never_writes_into_an_encrypted_group(client, riya, admin, g):
    set_features(client, admin, groupBots=True); u1 = login(client, "u1@demo.vibeloop.app")
    b = client.post("/bots", headers=u1, json={"name": "Watcher"}).json(); hdr = {"Authorization": f"Bot {b['token']}"}
    client.put(f"/conv/{g}/bots/{b['id']}", headers=riya, json={"on": True})
    assert client.post("/bot/send", headers=hdr, json={"convId": g, "text": 5}).status_code == 422
    assert client.post("/bot/send", headers=hdr, json={"convId": g, "text": "ok"}).status_code == 200
    with SessionLocal() as db: db.get(M.User, "u1").suspended = True; db.commit()
    try: assert client.post("/bot/send", headers=hdr, json={"convId": g, "text": "still?"}).status_code == 403
    finally:
        with SessionLocal() as db: db.get(M.User, "u1").suspended = False; db.commit()
    with SessionLocal() as db:
        c = db.get(M.Conv, g); st = dict(c.state or {}); st["_g"] = {**(st.get("_g") or {}), "sealedAt": 1}; c.state = st; db.commit()
    assert client.post("/bot/send", headers=hdr, json={"convId": g, "text": "secret"}).status_code == 409
    with SessionLocal() as db:
        c = db.get(M.Conv, g); st = dict(c.state or {}); st["_g"] = {k: v for k, v in (st.get("_g") or {}).items() if k != "sealedAt"}; c.state = st; db.commit()
    client.delete(f"/bots/{b['id']}", headers=u1)


def test_a_group_sealed_before_the_mark_existed_is_found_once(client, riya, admin, g):
    set_features(client, admin, groupBots=True); u1 = login(client, "u1@demo.vibeloop.app")
    b = client.post("/bots", headers=u1, json={"name": "Old"}).json(); hdr = {"Authorization": f"Bot {b['token']}"}
    client.put(f"/conv/{g}/bots/{b['id']}", headers=riya, json={"on": True})
    with SessionLocal() as db:
        c = db.get(M.Conv, g); st = dict(c.state or {}); st["_g"] = {k: v for k, v in (st.get("_g") or {}).items() if k not in ("sealedAt", "sealChecked")}; c.state = st
        db.add(M.ChatMsg(conv_id=g, sender="usr_riya", kind="text", text="[encrypted]", enc={"v": 3, "megolm": {}})); db.commit()
    try:
        assert client.post("/bot/send", headers=hdr, json={"convId": g, "text": "hi"}).status_code == 409
        with SessionLocal() as db: assert (db.get(M.Conv, g).state["_g"]).get("sealedAt")
        assert client.put(f"/conv/{g}/bots/{b['id']}", headers=riya, json={"on": True}).status_code == 409
    finally:
        with SessionLocal() as db:
            for m in db.query(M.ChatMsg).filter(M.ChatMsg.conv_id == g, M.ChatMsg.enc.is_not(None)): db.delete(m)
            c = db.get(M.Conv, g); st = dict(c.state or {}); st["_g"] = {k: v for k, v in (st.get("_g") or {}).items() if k not in ("sealedAt", "sealChecked")}; c.state = st; db.commit()
        client.delete(f"/bots/{b['id']}", headers=u1)
