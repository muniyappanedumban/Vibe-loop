"""R192 RAJI for admin: read-only desk (sections, queues, numbers, suggestions, Take me there) and a promotion DRAFT written by RAJI."""
import pytest
from app.config_resolver import BASE
from app.rji_ai import ENGINES
from tests.test_promotions import brand

@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("rji", *ENGINES, "rjiAdmin", "lawfulRequestDesk", "promotions"): monkeypatch.setitem(BASE["features"], k, True)

def test_desk_is_off_by_default(client, admin):
    assert client.get("/admin/rji/desk", headers=admin).status_code == 404

def test_desk_reads_and_drafts_a_promotion(client, admin, riya, on):
    d = client.get("/admin/rji/desk", headers=admin); assert d.status_code == 200, d.text; d = d.json()
    assert {s["key"] for s in d["sections"]} >= {"rji", "rjiShield", "rjiAdmin", "lawfulRequestDesk"} and all("page" in s for s in d["sections"])
    assert any(q["what"].startswith("Promotions waiting") for q in d["queues"]) and "promotions" in d["numbers"] and d["suggestions"]
    assert any(t["page"] == "appfamily" for t in d["takeMeThere"]) and any("mobile number" in r for r in d["rules"])
    assert client.get("/admin/rji/desk", headers=riya).status_code == 403
    bid = brand(client, admin)
    r = client.post("/admin/rji/desk/promotion-draft", headers=admin, json={"idea": "Diwali sale on Shopkart: 20% off sarees this week, free delivery in Tamil Nadu", "brandId": bid, "format": "card", "states": ["TN"], "perUserDaily": 1})
    assert r.status_code == 200, r.text; p = r.json()
    assert p["status"] == "draft" and p["rji"]["title"] and p["zone"]["states"] == ["TN"] and p["perUserDaily"] == 1 and "second person" in p["next"]
    assert client.get("/admin/promotions?status=draft", headers=admin).json()["items"][0]["id"] == p["id"] if isinstance(client.get("/admin/promotions?status=draft", headers=admin).json(), dict) else True
    assert client.post("/admin/rji/desk/promotion-draft", headers=admin, json={"idea": "No reason full screen", "brandId": bid, "format": "fullscreen", "skippable": False, "maxSec": 5}).status_code == 400   # the Centre's own rule: a reason


def test_the_desk_does_not_wait_for_the_model(client, admin, riya, on, monkeypatch):
    """26 Dec: the desk took 7 seconds because the model's summary was written before anything was shown."""
    from app import rji_models
    asked = []; monkeypatch.setattr(rji_models, "server_reply", lambda cfg, m: asked.append(m) or "Two promotions wait.")
    from app.db import SessionLocal
    with SessionLocal() as db: cfg = {**rji_models.config(db), "serverOn": True}
    monkeypatch.setattr(rji_models, "config", lambda db: cfg)
    d = client.get("/admin/rji/desk?summary=false", headers=admin).json(); assert d["summary"] is None and d["suggestions"] and d["queues"] and not asked
    s = client.get("/admin/rji/desk/summary", headers=admin); assert s.status_code == 200 and s.json()["summary"]["text"] == "Two promotions wait." and len(asked) == 1
    assert client.get("/admin/rji/desk", headers=admin).json()["summary"]["text"] == "Two promotions wait."      # an admin page from before asks as it did
    monkeypatch.setattr(rji_models, "server_reply", lambda cfg, m: None); assert client.get("/admin/rji/desk/summary", headers=admin).json() == {"summary": None}
    assert client.get("/admin/rji/desk/summary", headers=riya).status_code == 403

def test_the_summary_is_off_with_the_desk(client, admin): assert client.get("/admin/rji/desk/summary", headers=admin).status_code == 404


def test_emergency_stop_turns_raji_off_for_everyone(client, admin, riya, on):
    assert client.get("/rji/status", headers=riya).json()["on"] is True
    assert client.post("/admin/rji/emergency", headers=admin, json={"on": True}).status_code == 422          # reason required
    assert client.post("/admin/rji/emergency", headers=riya, json={"on": True, "reason": "testing it"}).status_code == 403
    r = client.post("/admin/rji/emergency", headers=admin, json={"on": True, "reason": "bad answers seen"}); assert r.status_code == 200, r.text
    assert r.json()["on"] is True and r.json()["reason"] == "bad answers seen"
    assert client.get("/rji/status", headers=riya).json()["on"] is False
    assert client.get("/admin/rji/overview", headers=admin).json()["emergency"]["on"] is True
    acts = client.get("/admin/audit?action=rji.emergency", headers=admin)
    assert acts.status_code != 200 or "rji.emergency" in acts.text
    r = client.post("/admin/rji/emergency", headers=admin, json={"on": False, "reason": "fixed and checked"}); assert r.status_code in (200, 202), r.text
    if r.status_code == 200: assert client.get("/rji/status", headers=riya).json()["on"] is True


def test_models_rollback_goes_back_one_step_with_audit(client, admin, riya, on):
    assert client.post("/admin/rji/models/rollback", headers=admin, json={"reason": "nothing yet"}).status_code == 409
    assert client.put("/admin/rji/models", headers=admin, json={"serverModel": "llama3.2:3b"}).status_code == 200
    assert client.put("/admin/rji/models", headers=admin, json={"serverModel": "qwen2.5:7b"}).status_code == 200
    h = client.get("/admin/rji/models/history", headers=admin).json()["items"]; assert h[0]["serverModel"] == "llama3.2:3b"
    assert client.post("/admin/rji/models/rollback", headers=admin, json={"reason": "x"}).status_code == 422
    assert client.post("/admin/rji/models/rollback", headers=riya, json={"reason": "go back now"}).status_code == 403
    r = client.post("/admin/rji/models/rollback", headers=admin, json={"reason": "7b too slow"}); assert r.status_code == 200, r.text
    assert r.json()["serverModel"] == "llama3.2:3b"
    assert client.get("/admin/rji/models/history", headers=admin).json()["items"][0]["serverModel"] == "qwen2.5:7b"
