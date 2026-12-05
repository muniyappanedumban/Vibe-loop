"""#97 Glow Live: switch, media-server plug, tokens (format + grants), audience, blocks, teens, comments, end, emergency stop."""
import jwt
from app import routes_live as L, models as M
from app.db import SessionLocal
from app.security import make_access
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # adults' features; the seed's people have no date

CFG = {"url": "wss://live.example.test", "apiKey": "APIkey123", "apiSecret": "s" * 32}

def person(uid, teen=False):
    with SessionLocal() as db:
        db.merge(M.User(id=uid, email=f"{uid}@t.example", handle=f"@{uid}", name=uid, role="user", password_hash="!x", hue=10, profile={"teen": True} if teen else {"birthDate": "1995-01-01", "teen": False}))
        db.commit(); return {"Authorization": f"Bearer {make_access(db.get(M.User, uid))}"}

def on(c, admin, plug=True):
    assert c.put("/admin/config/base", headers=admin, json={"screens": {"Live": True}}).status_code == 200
    if plug: assert c.put("/admin/integrations", headers=admin, json={"livekit": CFG}).status_code == 200

def test_off_and_no_server(client, admin, riya):
    assert client.post("/live", json={"title": "Hello live"}, headers=riya).status_code == 403
    on(client, admin, plug=False)
    assert client.post("/live", json={"title": "Hello live"}, headers=riya).status_code == 503   # never fakes a broadcast

def test_tokens_audience_comments_end(client, admin, riya, monkeypatch):
    on(client, admin); closed = []
    monkeypatch.setattr(L, "close_room", lambda cfg, room: closed.append(room) or True)
    s = client.post("/live", json={"title": "Chai talk", "audience": "everyone"}, headers=riya).json()
    tok = jwt.decode(s["token"], CFG["apiSecret"], algorithms=["HS256"])
    assert tok["iss"] == CFG["apiKey"] and tok["video"]["room"] == f"live_{s['id']}" and tok["video"]["canPublish"] is True and tok["exp"] - tok["nbf"] <= 7200
    assert client.post("/live", json={"title": "Second one"}, headers=riya).status_code == 409
    v = person("usr_live_v")
    j = client.post(f"/live/{s['id']}/join", headers=v).json()
    assert jwt.decode(j["token"], CFG["apiSecret"], algorithms=["HS256"])["video"]["canPublish"] is False
    assert s["id"] in [x["id"] for x in client.get("/live", headers=v).json()]
    assert client.post(f"/live/{s['id']}/comments", json={"text": "Hi!"}, headers=v).status_code == 200
    assert [c["text"] for c in client.get(f"/live/{s['id']}/comments", headers=riya).json()] == ["Hi!"]
    assert client.post(f"/live/{s['id']}/viewers", json={"viewers": 12}, headers=v).status_code == 403
    assert client.post(f"/live/{s['id']}/viewers", json={"viewers": 12}, headers=riya).json()["peakViewers"] == 12
    assert client.post(f"/live/{s['id']}/end", headers=v).status_code == 403
    e = client.post(f"/live/{s['id']}/end", headers=riya).json(); assert e["status"] == "ended" and e["roomClosed"] and closed == [f"live_{s['id']}"]
    assert client.post(f"/live/{s['id']}/join", headers=v).status_code == 410

def test_followers_only_blocks_teens_and_emergency_stop(client, admin, riya, monkeypatch):
    on(client, admin); monkeypatch.setattr(L, "close_room", lambda cfg, room: True)
    assert client.post("/live", json={"title": "Teen live"}, headers=person("usr_live_t", teen=True)).status_code == 403
    s = client.post("/live", json={"title": "Fans only", "audience": "followers"}, headers=riya).json()
    v = person("usr_live_f")
    assert client.post(f"/live/{s['id']}/join", headers=v).status_code == 403
    with SessionLocal() as db: db.add(M.Edge(user_id="usr_live_f", kind="follow", target="usr_riya")); db.commit()
    assert client.post(f"/live/{s['id']}/join", headers=v).status_code == 200
    with SessionLocal() as db: db.add(M.Edge(user_id="usr_riya", kind="block", target="usr_live_f")); db.commit()
    assert client.post(f"/live/{s['id']}/join", headers=v).status_code == 404
    assert client.post(f"/admin/live/{s['id']}/stop", json={"reason": "unsafe content"}, headers=riya).status_code == 403
    with SessionLocal() as db: db.add(M.SpamFlag(user_id="usr_riya", kind="test")); db.commit()
    now = next(x for x in client.get("/admin/live", headers=admin).json() if x["id"] == s["id"]); assert "open spam or fraud flag" in now["reasons"] and now["host"]["handle"]
    st = client.post(f"/admin/live/{s['id']}/stop", json={"reason": "unsafe content"}, headers=admin).json(); assert st["status"] == "stopped"
    assert s["id"] in [x["id"] for x in client.get("/admin/live?status=stopped", headers=admin).json()]

