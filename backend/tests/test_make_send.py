"""Make and send: one form, several places; second person, staff's parts and places, sent once, taken back, bin, limits, results."""
import pytest
from sqlalchemy import delete, select
from app import make_send as MS, models as M, promotions as PM
from app.campaigns import Campaign
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from app.models_channels import ChannelPost, ChannelSub, HushChannel
from tests.test_promotions import P, act, brand, live, slot, staff

R = "checked for the test"
@pytest.fixture
def owner(admin): return admin
@pytest.fixture
def on(client, owner, monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "makeSend", True); cache.clear()
    with SessionLocal() as db: roles = dict(db.execute(select(M.User.id, M.User.role)).all()); acc = db.get(M.User, "u5"); h = acc.handle
    r = client.put("/admin/make", json={"accountHandle": h, "reason": R}, headers=owner); assert r.status_code == 200, r.text
    r = client.put("/admin/make", json={"places": {"glow": True, "hoods": True, "chat": True, "notice": True}, "reason": R}, headers=owner); assert r.status_code == 200, r.text
    yield r.json()
    with SessionLocal() as db:
        for x in db.scalars(select(PM.Promotion)): x.status = "archived"
        db.execute(delete(M.KV).where(M.KV.ns.in_((MS.NS, MS.BIN, MS.ROLES)))); ids = list(db.scalars(select(HushChannel.id).where(HushChannel.owner_id == "u5"))); db.execute(delete(ChannelPost).where(ChannelPost.channel_id.in_(ids))); db.execute(delete(HushChannel).where(HushChannel.id.in_(ids)))
        for u in db.scalars(select(M.User)): u.role = roles.get(u.id, u.role)
        db.commit()
    cache.clear()

def go():
    with SessionLocal() as db: n = MS.send_due(db); return n
def two(client): return staff(client, "u3"), staff(client, "u4")
def news(bid, *to, **k): st = {"to": list(to), **k.pop("style", {})}; return {**P(bid, title="A new game", text="Play Carrom with friends", format="text"), "surfaces": ["home"] if "shown" in to else [], "style": st, **k}
def sent(client, h, pid): return {x["place"]: x for x in client.get(f"/admin/make/{pid}/sent", headers=h).json()["items"]}

def test_off_changes_nothing(client, owner):
    a = staff(client, "u3"); b = brand(client, a, "Make off"); assert client.post("/admin/promotions", json=news(b, "glow"), headers=a).status_code == 403
    assert client.post("/admin/promotions", json=news(b, "shown", style={"to": []}), headers=a).status_code == 200 and client.get("/admin/make", headers=a).json()["on"] is False; assert go() == 0

def test_sent_once_and_taken_back(client, owner, on):
    a, b = two(client); br = brand(client, a, "Make once"); assert client.get("/admin/make", headers=owner).json()["channel"] is None
    with SessionLocal() as db:
        t = [M.Town(name=f"Make {n}", owner_id="u1", open=o, approval=ap) for n, o, ap in (("open", True, False), ("ask", True, True), ("closed", False, False), ("no", True, False))]; db.add_all(t); db.commit(); ids = [x.id for x in t]; kv_put(db, "townboardcfg", ids[3], {"comments": False, "official": False}); db.commit()
    p = live(client, a, b, news(br, "shown", "glow", "hoods", "chat", "notice")); assert go() >= 4 and go() == 0
    s = sent(client, a, p["id"]); assert {k: s[k]["state"] for k in s if k != "notice"} == {"glow": "sent", "hoods": "sent", "chat": "sent"} and s["notice"]["state"] in ("waiting", "sent")
    with SessionLocal() as db:
        x = db.scalar(select(M.Post).where(M.Post.author_id == "u5", M.Post.text.like("A new game%"), M.Post.hidden.is_(False))); assert x; boards = set(db.scalars(select(M.TownBoard.town_id).where(M.TownBoard.town_id.in_(ids)))); assert boards == {ids[0]}      # only where everybody may join, and the Hood didn't say no
        c = db.scalar(select(HushChannel).where(HushChannel.owner_id == "u5")); assert c.name == "LoopVib" and c.posts == 1; cm = db.scalar(select(Campaign).where(Campaign.title == "A new game").order_by(Campaign.at.desc())); assert cm.status == "scheduled" and cm.approved_by
        assert not db.scalar(select(M.Message.id).where(M.Message.text.like("%Play Carrom with friends%")))      # never in anybody's chat
    assert act(client, a, p["id"], "stop", reason="wrong day").status_code == 200; assert {x["state"] for x in sent(client, a, p["id"]).values()} == {"taken_back"}
    with SessionLocal() as db: assert db.get(M.Post, x.id).hidden and not db.scalar(select(M.TownBoard.id).where(M.TownBoard.town_id.in_(ids))) and db.get(Campaign, cm.id).status == "cancelled" and db.scalar(select(ChannelPost.deleted).where(ChannelPost.channel_id == c.id))
    assert go() == 0

