"""Somebody you blocked (or who blocked you) is out of your Loops, your briefs and your view of a Hood. Leaving always works; who keeps a Hood in order sees everything."""
import pytest
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
from tests.test_adworks import on, business, fake_provider  # noqa: F401
from tests.test_api import join
from tests.test_loop_extras import _loop
from tests.test_marketplace import brief
pytestmark = pytest.mark.usefixtures("dated")

WAYS = pytest.mark.parametrize("by_owner", [True, False])
def block(a, b):
    with SessionLocal() as db: db.add(M.Edge(user_id=a, kind="block", target=b)); db.commit()


@WAYS
def test_loop(client, riya, monkeypatch, by_owner):
    monkeypatch.setitem(BASE["features"], "loopExtras", True)
    lid = _loop(client, riya)["id"]; join(lid, "m0", "m1"); fan, other = (login(client, f"fan{i}@demo.vibeloop.app") for i in (0, 1))
    ask = lambda h: client.post(f"/loops/{lid}/questions", headers=h, json={"version": "A", "text": "Is it final?"}).status_code
    with SessionLocal() as db: owner = db.get(M.Loop, lid).owner_id
    assert ask(fan) == 200 and client.get(f"/loops/{lid}", headers=fan).status_code == 200
    block(*((owner, "m0") if by_owner else ("m0", owner)))
    assert ask(fan) == 403 and client.get(f"/loops/{lid}", headers=fan).status_code == 404
    assert client.post(f"/loops/{lid}/reactions", headers=fan, json={"version": "A", "kind": "share"}).status_code == 403
    assert client.post(f"/loops/{lid}/thanks", headers=riya, json={"memberIds": ["m0", "m1"], "message": "Thank you!"}).json() == {"sent": 1}
    assert ask(other) == 200
    assert client.post(f"/loops/{lid}/leave", headers=fan, json={"reason": "no_time"}).json() == {"ok": True}


@WAYS
def test_brief(client, admin, riya, by_owner):
    on(client, admin); business(client, admin, riya); b = brief(client, riya)["id"]; client.post(f"/briefs/{b}/open", headers=riya)
    c, d = (login(client, f"{i}@demo.vibeloop.app") for i in ("u4", "u5"))
    with SessionLocal() as db:
        from app.marketplace import Brief
        owner = db.get(Brief, b).owner_id
    block(*((owner, "u4") if by_owner else ("u4", owner)))
    seen = lambda h: b in [x["id"] for x in client.get("/briefs", headers=h).json()]
    send = lambda h: client.post(f"/briefs/{b}/apply", headers=h, json={"pitch": "I review chai every week for my followers"}).status_code
    assert (seen(c), client.get(f"/briefs/{b}", headers=c).status_code, send(c)) == (False, 404, 404)
    assert (seen(d), client.get(f"/briefs/{b}", headers=d).status_code, send(d)) == (True, 200, 200)


@WAYS
def test_hood(client, by_owner):
    with SessionLocal() as db:
        db.add(M.Town(id="t_blk", name="Hood", owner_id="u6")); db.flush(); db.add(M.TownChannel(id="c_blk", town_id="t_blk", name="all"))
        for i, r in (("u6", "owner"), ("u4", "member"), ("u5", "member")): db.add(M.TownMember(town_id="t_blk", user_id=i, role=r))
        db.flush(); db.add(M.TownMessage(id="m_blk", channel_id="c_blk", sender="u5", text="hello")); db.commit()
    see = lambda i: [m["id"] for m in client.get("/towns/t_blk/channels/c_blk/messages", headers=login(client, f"{i}@demo.vibeloop.app")).json()]
    assert see("u4") == ["m_blk"]
    block(*(("u5", "u4") if by_owner else ("u4", "u5"))); block("u6", "u5")
    assert see("u4") == [] and see("u5") == see("u6") == ["m_blk"]


@WAYS
def test_job(client, admin, riya, monkeypatch, by_owner):
    from tests import test_hiring as T
    monkeypatch.setitem(BASE["features"], "adsManager", True)
    T.verified_employer(client, admin, riya); j = T.live_job(client, admin, riya)["id"]; c, d = T.candidate(client), T.candidate(client, "u5@demo.vibeloop.app")
    owner = T.me(client, riya)["id"]
    block(*((owner, "u1") if by_owner else ("u1", owner)))
    send = lambda h: client.post(f"/hiring/jobs/{j}/apply", headers=h, json={"answers": ["3"], "consent": True}).status_code
    assert (send(c), send(d)) == (404, 200)