def test_close_room_calls_the_media_server(monkeypatch):
    seen = {}
    class R: status_code = 200
    def post(url, json, timeout, headers): seen.update(url=url, body=json, auth=headers["Authorization"]); return R()
    import httpx; monkeypatch.setattr(httpx, "post", post)
    from app import safe_links      # R162 checks where the media server is; live.example.test is a test name that resolves nowhere, so this test stubs only that look-up
    monkeypatch.setattr(safe_links, "outbound_problem", lambda url, **k: None if "live.example.test" in url else "not the test server")
    assert L.close_room(CFG, "live_x") is True
    assert seen["url"] == "https://live.example.test/twirp/livekit.RoomService/DeleteRoom" and seen["body"] == {"room": "live_x"}
    assert jwt.decode(seen["auth"][7:], CFG["apiSecret"], algorithms=["HS256"])["video"]["roomAdmin"] is True


def test_live_reactions(client, admin, riya, monkeypatch):
    """EM-13-078: fixed set, running totals, per-viewer rate limit, ended/blocked refused."""
    on(client, admin); monkeypatch.setattr(L, "close_room", lambda cfg, room: True)
    from app.ratelimit import limiter; limiter.reset()
    s = client.post("/live", json={"title": "React test"}, headers=riya).json()
    v = person("usr_live_r")
    for k in ("heart", "heart", "fire"): r = client.post(f"/live/{s['id']}/reactions", json={"key": k}, headers=v)
    assert r.json()["totals"]["heart"] == 2 and r.json()["totals"]["fire"] == 1
    assert client.post(f"/live/{s['id']}/reactions", json={"key": "poop"}, headers=v).status_code == 422
    codes = [client.post(f"/live/{s['id']}/reactions", json={"key": "clap"}, headers=v).status_code for _ in range(25)]
    assert 429 in codes                                                  # flood stopped
    assert client.get(f"/live/{s['id']}/reactions", headers=riya).json()["totals"]["clap"] == codes.count(200)
    client.post(f"/live/{s['id']}/end", headers=riya)
    assert client.post(f"/live/{s['id']}/reactions", json={"key": "wow"}, headers=v).status_code == 410


def test_live_replay(client, admin, riya, monkeypatch):
    """EM-13-085: host publishes own recording of an ended live as a Flick; others, live, stopped and foreign media refused."""
    on(client, admin); monkeypatch.setattr(L, "close_room", lambda cfg, room: True)
    from app.ratelimit import limiter; limiter.reset()
    s = client.post("/live", json={"title": "Replay test"}, headers=riya).json()
    with SessionLocal() as db:
        db.add_all([M.MediaFile(id="lvrep1", owner_id="usr_riya", mime="video/mp4", size=10, kind="video", duration_sec=20),
                    M.MediaFile(id="lvrep2", owner_id="usr_admin" if db.get(M.User, "usr_admin") else "usr_riya", mime="image/jpeg", size=10, kind="image")]); db.commit()
    url = "/media/lvrep1.mp4"
    assert client.post(f"/live/{s['id']}/replay", json={"mediaUrl": url}, headers=riya).status_code == 409      # still live
    client.post(f"/live/{s['id']}/end", headers=riya)
    assert client.post(f"/live/{s['id']}/replay", json={"mediaUrl": url}, headers=person("usr_live_x")).status_code == 403
    assert client.post(f"/live/{s['id']}/replay", json={"mediaUrl": "/media/lvrep2.jpg"}, headers=riya).status_code == 400
    r = client.post(f"/live/{s['id']}/replay", json={"mediaUrl": url}, headers=riya); assert r.status_code == 200, r.text
    pid = r.json()["postId"]
    assert client.post(f"/live/{s['id']}/replay", json={"mediaUrl": url}, headers=riya).json()["postId"] == pid   # idempotent
    with SessionLocal() as db: p = db.get(M.Post, pid); assert p.author_id == "usr_riya" and p.kind == "motion" and p.audience == "public"
    assert client.get(f"/live/{s['id']}/replay", headers=person("usr_live_y")).json()["postId"] == pid