def test_again_each_day(client, on):
    a, b = two(client); br = brand(client, a, "Make again"); p = live(client, a, b, news(br, "chat", style={"to": ["chat"], "repeat": {"every": "day", "times": 3}}, startAt=M.now_ms() - 1000)); assert go() == 1 and go() == 0
    with SessionLocal() as db: x = db.get(PM.Promotion, p["id"]); x.start_at -= MS.DAY; db.commit()
    assert go() == 1 and go() == 0
    with SessionLocal() as db: x = db.get(PM.Promotion, p["id"]); x.start_at -= 9 * MS.DAY; db.commit()
    assert go() == 1 and go() == 0 and len(client.get(f"/admin/make/{p['id']}/sent", headers=a).json()["items"]) == 3

def test_quiet_hours_and_a_place_switched_off(client, owner, on):
    a, b = two(client); br = brand(client, a, "Make quiet"); p = live(client, a, b, news(br, "chat")); h = MS.dt.datetime.now(MS.IST).hour
    client.put("/admin/make", json={"quiet": [h, (h + 2) % 24], "reason": R}, headers=owner); assert go() == 0
    client.put("/admin/make", json={"quiet": None, "places": {"chat": False}, "reason": R}, headers=owner); assert go() == 1 and sent(client, a, p["id"])["chat"]["state"] == "failed"

def test_what_can_not_be_sent(client, owner, on):
    a = staff(client, "u3"); br = brand(client, a, "Make no"); ex = brand(client, a, "Some Bakery", ownership="partner"); post = lambda b: client.post("/admin/promotions", json=b, headers=a).status_code      # noqa: E731
    assert post(news(br, "chats")) == 400 and post(news(br, "groups")) == 400 and post(news(br, "email")) == 400 and post(news(ex, "chat", klass="commercial")) == 400
    assert post(news(br, "glow", zone={"states": ["TN"], "strict": True})) == 400 and post(news(br, "hoods", zone={"states": ["TN"], "strict": True})) == 200 and post(news(br, "notice", segment={"people": "stores"})) == 200 and post(news(br, "chat", segment={"people": "stores"})) == 400
    assert post({**news(br, "shown"), "style": {"to": ["shown"], "repeat": {"every": "day", "times": 2}}}) == 400 and client.put("/admin/make", json={"places": {"email": True}, "reason": R}, headers=owner).status_code == 409
    assert client.put("/admin/make", json={"places": {"chat": False}, "reason": R}, headers=a).status_code == 403

def test_parts_and_places_of_staff(client, owner, on):
    a, b = two(client); br = brand(client, a, "Make roles"); put = lambda u, r, w: client.put(f"/admin/make/roles/{u}", json={"roles": r, "areas": w, "reason": R}, headers=owner)      # noqa: E731
    assert put("u3", ["writer"], ["TN"]).status_code == 200 and put("u4", ["checker"], ["IN"]).status_code == 200 and put("u3", ["writer"], []).status_code == 400 and put("u3", ["writer"], ["XX"]).status_code == 400
    z = {"states": ["TN"], "strict": True}; assert client.post("/admin/promotions", json=news(br, "shown"), headers=a).status_code == 403 and client.post("/admin/promotions", json=news(br, "shown", zone={"states": ["TN", "KL"], "strict": True}), headers=a).status_code == 403
    assert client.post("/admin/promotions", json=news(br, "shown", zone={"states": ["TN"]}), headers=a).status_code == 403      # not strict: people whose place nobody knows would see it
    p = client.post("/admin/promotions", json=news(br, "shown", zone=z), headers=a).json()["id"]; assert act(client, b, p, "submit").status_code == 403 and act(client, a, p, "submit").status_code == 200
    assert act(client, b, p, "approve").status_code == 200 and act(client, b, p, "stop", reason="not mine").status_code == 403 and act(client, a, p, "pause").status_code == 403 and act(client, owner, p, "stop", reason="done now").status_code == 200
    assert client.put("/admin/make/roles/u3", json={"roles": [], "areas": [], "reason": R}, headers=a).status_code == 403; me = client.get("/admin/make", headers=a).json()["mine"]; assert me == {"roles": ["writer"], "areas": ["TN"]}

