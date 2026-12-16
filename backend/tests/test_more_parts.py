"""Ten more parts people know from other apps (more_chat, more_glow): OFF by default, off per person, and each with its one risk tested."""
import pytest
from app import models as M, more_chat as C, more_glow as G
from app.db import SessionLocal
from app.models_sounds import Sound
from tests.test_ad_creatives import PNG
from tests.test_social_more import apart, upload, who
from app import config
from app.cache import cache
from app.config_resolver import BASE
pytestmark = pytest.mark.usefixtures("dated")
ALL = (*C.SWITCHES, *G.SWITCHES)

@pytest.fixture
def sw(client, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    put = lambda k, v: (monkeypatch.setitem(BASE["features"], k, v), cache.clear())
    for k in (*ALL, "sounds", "storyViewers", "chatExport", "chatDownloads"): put(k, True)
    yield put
    cache.clear()

def dm(c, h, uid): return c.post("/conv", headers=h, json={"members": [uid]})
def say(c, h, cid, text="hello", **k): return c.post(f"/conv/{cid}/messages", headers=h, json={"text": text, **k})
def post(c, h, **k): return c.post("/posts", headers=h, json={"kind": "thought", "text": "Filter coffee at 6", "audience": "public", **k}).json()["id"]

def test_off_and_each_person_may_switch_it_off(client, riya):
    from app.feature_center import USER_OFF
    assert all(BASE["features"][k] is False for k in ALL) and set(ALL) - {"newParts"} <= USER_OFF
    for p in ("/me/files/all", "/me/message-key", "/me/post-alerts", "/me/deleted-posts", "/me/story-hidden", "/me/new-parts"): assert client.get(p, headers=riya).status_code == 404, p
    assert client.put("/me/message-key", headers=riya).status_code == 404

def test_all_files(client, riya, sw):
    ha, a = who(client, 1); apart("usr_riya", a, friends=True); cid = dm(client, riya, a).json()["id"]; url = upload(client, riya)
    m = say(client, riya, cid, "", kind="file", attachment={"url": url, "name": "coffee.png"}); assert m.status_code == 200, m.text
    link = say(client, ha, cid, "look https://loopvib.example/menu").json()["id"]
    got = client.get("/me/files/all?sort=big", headers=ha).json()["items"]; mine = next(x for x in got if x["id"] == m.json()["id"])
    assert mine["attachment"]["name"] == "a.png" and client.get(mine["attachment"]["url"]).status_code == 200 and client.get(url).status_code != 200
    assert [x["id"] for x in client.get("/me/files/all?kind=links", headers=riya).json()["items"]][0] == link
    assert client.get("/me/files/all?q=a.png", headers=ha).json()["items"] and not client.get("/me/files/all?q=zzzz", headers=ha).json()["items"]
    hb, _b = who(client, 2); assert not any(x["id"] == m.json()["id"] for x in client.get("/me/files/all", headers=hb).json()["items"])      # not their chat
    assert client.post("/me/files/all/delete", headers=hb, json={"ids": [m.json()["id"]]}).json() == {"deleted": 0}
    assert client.post("/me/files/all/delete", headers=ha, json={"ids": [m.json()["id"]]}).json() == {"deleted": 1}
    there = lambda h: any(x["id"] == m.json()["id"] for x in client.get("/me/files/all", headers=h).json()["items"])
    assert not there(ha) and there(riya)      # for me only

def test_private_chat(client, riya, sw):
    ha, a = who(client, 1); hb, b = who(client, 2); apart("usr_riya", a, friends=True); apart(a, b, friends=True); cid = dm(client, riya, a).json()["id"]; other = dm(client, ha, b).json()["id"]
    mid = say(client, riya, cid).json()["id"]; assert client.post(f"/messages/{mid}/forward", headers=ha, json={"convId": other}).status_code == 200
    assert client.put(f"/conv/{cid}/private", headers=hb, json={"on": True}).status_code == 404
    assert client.put(f"/conv/{cid}/private", headers=riya, json={"on": True}).json()["privateMode"]["mine"] is True
    seen = next(c for c in client.get("/conv", headers=ha).json() if c["id"] == cid); assert seen["privateMode"]["mine"] is False and "Keep this chat private" in seen["last"]["text"]
    assert client.post(f"/messages/{mid}/forward", headers=ha, json={"convId": other}).status_code == 409 and client.get(f"/conv/{cid}/export.pdf", headers=ha).status_code == 409
    from app.rji_tools import _duet_conv
    with SessionLocal() as db: assert C.raji_out(db.get(M.Conv, cid)) and not C.raji_out(db.get(M.Conv, other))
    sw("privateChatMode", False); assert client.post(f"/messages/{mid}/forward", headers=ha, json={"convId": other}).status_code == 409      # what they agreed stays
    assert client.put(f"/conv/{cid}/private", headers=ha, json={"on": False}).json() == {} and client.post(f"/messages/{mid}/forward", headers=ha, json={"convId": other}).status_code == 200

def test_key_for_first_messages(client, riya, sw):
    ha, a = who(client, 1); hb, b = who(client, 2)
    for x in (a, b): apart("usr_riya", x)
    code = client.put("/me/message-key", headers=riya).json()["code"]; assert len(code) == 4
    r = dm(client, ha, "usr_riya"); assert r.status_code == 403 and r.json()["detail"]["code"] == "message_key", r.text
    bad = "0000" if code != "0000" else "1111"; give = lambda h, c: client.post("/people/usr_riya/message-key", headers=h, json={"code": c})
    assert [give(ha, bad).status_code for _ in range(3)] == [403, 403, 429] and give(ha, code).status_code == 429      # three wrong: a day, even with the right one
    assert give(hb, code).status_code == 200 and dm(client, hb, "usr_riya").status_code == 200
    apart("usr_riya", a, friends=True); assert dm(client, ha, "usr_riya").status_code == 200      # a friend never needs it
    client.put("/me/message-key", headers=riya); assert say(client, hb, dm(client, hb, "usr_riya").json()["id"]).status_code == 200
    client.delete("/me/message-key", headers=riya)

def test_listen_together(client, riya, sw):
    ha, a = who(client, 1); hb, _b = who(client, 2); apart("usr_riya", a, friends=True); cid = dm(client, riya, a).json()["id"]
    with SessionLocal() as db:
        for i in ("snd_one", "snd_two"): db.merge(Sound(id=i, title=i, url="/media/x.mp3", duration_sec=30, created_by="usr_riya", source="original", status="active"))
        db.commit()
    do = lambda h, what, **k: client.post(f"/conv/{cid}/listen", headers=h, json={"do": what, **k})
    assert client.get(f"/conv/{cid}/listen", headers=hb).status_code == 404 and do(hb, "join").status_code == 404 and do(riya, "add", sound="snd_none").status_code == 404
    v = do(riya, "add", sound="snd_one").json(); assert v["on"] and v["playing"] and v["joined"]; do(ha, "add", sound="snd_two")
    s = client.get(f"/conv/{cid}/listen", headers=ha).json(); assert len(s["items"]) == 2 and len(s["people"]) == 2 and s["now"] >= s["at"]
    for k, on_, off in (("settings", {"deleteAt": 2**45}, {}), ("suspended", True, False)):      # leaving or suspended: not shown as listening
        with SessionLocal() as db: x = db.get(M.User, a); setattr(x, k, on_); db.commit()
        assert [p["id"] for p in client.get(f"/conv/{cid}/listen", headers=riya).json()["people"]] == ["usr_riya"], k
        with SessionLocal() as db: setattr(db.get(M.User, a), k, off); db.commit()
    assert do(riya, "next", song=0).json()["i"] == 1 and do(ha, "next", song=0).json()["i"] == 1      # both pressed Next: one song
    assert do(ha, "pause").json()["playing"] is False and do(ha, "remove", song=0).status_code == 403
    do(riya, "leave"); assert do(ha, "leave").json()["on"] is False
    with SessionLocal() as db: assert db.get(M.KV, ("listen", cid)) is None

def test_tell_me_when_they_post(client, riya, sw):
    ha, a = who(client, 1); hb, b = who(client, 2)
    def told(uid):
        with SessionLocal() as db: return [n for n in db.query(M.Notice).filter(M.Notice.user_id == uid, M.Notice.title.contains("posted something new"))]
    def run(back=0):
        with SessionLocal() as db: G.kv_put(db, G.AL_AT, "all", {"at": M.now_ms() - 60_000}); db.commit(); return G.run_alerts(db)
    apart("usr_riya", a); apart("usr_riya", b)
    assert client.put("/people/usr_riya/post-alerts", headers=ha, json={"kinds": ["post"]}).json()["kinds"] == ["post"]
    client.put("/people/usr_riya/post-alerts", headers=hb, json={"kinds": ["live"]}); n = len(told(a))
    pid = post(client, riya); hidden = post(client, riya, audience="quiet")
    with SessionLocal() as db:
        for x in db.query(M.Post).filter(M.Post.id.in_([pid, hidden])): x.at = M.now_ms() - 5000
        db.commit()
    run(); got = told(a); assert [x.params["id"] for x in got][n:] == [pid] and not told(b)      # only what they may see, only what they asked for
    with SessionLocal() as db: assert G.run_alerts(db) == 0      # told once
    assert client.put("/people/usr_riya/post-alerts", headers=hb, json={"kinds": ["post"], "when": "day"}).status_code == 200
    with SessionLocal() as db:
        r = db.query(M.KV).filter(M.KV.ns == G.AL_DUE).one(); key = r.key.split(":", 1)[1]; db.delete(r); db.add(M.KV(ns=G.AL_DUE, key=f"{M.now_ms() - 1000}:{key}", value={}))
        k = db.get(M.KV, (G.AL, f"usr_riya:{b}")); k.value = {**k.value, "since": M.now_ms() - 60_000}; db.commit(); assert G._digests(db, M.now_ms()) == 1
        assert db.query(M.Notice).filter(M.Notice.user_id == b, M.Notice.title.contains("from Riya")).count() == 1 and db.query(M.KV).filter(M.KV.ns == G.AL_DUE).count() == 1
    sw("postAlerts", False); assert client.put("/people/usr_riya/post-alerts", headers=ha, json={"kinds": []}).status_code == 200      # stopping always works

def test_photos_from_friends(client, riya, sw):
    ha, a = who(client, 1); hb, b = who(client, 2); apart("usr_riya", a, friends=True); apart("usr_riya", b); pid = post(client, riya); path = f"/posts/{pid}/friend-photos"
    url = upload(client, ha); assert client.post(path, headers=ha, json={"url": url}).status_code == 403      # not asked for yet
    assert client.put(path, headers=ha, json={"on": True}).status_code == 404 and client.put(path, headers=riya, json={"on": True}).json() == {"open": True}
    assert client.post(path, headers=hb, json={"url": upload(client, hb)}).status_code == 403 and client.post(path, headers=ha, json={"url": upload(client, hb)}).status_code == 400
    i = client.post(path, headers=ha, json={"url": url}).json()["id"]; seen = lambda h: client.get(path, headers=h).json()["items"]
    assert not seen(hb) and seen(riya)[0]["state"] == "waiting" and client.post(f"{path}/{i}/answer", headers=hb, json={"yes": True}).status_code == 404
    client.post(f"{path}/{i}/answer", headers=riya, json={"yes": True}); x = seen(hb)[0]; assert x["by"]["id"] == a and client.get(x["url"]).status_code == 200 and client.get(url).status_code != 200
    sw("groupMediaLinks", True); assert client.get(seen(hb)[0]["url"]).status_code == 200      # group links by name: a person's own shelf is no group
    no, yes = client.delete(f"{path}/{i}", headers=hb), client.delete(f"{path}/{i}", headers=ha); assert no.status_code == 404 and yes.status_code == 200 and not seen(hb)

def test_recently_deleted(client, riya, sw):
    ha, _a = who(client, 1); pid, two, old = (post(client, riya) for _ in range(3)); mine = lambda: {x["id"] for x in client.get("/me/deleted-posts", headers=riya).json()["items"]}
    for p in (pid, two, old): client.delete(f"/posts/{p}", headers=riya)
    assert {pid, two, old} <= mine() and client.get(f"/posts/{pid}", headers=ha).status_code == 404 and client.post(f"/posts/{pid}/put-back", headers=ha).status_code == 404
    assert client.post(f"/posts/{pid}/put-back", headers=riya).status_code == 200 and client.get(f"/posts/{pid}", headers=ha).status_code == 200 and pid not in mine()
    with SessionLocal() as db: db.get(M.Post, pid).hidden = True; db.commit()      # staff hid it: deleting it now is no way to bring it back
    client.delete(f"/posts/{pid}", headers=riya); assert pid not in mine() and client.post(f"/posts/{pid}/put-back", headers=riya).status_code == 404
    assert client.post("/me/deleted-posts/empty", headers=riya, json={"ids": [two]}).json() == {"emptied": 1}
    with SessionLocal() as db:
        assert db.get(M.Post, two).text == "" and db.get(M.Post, old).text; r = db.get(M.KV, (G.DEL, old)); r.value = {**r.value, "at": M.now_ms() - 31 * G.DAY}; db.commit()
        assert G.run_empty(db) == 1; db.expire_all(); assert db.get(M.Post, old).text == "" and db.get(M.Post, old).hidden and G.run_empty(db) == 0

def test_gone_after_30_days_is_kept_also_with_the_switch_off(client, riya, sw):
    told, held, never = (post(client, riya) for _ in range(3))
    for p in (told, held): client.delete(f"/posts/{p}", headers=riya)
    sw("deletedPosts", False); client.delete(f"/posts/{never}", headers=riya)
    with SessionLocal() as db:
        for p in (told, held, never): r = db.get(M.KV, (G.DEL, p)); r.value = {**r.value, "at": M.now_ms() - 31 * G.DAY}
        db.add(M.Report(target=held, reason="x", reporter_id="usr_riya", status="open")); db.commit()
        assert G.run_empty(db) == 1; db.expire_all(); assert db.get(M.Post, told).text == "" and db.get(M.Post, held).text and db.get(M.Post, never).text
        for r in db.query(M.Report).filter(M.Report.target == held): r.status = "closed"
        db.commit(); assert G.run_empty(db) == 1 and G.run_empty(db) == 0
    sw("deletedPosts", True); assert never not in {x["id"] for x in client.get("/me/deleted-posts", headers=riya).json()["items"]}
    with SessionLocal() as db: assert db.get(M.Post, never).text

def test_who_saw_my_story(client, riya, sw):
    ha, a = who(client, 1); hb, b = who(client, 2); apart("usr_riya", a); apart("usr_riya", b); story = lambda: client.post("/sparks", headers=riya, json={"text": "Rain", "hours": 24, "hue": 10}).json()["id"]
    s = story()
    for h in (ha, hb): assert client.post(f"/sparks/{s}/view", headers=h).status_code == 200
    r = client.post(f"/sparks/{s}/reply", headers=ha, json={"text": "Here too"}); assert r.status_code == 200, r.text
    seen = {x["user"]["id"]: x["replied"] for x in client.get(f"/sparks/{s}/viewers", headers=riya).json()}; assert seen == {a: True, b: False}
    assert client.put(f"/me/story-hidden/{b}", headers=riya).status_code == 200 and [x["id"] for x in client.get("/me/story-hidden", headers=riya).json()["items"]] == [b]
    n = story(); sees = lambda h, i: client.post(f"/sparks/{i}/view", headers=h).status_code
    assert sees(hb, s) == 404 and sees(hb, n) == 404 and sees(ha, n) == 200
    client.delete(f"/me/story-hidden/{b}", headers=riya); assert sees(hb, story()) == 200

def test_one_page_with_own_switches(client, riya, sw):
    got = {x["id"]: x for x in client.get("/me/new-parts", headers=riya).json()["items"]}; assert got["postAlerts"]["on"] and got["postAlerts"]["canSwitchOff"] and got["postAlerts"]["name"] == "Tell me when a person posts" and "liveLocation" not in got
    assert client.put("/me/new-parts/postAlerts", headers=riya, json={"on": False}).status_code == 200 and client.get("/me/post-alerts", headers=riya).status_code == 404
    assert next(x for x in client.get("/me/new-parts", headers=riya).json()["items"] if x["id"] == "postAlerts")["on"] is False
    client.put("/me/new-parts/postAlerts", headers=riya, json={"on": True}); assert client.get("/me/post-alerts", headers=riya).status_code == 200
    assert client.put("/me/new-parts/payments", headers=riya, json={"on": False}).status_code == 404

def test_quiz(client, riya, sw):
    ha, a = who(client, 1); apart("usr_riya", a, friends=True); cid = dm(client, riya, a).json()["id"]; q = {"q": "Which is steamed?", "options": ["Dosa", "Idli"], "right": 1, "why": "Idli is steamed"}
    assert say(client, riya, cid, "", kind="poll", poll={**q, "right": 2}).status_code == 400
    m = say(client, riya, cid, "", kind="poll", poll=q).json(); assert m["poll"]["right"] == 1
    seen = next(x for x in client.get(f"/conv/{cid}/messages", headers=ha).json() if x["id"] == m["id"])["poll"]; assert seen["quiz"] and "right" not in seen and "why" not in seen
    assert client.post(f"/messages/{m['id']}/vote", headers=riya, json={"option": 1}).status_code == 409
    got = client.post(f"/messages/{m['id']}/vote", headers=ha, json={"option": 0}).json()["poll"]; assert got["right"] == 1 and got["why"] and got["myVote"] == 0
    pid = post(client, riya, poll=q); p = client.get(f"/posts/{pid}", headers=ha).json()["poll"]; assert p["quiz"] and "right" not in p
    assert client.post(f"/posts/{pid}/vote", headers=ha, json={"option": 1}).json()["poll"]["right"] == 1
    sw("quizPolls", False); assert say(client, riya, cid, "", kind="poll", poll=q).status_code == 403 and say(client, riya, cid, "", kind="poll", poll={"q": "Tea?", "options": ["Yes", "No"]}).json()["poll"].get("quiz") is None
