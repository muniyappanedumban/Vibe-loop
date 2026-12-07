"""L731 Hype Circle (features.hypeCircle, OFF): a creator's new public Drops go to one group they own, as the post2chat card."""
import pytest
from sqlalchemy import select
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    def go():
        monkeypatch.setitem(BASE["features"], "hypeCircle", True); monkeypatch.setitem(BASE["features"], "post2chat", True)
        monkeypatch.setattr("app.adult.is_known_adult", lambda u: bool(u) and not (u.profile or {}).get("teen"))
    return go


def _group(client, h, title="hype test group"):
    me = client.get("/me", headers=h).json()["id"]
    with SessionLocal() as db:
        c = M.Conv(group=True, title=title, members=[me], created_by=me, state={"_g": {"owner": me, "admins": []}}); db.add(c); db.commit(); return c.id, me


def _cards(cid):
    with SessionLocal() as db:
        return [m.ref for m in db.scalars(select(M.ChatMsg).where(M.ChatMsg.conv_id == cid, M.ChatMsg.kind == "post"))]


def test_off_then_public_drops_only_into_the_own_group(client, riya, on):
    cid, _ = _group(client, riya)
    assert client.put("/me/hype-circle", headers=riya, json={"convId": cid}).status_code == 404          # OFF
    on()
    assert client.put("/me/hype-circle", headers=riya, json={"convId": cid}).json()["convId"] == cid
    pub = client.post("/posts", headers=riya, json={"kind": "thought", "text": "hype public", "audience": "public"}).json()["id"]
    client.post("/posts", headers=riya, json={"kind": "thought", "text": "hype circle only", "audience": "circle"})
    refs = _cards(cid)
    assert [r["id"] for r in refs] == [pub] and refs[0]["type"] == "post"                                  # the same card as post2chat, public only
    assert client.delete("/me/hype-circle", headers=riya).status_code == 200
    client.post("/posts", headers=riya, json={"kind": "thought", "text": "hype after stop", "audience": "public"})
    assert len(_cards(cid)) == 1


def test_not_a_group_i_dont_own_not_with_a_minor_and_a_daily_cap(client, riya, admin, on):
    on()
    theirs, _ = _group(client, admin, "admin's group")
    assert client.put("/me/hype-circle", headers=riya, json={"convId": theirs}).status_code == 404       # not mine
    cid, me = _group(client, riya)
    with SessionLocal() as db:
        teen = db.scalar(select(M.User).where(M.User.id != me, M.User.role != "owner")); p = dict(teen.profile or {}); p["teen"] = True; teen.profile = p
        c = db.get(M.Conv, cid); c.members = [*c.members, teen.id]; db.commit(); tid = teen.id
    assert client.put("/me/hype-circle", headers=riya, json={"convId": cid}).status_code == 404          # a minor is in it
    with SessionLocal() as db:
        c = db.get(M.Conv, cid); c.members = [me]; t = db.get(M.User, tid); p = dict(t.profile or {}); p.pop("teen", None); t.profile = p; db.commit()
    assert client.put("/me/hype-circle", headers=riya, json={"convId": cid}).status_code == 200
    for i in range(7): client.post("/posts", headers=riya, json={"kind": "thought", "text": f"hype many {i}", "audience": "public"})
    assert len(_cards(cid)) == 5                                                                            # at most 5 a day