def test_to_everyone_needs_somebody_else(client, owner, on):
    a = staff(client, "u3"); br = brand(client, a, "Make second"); client.put("/admin/promotions/settings", json={"ownDirect": True}, headers=a)
    x = client.post("/admin/promotions", json=news(br, "shown", "chat"), headers=a).json()["id"]; assert client.post(f"/admin/promotions/{x}/publish-own", headers=a).status_code == 403; act(client, a, x, "submit"); assert act(client, a, x, "approve").status_code == 403

def test_bin_and_copy(client, on):
    a, b = two(client); br = brand(client, a, "Make bin"); p = live(client, a, b, news(br, "shown")); d = lambda: client.post(f"/admin/make/{p['id']}/delete", json={"reason": R}, headers=a)      # noqa: E731
    assert d().status_code == 409; act(client, a, p["id"], "stop", reason="done now"); c = client.post(f"/admin/make/{p['id']}/copy", headers=a).json(); assert c["status"] == "draft" and c["title"].endswith("(copy)") and c["style"]["to"] == ["shown"] and c["id"] != p["id"]
    assert d().status_code == 200 and d().status_code == 409 and p["id"] not in [x["id"] for x in client.get("/admin/promotions", headers=a).json()] and [x["id"] for x in client.get("/admin/make/bin", headers=a).json()["items"]] == [p["id"]]
    assert client.post(f"/admin/make/{p['id']}/restore", headers=a).json()["status"] == "draft" and client.get("/admin/make/bin", headers=a).json()["items"] == []; assert d().status_code == 200
    with SessionLocal() as db:
        kv_put(db, MS.BIN, p["id"], {"at": M.now_ms() - 31 * MS.DAY, "by": "x"}); db.commit(); assert MS.empty_bin(db) == 1 and MS.empty_bin(db) == 0 and db.get(PM.Promotion, p["id"]).title == "Deleted"
    assert client.post(f"/admin/make/{p['id']}/restore", headers=a).status_code == 404 and client.get("/admin/make/bin", headers=a).json()["items"] == []

def test_most_per_person_and_who(client, owner, riya, on):
    a, b = two(client); br = brand(client, a, "Make most"); [live(client, a, b, {**news(br, "shown"), "title": f"Game {i}"}) for i in range(3)]
    client.put("/admin/make", json={"limits": {"banner": 2}, "reason": R}, headers=owner); assert [bool(slot(client, riya)) for _ in range(3)] == [True, True, False]
    client.put("/admin/make", json={"limits": {"banner": None}, "reason": R}, headers=owner); assert slot(client, riya)
    with SessionLocal() as db: me = client.get("/me", headers=riya).json()["id"]; assert MS.people_ids(db, "everyone", [me]) == {me} and MS.people_ids(db, "drivers", [me]) == set()

def test_results(client, on, riya):
    a, b = two(client); br = brand(client, a, "Make numbers"); live(client, a, b, {**news(br, "shown"), "title": "=1+1 game"}); assert slot(client, riya)
    for by in ("day", "place", "state", "kind", "item"): r = client.get(f"/admin/make/results?by={by}", headers=a); assert r.status_code == 200 and r.json()["rows"], (by, r.text[:200])
    for f, s in (("csv", b"\xef\xbb\xbf"), ("pdf", b"%PDF"), ("xlsx", b"PK")): r = client.get(f"/admin/make/results?by=item&format={f}", headers=a); assert r.status_code == 200 and r.content.startswith(s)
    assert client.get("/admin/make/results", headers=riya).status_code == 403
