# The Mood viewer's server side: staff rules, each person's own choices, Glow, and one way to take a Mood away.
from app import models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_v5 import set_features
from tests.test_v6 import upload_png

def u(c, i): return login(c, f"{i}@demo.vibeloop.app")
def post(c, h, **k): return c.post("/status", headers=h, json={"kind": "text", "text": "hi", "audience": "public", **k})
def choose(c, h, **k): r = c.patch("/me/hush-settings", headers=h, json={"mood": k}); assert r.status_code == 200, r.text; return r.json()["settings"]["mood"]
def staff(c, admin, why="owner asked for it", **v): return c.put("/admin/moods", headers=admin, json={"reason": why, "values": v.pop("values", v)})

def test_own_choices(client, riya):
    u1 = u(client, "u1"); s = post(client, riya).json()
    assert choose(client, riya, react="nobody", reply="friends", hours=6)["react"] == "nobody"
    one = client.get(f"/status/{s['id']}/mood", headers=u1).json(); assert one["canReact"] is False and one["canReply"] is True
    assert client.post(f"/status/{s['id']}/view", headers=u1, json={"moji": 5}).status_code == 403
    assert client.post(f"/status/{s['id']}/react", headers=u1, json={"moji": 5}).status_code == 403
    assert client.post(f"/status/{s['id']}/reply", headers=u1, json={"text": "nice"}).status_code == 200
    six = post(client, riya).json(); assert six["expiresAt"] - six["at"] == 6 * 3600_000
    choose(client, riya, reply="nobody"); assert client.post(f"/status/{s['id']}/reply", headers=u1, json={"text": "x"}).status_code == 403
    choose(client, riya, post=False); assert post(client, riya).status_code == 403
    assert client.get("/me/moods/rules", headers=riya).json()["mood"]["hours"] == 6

def test_viewers_work_both_ways(client, riya):
    u1, u3 = u(client, "u1"), u(client, "u3"); s = post(client, riya).json()["id"]
    choose(client, u3, seen=False)
    for h in (u1, u3): assert client.post(f"/status/{s}/view", headers=h).status_code == 200
    v = client.get(f"/status/{s}/viewers", headers=riya).json(); assert [x["user"]["id"] for x in v["items"]] == ["u1"] and v["hidden"] is False
    choose(client, u1, seen=False); assert client.get(f"/status/{s}/viewers", headers=riya).json()["count"] == 0      # also what was recorded before
    choose(client, u1, seen=True); choose(client, riya, seen=False)
    v = client.get(f"/status/{s}/viewers", headers=riya).json(); assert v["count"] == 0 and v["hidden"] is True
    assert client.post(f"/status/{s}/view", headers=u3, json={"moji": 5}).status_code == 200
    assert client.get(f"/status/{s}/viewers", headers=riya).json()["reactions"] == 1      # a reaction is said openly
    assert client.get(f"/status/{s}/viewers", headers=u1).status_code == 404

def test_city_and_glow_need_both(client, riya, admin, monkeypatch):
    u1 = u(client, "u1"); s = post(client, riya).json()["id"]; fr = post(client, riya, audience="friends").json()["id"]
    with SessionLocal() as db: db.get(M.User, "usr_riya").city = "Kochi"; db.commit()
    assert client.patch("/me/hush-settings", headers=riya, json={"mood": {"city": True}}).status_code == 403
    assert client.patch("/me/hush-settings", headers=riya, json={"mood": {"glow": True}}).status_code == 403
    set_features(client, admin, moodGlow=True, moodCity=True)
    one = lambda: client.get(f"/status/{s}/mood", headers=u1).json()
    glow = lambda: {x["id"] for x in client.get("/status?place=glow", headers=u1).json()}
    assert "city" not in one() and s not in glow()      # staff turning it on changes nothing by itself
    choose(client, riya, city=True, glow=True); assert one()["city"] == "Kochi" and s in glow() and fr not in glow()
    with SessionLocal() as db: x = db.get(M.User, "usr_riya"); x.profile = {**(x.profile or {}), "social_private": True}; db.commit()
    assert s not in glow()
    with SessionLocal() as db: x = db.get(M.User, "usr_riya"); x.profile = {**x.profile, "social_private": False}; db.commit()
    assert s in glow()
    from app import adult
    real = adult.is_minor; monkeypatch.setattr(adult, "is_minor", lambda o: bool(o) and o.id == "usr_riya"); assert s not in glow(); monkeypatch.setattr(adult, "is_minor", real)
    set_features(client, admin, moodGlow=False, moodCity=False); assert "city" not in one() and s not in glow()
    assert choose(client, riya, city=False)["city"] is False      # off always works

def photo(client, h, **k):
    url = upload_png(client, h); r = post(client, h, kind="photo", attachment={"url": url.split("?")[0]}, **k); assert r.status_code == 200, r.text
    return r.json()

def test_delete_takes_the_file(client, riya):
    s = photo(client, riya); u1 = u(client, "u1"); link = s["media"]["url"]
    assert client.get(link).status_code == 200
    assert client.delete(f"/status/{s['id']}", headers=u1).status_code == 404
    assert client.delete(f"/status/{s['id']}", headers=riya).status_code == 200
    assert client.get(link).status_code == 404 and client.get(f"/status/{s['id']}/mood", headers=u1).status_code == 404
    assert client.delete(f"/status/{s['id']}", headers=riya).status_code == 404      # tapped twice
    a, b = photo(client, riya), post(client, riya).json()
    assert client.delete("/me/moods", headers=riya).json()["deleted"] >= 2 and not [x for x in client.get("/status", headers=riya).json() if x["by"] == "me"]

