"""Owner 14 Dec: who may post, add people and send view once in a group; who may post and invite in a Hood; who may add me. All OFF."""
import pytest
from tests.test_addons_b7 import group_conv, hdr
from app import config, models as M
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal


@pytest.fixture
def sw(monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    def f(*keys, value=True):
        for k in keys: monkeypatch.setitem(BASE["features"], k, value)
        cache.clear()
    cache.clear(); yield f; cache.clear()


def say(client, h, cid, **k): return client.post(f"/conv/{cid}/messages", headers=h, json={"text": "hi", **k}).status_code


def test_picked_people_post_and_add_and_view_once_can_be_off(client, riya, sw):
    cid, (a, b) = group_conv(client, riya); ua, ub = hdr(client, a), hdr(client, b); p = lambda h=riya, **k: client.patch(f"/conv/{cid}/group", headers=h, json=k)
    get = lambda h: client.get(f"/conv/{cid}/group", headers=h).json()
    assert p(posters=[a]).status_code == 403 and p(viewOnce=False).status_code == 403 and "posters" not in get(riya)          # OFF by default
    sw("groupPermissions", "viewOnce")
    assert p(ua, posters=[a]).status_code == 403 and p(posters=["u_nobody"]).status_code == 400
    assert p(onlyAdminsPost=True, approval=True, posters=[a], adders=[b]).json()["posters"] == [a]
    assert say(client, ua, cid) == 200 and say(client, ub, cid) == 403 and say(client, riya, cid) == 200
    g = get(ua); assert g["canPost"] and not g["canAdd"] and "posters" not in g; g = get(ub); assert not g["canPost"] and g["canAdd"]
    new = next(x for x in ("u2", "u8", "u9", "u10") if x not in g["roles"])
    assert client.post(f"/conv/{cid}/members", headers=ua, json={"ids": [new]}).status_code == 403
    assert client.post(f"/conv/{cid}/members", headers=ub, json={"ids": [new]}).status_code == 200
    assert say(client, ua, cid, viewOnce=True) == 200; assert p(viewOnce=False).json()["viewOnce"] is False
    assert say(client, ua, cid, viewOnce=True) == 403 and say(client, riya, cid, viewOnce=True) == 403 and say(client, ua, cid) == 200
    sw("groupPermissions", value=False); assert say(client, ua, cid) == 403 and say(client, riya, cid) == 200                  # off: only the admins, as the group says
    sw("groupPermissions"); gone = client.delete(f"/conv/{cid}/members/{a}", headers=riya); assert gone.status_code == 200 and get(riya)["posters"] == []
    client.post(f"/conv/{cid}/members", headers=riya, json={"ids": [a]}); assert say(client, ua, cid) == 403                   # back as a plain member


def test_who_can_add_me_is_kept_on_every_way_in(client, riya, sw):
    cid, (a, b) = group_conv(client, riya); roles = client.get(f"/conv/{cid}/group", headers=riya).json()["roles"]
    from app.v2common import are_friends
    with SessionLocal() as db: pal = next(x for x in ("u1", "u3", "u5", "u4") if x not in roles and are_friends(db, "usr_riya", x)) if any(x not in roles and are_friends(db, "usr_riya", x) for x in ("u1", "u3", "u5", "u4")) else a
    if pal == a: client.delete(f"/conv/{cid}/members/{a}", headers=riya)
    h = hdr(client, pal); me = lambda v: client.patch("/me/hush-settings", headers=h, json={"whoCanAdd": v})
    add = lambda: client.post(f"/conv/{cid}/members", headers=riya, json={"ids": [pal]}); make = lambda: client.post("/conv", headers=riya, json={"members": [pal, b], "title": "x"})
    out = lambda: client.post(f"/conv/{cid}/leave", headers=h); asked = lambda c: next(x for x in client.get("/conv", headers=h).json() if x["id"] == c)["request"]
    r = me("everyone"); assert r.status_code == 200, (pal, r.text)
    assert me("nobody").status_code == 403                                               # OFF by default
    sw("groupAddChoice"); assert me("nobody").status_code == 200 and add().status_code == 403 and make().status_code == 403
    sw("groupAddChoice", value=False); assert add().status_code == 403                                                          # a choice once made is kept to
    sw("groupAddChoice"); me("ask"); assert add().status_code == 200 and asked(cid); out(); c = make(); assert c.status_code == 200 and asked(c.json()["id"])
    tid = client.post("/towns", headers=riya, json={"name": "Chai Hood", "open": True}).json()["id"]; inv = lambda: client.post(f"/towns/{tid}/invite", headers=riya, json={"to": pal}).status_code
    assert inv() == 200; me("nobody"); assert inv() == 403
    assert client.post(f"/towns/{tid}/join", headers=h).status_code == 200                                                      # their own way in is always open
    me("everyone"); assert add().status_code == 200


def test_hood_posting_and_inviting(client, riya, sw):
    tid = client.post("/towns", headers=riya, json={"name": "Chai Hood", "open": True}).json()["id"]; ch = client.get(f"/towns/{tid}", headers=riya).json()["channels"][0]["id"]
    ua, ub = hdr(client, "u1"), hdr(client, "u3"); u = f"/towns/{tid}/permissions"
    for h in (ua, ub): assert client.post(f"/towns/{tid}/join", headers=h).status_code == 200
    post = lambda h: client.post(f"/towns/{tid}/channels/{ch}/messages", headers=h, json={"text": "hello"}).status_code; rule = lambda h=riya, **k: client.put(u, headers=h, json=k).status_code
    pick = lambda uid, h=riya, **k: client.put(f"{u}/{uid}", headers=h, json=k).status_code; inv = lambda h, **k: client.post(f"/towns/{tid}/invite", headers=h, json=k)
    assert post(ua) == 200 and rule(post="admins") == 403 and pick("u1", post=True) == 403 and client.get(u, headers=ua).json()["on"] is False
    sw("hoodPermissions", "townPolls", "circleBridge"); assert rule(ua, post="admins") == 403 and rule(post="admins") == 200
    assert post(ua) == 403 and post(riya) == 200
    assert client.post(f"/towns/{tid}/polls", headers=ua, json={"q": "Tea?", "options": ["Yes", "No"]}).status_code == 403     # a poll is a post too
    assert rule(post="chosen") == 200 and pick("u1", post=True) == 200 and pick("u2", post=True) == 404 and post(ua) == 200 and post(ub) == 403
    d = client.get(u, headers=ua).json(); assert d["canPost"] and not d["canInvite"] and "picked" not in d and client.get(u, headers=riya).json()["picked"] == {"u1": {"post": True, "invite": False}}
    assert inv(ua, to="u4").status_code == 403 and rule(invite="everyone") == 200
    r = inv(ua, to="u4"); assert r.status_code == 200 and r.json()["invite"] is None, r.text                                  # the code stays with the admins
    assert inv(ua).status_code == 403 and inv(ua, revoke=True).status_code == 403
    with SessionLocal() as db: t = db.get(M.Town, tid); t.open, t.approval = False, True; db.commit()
    assert inv(ua, to="u4").status_code == 403 and inv(riya, to="u4").status_code == 200                                     # new members need an admin's OK
    sw("hoodPermissions", value=False); assert post(ua) == 403 and rule(post="chosen") == 403 and rule(post="everyone") == 200 and post(ua) == 200
    sw("hoodPermissions"); rule(post="chosen"); assert client.post(f"/towns/{tid}/members/u1/kick", headers=riya).status_code == 200
    with SessionLocal() as db:
        assert db.get(M.KV, ("hoodmay", f"{tid}:u1")) is None; db.add(M.TownMember(town_id=tid, user_id="u1", role="member")); db.commit()
    assert post(ua) == 403
