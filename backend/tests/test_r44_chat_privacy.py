"""R44 item 4, chat privacy mode: two layers (admin offers it via features.fadeChat, with min/max bounds; the person turns it on per chat).
In force = offered AND chosen. A start time and plain words are shown ("removed from LoopVib", never "unrecoverable"). The sweep
removes messages past their time, except in a chat under an audited moderation/legal hold."""
import pytest
from app import config
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M


@pytest.fixture(autouse=True)
def fresh(monkeypatch): monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)


def chat(client, h):
    r = client.post("/conv", headers=h, json={"members": ["u2"]}); assert r.status_code == 200, r.text; return r.json()["id"]


def limits(monkeypatch, lo, hi):
    L = dict(BASE.get("limits") or {}); L.update(fadeMinSec=lo, fadeMaxSec=hi); monkeypatch.setitem(BASE, "limits", L)


@pytest.mark.parametrize("admin_on,user_on", [(False, False), (False, True), (True, False), (True, True)])
def test_in_force_is_admin_and_user(client, riya, monkeypatch, admin_on, user_on):
    monkeypatch.setitem(BASE["features"], "fadeChat", True)
    cid = chat(client, riya)
    if user_on: assert client.patch(f"/conv/{cid}", headers=riya, json={"fadeSec": 86400}).status_code == 200
    monkeypatch.setitem(BASE["features"], "fadeChat", admin_on)
    j = client.get("/conv", headers=riya).json(); c = next(x for x in j if x["id"] == cid)
    assert c["privacy"]["inForce"] is (admin_on and user_on) and c["privacy"]["offered"] is admin_on
    m = client.post(f"/conv/{cid}/messages", headers=riya, json={"text": "hello"}).json()
    with SessionLocal() as db: exp = db.get(M.ChatMsg, m["id"]).expires_at
    assert (exp is not None) is (admin_on and user_on)
    if admin_on and user_on:
        assert "removed from LoopVib 24 hours after" in c["privacy"]["words"] and "unrecoverable" not in c["privacy"]["words"] and c["privacy"]["since"]


def test_on_only_while_offered_and_inside_the_bounds_off_always(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "fadeChat", False); cid = chat(client, riya)
    assert client.patch(f"/conv/{cid}", headers=riya, json={"fadeSec": 3600}).status_code == 403
    assert client.patch(f"/conv/{cid}", headers=riya, json={"fadeSec": None}).status_code == 200
    monkeypatch.setitem(BASE["features"], "fadeChat", True); limits(monkeypatch, 86400, 86400)
    assert client.patch(f"/conv/{cid}", headers=riya, json={"fadeSec": 3600}).status_code == 400
    assert client.patch(f"/conv/{cid}", headers=riya, json={"fadeSec": 604800}).status_code == 400
    r = client.patch(f"/conv/{cid}", headers=riya, json={"fadeSec": 86400}); assert r.status_code == 200 and r.json()["privacy"]["options"] == [86400]


def test_the_sweep_removes_what_is_past_except_under_a_hold(client, riya, admin, monkeypatch):
    from app.chat_privacy import sweep
    monkeypatch.setitem(BASE["features"], "fadeChat", True)
    a, b = chat(client, riya), None
    with SessionLocal() as db:
        c2 = M.Conv(id="cp_held", members=["usr_riya", "u3"], group=False, created_by="usr_riya"); db.add(c2); db.flush()
        for cid, mid in ((a, "cp_m1"), ("cp_held", "cp_m2")): db.add(M.ChatMsg(id=mid, conv_id=cid, sender="usr_riya", kind="text", text="x", at=1, expires_at=2))
        db.add(M.ChatMsg(id="cp_m3", conv_id=a, sender="usr_riya", kind="text", text="y", at=1, expires_at=M.now_ms() + 3_600_000)); db.commit()
    assert client.put("/admin/conv/cp_held/hold", headers=riya, json={"kind": "legal", "reason": "court order 123"}).status_code == 403
    assert client.put("/admin/conv/cp_held/hold", headers=admin, json={"kind": "legal", "reason": "court order 123"}).status_code == 200
    with SessionLocal() as db: sweep(db)
    with SessionLocal() as db:
        assert db.get(M.ChatMsg, "cp_m1") is None and db.get(M.ChatMsg, "cp_m2") is not None and db.get(M.ChatMsg, "cp_m3") is not None
        assert db.scalar(__import__("sqlalchemy").select(M.Audit).where(M.Audit.action == "chat.hold")) is not None
    gone = client.delete("/admin/conv/cp_held/hold?reason=closed", headers=admin); assert gone.status_code == 200
    with SessionLocal() as db: sweep(db); assert db.get(M.ChatMsg, "cp_m2") is None



def test_the_hourly_job_goes_on_until_nothing_is_past_its_time(client, riya):
    from app.chat_privacy import sweep_all
    cid = chat(client, riya)
    with SessionLocal() as db: db.add_all([M.ChatMsg(id=f"cp_all{i}", conv_id=cid, sender="usr_riya", kind="text", text="x", at=1, expires_at=2) for i in range(5)]); db.commit()
    with SessionLocal() as db: assert sweep_all(db, batch=2) >= 5 and not [i for i in range(5) if db.get(M.ChatMsg, f"cp_all{i}")]


def test_global_master_and_the_glow_mode(client, riya, monkeypatch):
    from app.db import SessionLocal
    monkeypatch.setitem(BASE["features"], "fadeChat", True)
    g = client.post("/conv", headers=riya, json={"members": ["u4"], "module": "glow"}).json()["id"]
    assert client.patch(f"/conv/{g}", headers=riya, json={"fadeSec": 86400}).status_code == 403          # Glow's own switch is OFF
    monkeypatch.setitem(BASE["features"], "glowFadeChat", True)
    assert client.patch(f"/conv/{g}", headers=riya, json={"fadeSec": 86400}).status_code == 200
    monkeypatch.setitem(BASE["features"], "chatPrivacyMode", False)                                         # the global master
    assert client.patch(f"/conv/{g}", headers=riya, json={"fadeSec": 3600}).status_code == 403
    with SessionLocal() as db:
        from sqlalchemy import select
        assert db.scalar(select(M.Audit).where(M.Audit.action == "chat.privacy", M.Audit.detail.like(f"{g}%"))) is not None