def test_a_file_used_elsewhere_stays(client, riya):
    url = upload_png(client, riya).split("?")[0]
    a, b = (post(client, riya, kind="photo", attachment={"url": url}).json() for _ in range(2))
    client.delete(f"/status/{a['id']}", headers=riya); assert client.get(b["media"]["url"]).status_code == 200
    client.delete(f"/status/{b['id']}", headers=riya); assert client.get(b["media"]["url"]).status_code == 404

def test_a_close_friends_blink_keeps_its_file(client, riya):
    s = photo(client, riya); url = s["media"]["url"].split("?")[0]
    with SessionLocal() as db: db.add(M.Spark(id="sp_moodfile", author_id="usr_riya", hue=1, text="", media_url=url, close=True)); db.commit()
    client.delete(f"/status/{s['id']}", headers=riya); assert client.get(s["media"]["url"]).status_code == 200

def test_reported_mood(client, riya, admin):
    u1 = u(client, "u1"); s = photo(client, riya)
    assert client.post("/reports", headers=u1, json={"target": f"status:{s['id']}", "reason": "Bullying"}).status_code == 200
    client.delete(f"/status/{s['id']}", headers=riya)      # gone for everyone, but not for who has to decide
    r = next(x for x in client.get("/admin/moods/reports", headers=admin).json() if x["reason"] == "Bullying"); assert r["state"] == "held" and r["owner"]["id"] == "usr_riya"
    assert client.get("/admin/moods/reports", headers=u1).status_code == 403
    pic = client.get(f"/admin/moods/reports/{r['id']}", headers=admin).json()["media"]["url"]
    assert client.get(pic).status_code == 200 and client.get(s["media"]["url"]).status_code == 404      # staff's link, as a picture on a page asks for it; the old one is dead
    assert client.patch(f"/admin/reports/{r['id']}", headers=admin, json={"status": "approved", "reasonCode": "ok"}).status_code == 200
    with SessionLocal() as db: assert db.get(M.KV, ("mood_held", s["id"])) is None
    s = post(client, riya).json()["id"]; client.post("/reports", headers=u1, json={"target": f"status:{s}", "reason": "Spam"})
    r = next(x for x in client.get("/admin/moods/reports", headers=admin).json() if x["state"] == "here")
    client.patch(f"/admin/reports/{r['id']}", headers=admin, json={"status": "removed", "reasonCode": "spam"})
    assert client.get(f"/status/{s}/mood", headers=u1).status_code == 404

def test_staff_rules(client, riya, admin):
    u1 = u(client, "u1"); assert client.get("/admin/moods", headers=u1).status_code == 403
    v = client.get("/admin/moods", headers=admin).json()["values"]; assert v["features.moodGlow"] is False and v["defaults.hush.moods.post"] is True
    assert staff(client, admin, why="    ", values={"defaults.hush.moods.post": False}).status_code in (400, 422)
    assert staff(client, admin, values={"features.payouts": True}).status_code == 400
    assert staff(client, admin, values={"limits.moodVideoSec": 1}).status_code == 400
    r = staff(client, admin, values={"defaults.hush.moods.photo": False, "defaults.hush.moods.reactions": False}); assert r.status_code == 200 and r.json()["values"]["defaults.hush.moods.photo"] is False
    s = post(client, riya); assert s.status_code == 200
    assert client.post(f"/status/{s.json()['id']}/view", headers=u1, json={"moji": 5}).status_code == 403
    assert post(client, riya, kind="photo", attachment={"url": upload_png(client, riya).split('?')[0]}).status_code == 403
    with SessionLocal() as db: assert "owner asked for it" in db.query(M.Audit).filter(M.Audit.action == "moods.settings").one().detail

def test_limit_one_account(client, riya, admin):
    r = client.put("/admin/moods/limited", headers=admin, json={"user": "usr_riya", "on": True, "reason": "repeated abuse"}); assert [x["id"] for x in r.json()] == ["usr_riya"], r.text
    assert post(client, riya).status_code == 403 and post(client, u(client, "u1")).status_code == 200
    assert client.put("/admin/moods/limited", headers=admin, json={"user": "usr_riya", "on": False, "reason": "appeal accepted"}).json() == []
    assert post(client, riya).status_code == 200

def test_expired_moods_take_their_file(client, riya):
    from app.routes_chat import purge_moods
    s = photo(client, riya)
    with SessionLocal() as db:
        db.get(M.Status, s["id"]).at = M.now_ms() - 73 * 3600_000; db.commit()
        assert purge_moods(db) >= 1 and db.get(M.Status, s["id"]) is None
    assert client.get(s["media"]["url"]).status_code == 404


def test_the_older_page_of_moods(client, riya):
    ids = [client.post("/status", headers=riya, json={"kind": "text", "text": f"page {i}"}).json()["id"] for i in range(3)]
    first = client.get("/status?limit=2", headers=riya).json(); assert [x["id"] for x in first] == [ids[2], ids[1]]
    older = [x["id"] for x in client.get(f"/status?limit=2&before={first[-1]['at']}", headers=riya).json()]
    assert older[0] == ids[0] and ids[1] not in older and ids[2] not in older  # seeded moods may follow
    assert client.get("/status?before=0", headers=riya).status_code == 422


def test_list_status_keeps_its_positional_order():
    """test_erasure_waits calls list_status(limit, user, db) straight; `before` must stay keyword-only after them."""
    import inspect
    from app.routes_chat import list_status
    ps = inspect.signature(list_status).parameters
    assert [k for k, p in ps.items() if p.kind is not inspect.Parameter.KEYWORD_ONLY][:3] == ["limit", "u", "db"]
    assert ps["before"].kind is inspect.Parameter.KEYWORD_ONLY
