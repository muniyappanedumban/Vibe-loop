"""The media and call cost estimate (media_costs.py): off by default, prices only from the admin, lines = measured quantity x price."""
from app import media_costs as MC
from app import models as M
from app.db import SessionLocal
from app.models_group_calls import GroupCall
from tests.test_calls_v2 import set_features

R = {"storagePerGBMonth": 200, "trafficPerGB": 700, "transcodePerMin": 50, "turnPerGB": 3000, "sfuPerPersonMin": 10,
     "hlsSizes": 4, "relaySharePct": 50, "voiceKbps": 40, "videoKbps": 800}

def test_off_then_lines_from_measured_use(client, admin):
    assert client.get("/admin/media-costs/model", headers=admin).status_code == 404
    set_features(client, admin, mediaCostModel=True)
    was = client.get("/admin/media-costs/rates", headers=admin).json()["rates"]
    assert all(was[k] == 0 for k in ("storagePerGBMonth", "trafficPerGB", "transcodePerMin", "turnPerGB", "sfuPerPersonMin"))   # no made-up prices
    assert client.put("/admin/media-costs/rates", headers=admin, json={"rates": R, "was": was, "reason": "x"}).status_code == 422
    r0 = client.put("/admin/media-costs/rates", headers=admin, json={"rates": R, "was": was, "reason": "price page Dec"}); assert r0.status_code == 200, r0.text
    assert client.put("/admin/media-costs/rates", headers=admin, json={"rates": R, "was": was, "reason": "again"}).status_code == 409
    now = MC._month_now(); a, _ = MC._span(now); t = a + 3_600_000
    with SessionLocal() as db:
        db.add(M.Call(caller_id="usr_riya", callee_id="u1", media="video", status="ended", started_at=t, answered_at=t, ended_at=t + 600_000))
        db.add(GroupCall(conv_id=db.scalars(__import__("sqlalchemy").select(M.Conv.id).limit(1)).first(), started_by="u1", media="audio", participants=["u1", "u2", "u3"], started_at=t, ended_at=t + 120_000))
        db.commit()
    MC.count_out(2 * 10**9)
    with SessionLocal() as db: MC._flush(db)
    r = client.get("/admin/media-costs/model", headers=admin).json(); L = {x["part"]: x for x in r["lines"]}
    assert r["callMinutes"]["video"] >= 10 and L["sfu"]["qty"] >= 6 and L["traffic"]["qty"] >= 2 and r["notCounted"] == []
    assert all(x["cost"] == round(x["qty"] * x["price"]) for x in r["lines"]) and r["total"] == sum(x["cost"] for x in r["lines"])
    assert L["turn"]["qty"] >= round(600 * 800_000 / 8 * 2 / 10**9 * 0.5, 3) - 0.001
    assert client.get("/admin/media-costs/model?month=2099-01", headers=admin).status_code == 400

def test_traffic_not_kept_while_off(client, admin):
    set_features(client, admin, mediaCostModel=False); MC.count_out(10**9)
    with SessionLocal() as db:
        before = (db.get(M.KV, (MC.NS, MC._month_now())) or M.KV(value={})).value or {}
        MC._flush(db); after = (db.get(M.KV, (MC.NS, MC._month_now())) or M.KV(value={})).value or {}
    assert before.get("trafficBytes") == after.get("trafficBytes")
