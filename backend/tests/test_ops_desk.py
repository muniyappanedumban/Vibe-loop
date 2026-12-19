"""Ops desk (features.opsDesk, OFF): staff roster and on-duty list, time limits and the late list."""
import datetime as dt
from app import models as M, models_lift as L
from app.db import SessionLocal
from app.ops_desk import on_duty
from tests.test_shop_ads import sw  # noqa: F401

def test_off_by_default(client, admin):
    assert client.get("/admin/ops/roster", headers=admin).status_code == 404 and client.get("/admin/ops/late", headers=admin).status_code == 404

def test_roster_and_on_duty(client, admin, riya, sw):
    sw("opsDesk"); staff = client.get("/me", headers=admin).json()["id"]; who = client.get("/me", headers=riya).json()["id"]
    sh = {"staff": staff, "day": "2026-12-20", "start": "22:00", "end": "06:00"}
    assert client.put("/admin/ops/roster", headers=riya, json={"shifts": [sh], "reason": "night cover"}).status_code == 403
    assert client.put("/admin/ops/roster", headers=admin, json={"shifts": [{**sh, "staff": who}], "reason": "night cover"}).status_code == 422      # not staff
    assert client.put("/admin/ops/roster", headers=admin, json={"shifts": [{**sh, "start": "25:00"}], "reason": "night cover"}).status_code == 422
    assert client.put("/admin/ops/roster", headers=admin, json={"shifts": [sh], "note": "two refunds open", "reason": "night cover"}).status_code == 200
    v = client.get("/admin/ops/roster", headers=admin).json(); assert v["shifts"][0]["role"] == "support" and v["by"]
    at = lambda d, h: dt.datetime.fromisoformat(f"{d}T{h}")
    assert on_duty(v, at("2026-12-20", "23:00")) and on_duty(v, at("2026-12-21", "05:59")) and not on_duty(v, at("2026-12-21", "06:00")) and not on_duty(v, at("2026-12-20", "21:00"))
    assert "onDuty" in client.get("/admin/ops/on-duty", headers=admin).json()

def test_time_limits_and_late_list(client, admin, sw):
    sw("opsDesk")
    assert client.put("/admin/ops/sla", headers=admin, json={"lift": {"flying": 5}, "reason": "set limits"}).status_code == 422
    assert client.put("/admin/ops/sla", headers=admin, json={"shop": {"placed": 15}, "lift": {"asking": 10}, "reason": "set limits"}).status_code == 200
    with SessionLocal() as db:
        o = db.scalars(__import__("sqlalchemy").select(L.LiftOrder).limit(1)).first()
        if o: o.state, o.state_at = "asking", M.now_ms() - 60 * 60_000; db.commit(); oid = o.id
        else: oid = None
    r = client.get("/admin/ops/late", headers=admin).json(); assert "late" in r
    if oid: assert any(x["id"] == oid and x["kind"] == "ride" and x["lateMin"] >= 49 for x in r["late"])