def test_live_questions_and_vote(client, admin, riya, monkeypatch):
    """SOC-095 questions (ask, upvote toggle, host answers/hides, rate limit) + SOC-096 vote (one ballot, close, replace)."""
    on(client, admin); monkeypatch.setattr(L, "close_room", lambda cfg, room: True)
    from app.ratelimit import limiter; limiter.reset()
    s = client.post("/live", json={"title": "Q and vote"}, headers=riya).json(); lid = s["id"]
    a, b = person("usr_lq_a"), person("usr_lq_b")
    assert client.post(f"/live/{lid}/questions", json={"text": "Host asks?"}, headers=riya).status_code == 400
    q1 = client.post(f"/live/{lid}/questions", json={"text": "Which camera?"}, headers=a).json()[0]["id"]
    q2 = [q for q in client.post(f"/live/{lid}/questions", json={"text": "Next episode when?"}, headers=b).json() if q["mine"]][0]["id"]
    assert client.post(f"/live/{lid}/questions/{q1}/upvote", headers=a).status_code == 400            # own question
    top = client.post(f"/live/{lid}/questions/{q2}/upvote", headers=a).json()[0]; assert top["id"] == q2 and top["votes"] == 1
    assert client.post(f"/live/{lid}/questions/{q2}/upvote", headers=a).json()[0]["votes"] in (0,)    # toggle off
    assert client.post(f"/live/{lid}/questions/{q1}", json={"action": "answered"}, headers=a).status_code == 403
    out = client.post(f"/live/{lid}/questions/{q1}", json={"action": "answered"}, headers=riya).json(); assert out[-1]["id"] == q1 and out[-1]["answered"]
    assert len(client.post(f"/live/{lid}/questions/{q2}", json={"action": "hide"}, headers=riya).json()) == 1
    codes = [client.post(f"/live/{lid}/questions", json={"text": f"spam {i}"}, headers=b).status_code for i in range(4)]
    assert 429 in codes
    # vote
    assert client.post(f"/live/{lid}/vote", json={"question": "Next?", "options": ["A", "B"]}, headers=a).status_code == 403
    assert client.post(f"/live/{lid}/vote", json={"question": "Next?", "options": ["A", "a"]}, headers=riya).status_code == 400
    vt = client.post(f"/live/{lid}/vote", json={"question": "Next topic?", "options": ["Food", "Travel", "Tech"]}, headers=riya).json()
    r = client.post(f"/live/{lid}/vote/{vt['id']}", json={"option": 1}, headers=a).json(); assert r["options"][1]["votes"] == 1 and r["myChoice"] == 1
    assert client.post(f"/live/{lid}/vote/{vt['id']}", json={"option": 0}, headers=a).status_code == 409   # one ballot
    assert client.post(f"/live/{lid}/vote/{vt['id']}", json={"option": 3}, headers=b).status_code == 400
    client.post(f"/live/{lid}/vote/{vt['id']}/close", headers=riya)
    assert client.post(f"/live/{lid}/vote/{vt['id']}", json={"option": 0}, headers=b).status_code == 409
    assert client.get(f"/live/{lid}/vote", headers=b).json()["vote"]["total"] == 1
    vt2 = client.post(f"/live/{lid}/vote", json={"question": "Again?", "options": ["Yes", "No"]}, headers=riya).json()
    assert client.post(f"/live/{lid}/vote/{vt['id']}", json={"option": 0}, headers=b).status_code == 404     # old vote replaced
    assert client.get(f"/live/{lid}/vote", headers=b).json()["vote"]["id"] == vt2["id"]
    qs = client.get(f"/live/{lid}/questions", headers=b).json()
    assert qs and all("by" not in q and q["author"]["handle"] in ("@usr_lq_a", "@usr_lq_b") for q in qs)   # no raw user ids


def test_audio_room(client, admin, riya, monkeypatch):
    """SOC-098: audio-only live; host token may publish microphone only; video lives unchanged."""
    on(client, admin); monkeypatch.setattr(L, "close_room", lambda cfg, room: True)
    from app.ratelimit import limiter; limiter.reset()
    s = client.post("/live", json={"title": "Chai talk", "mode": "audio"}, headers=riya).json()
    assert s["mode"] == "audio"
    g = jwt.decode(s["token"], options={"verify_signature": False})["video"]; assert g["canPublishSources"] == ["microphone"]
    v = client.post(f"/live/{s['id']}/join", headers=person("usr_ar_v")).json()
    assert v["mode"] == "audio" and not jwt.decode(v["token"], options={"verify_signature": False})["video"]["canPublish"]
    client.post(f"/live/{s['id']}/end", headers=riya)
    s2 = client.post("/live", json={"title": "Video one"}, headers=riya).json()
    assert s2["mode"] == "video" and "canPublishSources" not in jwt.decode(s2["token"], options={"verify_signature": False})["video"]


def test_live_shield_and_guests(client, admin, riya, monkeypatch):
    """SOC-100: host removes a viewer (can't rejoin/comment/react), word filter; SOC-092: up to 3 adult guests can publish."""
    on(client, admin); monkeypatch.setattr(L, "close_room", lambda cfg, room: True)
    dropped = []; monkeypatch.setattr(L, "remove_participant", lambda cfg, room, ident: dropped.append(ident) or True)
    from app.ratelimit import limiter; limiter.reset()
    lid = client.post("/live", json={"title": "Shield test"}, headers=riya).json()["id"]
    a, b, kid = person("usr_ls_a"), person("usr_ls_b"), person("usr_ls_kid", teen=True)
    tok = lambda h: jwt.decode(client.post(f"/live/{lid}/join", headers=h).json()["token"], options={"verify_signature": False})["video"]["canPublish"]
    assert tok(a) is False
    assert client.post(f"/live/{lid}/guests", json={"handle": "@usr_ls_a"}, headers=b).status_code == 403
    assert client.post(f"/live/{lid}/guests", json={"handle": "@usr_ls_kid"}, headers=riya).status_code == 403
    assert client.post(f"/live/{lid}/guests", json={"handle": "@usr_ls_a"}, headers=riya).json()["guests"] == ["@usr_ls_a"]
    assert tok(a) is True
    client.post(f"/live/{lid}/guests", json={"handle": "@usr_ls_a", "on": False}, headers=riya)
    assert tok(a) is False and "usr_ls_a" in dropped
    # word filter
    client.put(f"/live/{lid}/filter", json={"words": ["Spoiler", " x "]}, headers=riya)
    assert client.post(f"/live/{lid}/comments", json={"text": "big SPOILER ahead"}, headers=b).status_code == 400
    assert client.post(f"/live/{lid}/comments", json={"text": "great live"}, headers=b).status_code == 200
    # remove
    sh = client.post(f"/live/{lid}/remove", json={"handle": "usr_ls_b"}, headers=riya).json(); assert sh["removed"] == ["@usr_ls_b"]
    assert "usr_ls_b" in dropped
    assert client.post(f"/live/{lid}/join", headers=b).status_code == 403
    assert client.post(f"/live/{lid}/comments", json={"text": "back"}, headers=b).status_code == 403
    assert client.post(f"/live/{lid}/reactions", json={"key": "heart"}, headers=b).status_code == 403
    assert client.post(f"/live/{lid}/guests", json={"handle": "@usr_ls_b"}, headers=riya).status_code == 409
    client.post(f"/live/{lid}/unremove", json={"handle": "@usr_ls_b"}, headers=riya)
    assert client.post(f"/live/{lid}/join", headers=b).status_code == 200
    assert client.get(f"/live/{lid}/shield", headers=riya).json()["words"] == ["spoiler"]
    assert client.get(f"/live/{lid}/shield", headers=a).status_code == 403


def test_live_moderators_and_analytics(client, admin, riya, monkeypatch):
    """EM-13-080 moderators: host assigns; mod removes viewers, edits filter, hides questions, deletes comments; can't
    remove the host/another mod or assign mods. EM-13-086 analytics: host-only numbers for the live."""
    on(client, admin); monkeypatch.setattr(L, "close_room", lambda cfg, room: True); monkeypatch.setattr(L, "remove_participant", lambda *a: True)
    from app.ratelimit import limiter; limiter.reset()
    lid = client.post("/live", json={"title": "Mods test"}, headers=riya).json()["id"]
    mod, mod2, v = person("usr_lm_m"), person("usr_lm_m2"), person("usr_lm_v")
    assert client.post(f"/live/{lid}/mods", json={"handle": "@usr_lm_v"}, headers=mod).status_code == 403   # not the host
    assert client.post(f"/live/{lid}/mods", json={"handle": "@usr_lm_m"}, headers=riya).json()["mods"] == ["@usr_lm_m"]
    client.post(f"/live/{lid}/mods", json={"handle": "@usr_lm_m2"}, headers=riya)
    assert client.post(f"/live/{lid}/mods", json={"handle": "@usr_lm_v"}, headers=mod).status_code == 403   # mods can't assign
    c = client.post(f"/live/{lid}/comments", json={"text": "hello all"}, headers=v).json()
    mine = [x["mine"] for x in client.get(f"/live/{lid}/comments", headers=v).json()]; assert mine == [True]
    assert [x["mine"] for x in client.get(f"/live/{lid}/comments", headers=mod).json()] == [False]
    c2 = client.post(f"/live/{lid}/comments", json={"text": "oops typo"}, headers=v).json()
    assert client.delete(f"/live/{lid}/comments/{c2['id']}", headers=v).json() == {"ok": True}           # writer deletes own
    q = client.post(f"/live/{lid}/questions", json={"text": "Mod can hide?"}, headers=v).json()[0]["id"]
    client.post(f"/live/{lid}/reactions", json={"key": "fire"}, headers=v)
    assert client.post(f"/live/{lid}/questions/{q}", json={"action": "answered"}, headers=mod).status_code == 200
    assert client.delete(f"/live/{lid}/comments/{c['id']}", headers=person("usr_lm_x")).status_code == 403
    assert client.delete(f"/live/{lid}/comments/{c['id']}", headers=mod).json() == {"ok": True}
    assert client.put(f"/live/{lid}/filter", json={"words": ["spam"]}, headers=mod).status_code == 200
    assert client.post(f"/live/{lid}/remove", json={"handle": "@riya.makes"}, headers=mod).status_code == 403
    assert client.post(f"/live/{lid}/remove", json={"handle": "@usr_lm_m2"}, headers=mod).status_code == 403
    assert client.post(f"/live/{lid}/remove", json={"handle": "@usr_lm_v"}, headers=mod).json()["removed"] == ["@usr_lm_v"]
    assert client.get(f"/live/{lid}/shield", headers=mod).status_code == 200
    assert client.post(f"/live/{lid}/end", headers=mod).status_code == 403                                   # only host ends
    client.post(f"/live/{lid}/mods", json={"handle": "@usr_lm_m", "on": False}, headers=riya)
    assert client.put(f"/live/{lid}/filter", json={"words": []}, headers=mod).status_code == 403
    assert client.get(f"/live/{lid}/analytics", headers=mod2).status_code == 403
    a = client.get(f"/live/{lid}/analytics", headers=riya).json()
    assert a["comments"] == 0 and a["reactionsTotal"] == 1 and a["questions"] == {"asked": 1, "answered": 1, "upvotes": 0}
    assert a["removed"] == 1 and a["moderators"] == 1 and a["status"] == "live" and a["durationSec"] >= 0


def test_room_token_sources():
    """Shared signer: sources limit what a publisher may send; audio rooms can't gain a camera; unknown source refused."""
    cfg = {"apiKey": "k", "apiSecret": "s" * 32, "url": "wss://x"}
    g = lambda **k: jwt.decode(L.room_token(cfg, k.pop("room", "grp_1"), "u", "U", True, **k), options={"verify_signature": False})["video"]
    assert "canPublishSources" not in g()
    t = jwt.decode(L.room_token(cfg, "grp_1", "u", "U", True), options={"verify_signature": False}); assert t["exp"] - t["nbf"] <= 600      # removed people can't come back for hours
    assert g(sources=["microphone", "screen_share"])["canPublishSources"] == ["microphone", "screen_share"]
    assert g(room=L.AUDIO_PREFIX + "x", sources=["camera", "microphone"])["canPublishSources"] == ["microphone"]
    import pytest
    with pytest.raises(ValueError): g(sources=["keylogger"])
