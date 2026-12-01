"""R50 Smart Filters (owner, confirmed 2 Dec): OFF until the admin switches the master, the collection and the mode on; templates are
drafted, published, disabled and restored with every version kept and audited; a person can be kept away; nothing personal or precise
is ever in a template (places and times are placeholders the phone fills from what the person chose)."""
import pytest
from tests.test_admin_roles import as_role
from app.db import SessionLocal
from app import models as M

R = {"reason": "R50 smart filters test"}
T = {"type": "time", "name": "Golden hour clock", "category": "Golden hour", "text": {"en": "GOLDEN HOUR · {time}", "ta": "பொன் மாலை · {time}"},
     "style": {"font": "NotoSansTamil", "size": 42, "color": "#FFD27A", "shadow": {"blur": 6}, "animation": "fade", "hours": 12, "position": {"x": 0.5, "y": 0.8}}}

def base_on(client, admin, **extra):
    from app.config_resolver import layers
    with SessionLocal() as db: b = dict(layers(db).get("base") or {})
    f = {**(b.get("features") or {}), "smartFilters": True, "sfTime": True, **extra}
    d = b.get("defaults") or {}; g = d.get("glow") or {}
    b = {**b, "features": f, "defaults": {**d, "glow": {**g, "smartFilters": {"time": True}}}}
    assert client.put("/admin/config/base", headers=admin, json=b).status_code == 200

def make(client, admin, **over):
    r = client.post("/admin/smart-filters/templates", headers=admin, json={**T, **over}); assert r.status_code == 200, r.text; return r.json()

def test_off_by_default_nothing_is_offered(client, admin, riya):
    t = make(client, admin); client.post(f"/admin/smart-filters/templates/{t['id']}/publish", headers=admin, json=R)
    assert client.get("/smart-filters", headers=riya).json() == {"types": [], "templates": [], "switches": client.get("/smart-filters", headers=riya).json()["switches"]}
    assert client.get("/smart-filters", headers=riya).json()["switches"]["smartFilters"] is False

def test_master_collection_and_mode_all_needed(client, admin, riya):
    t = make(client, admin); client.post(f"/admin/smart-filters/templates/{t['id']}/publish", headers=admin, json=R)
    base_on(client, admin)
    g = client.get("/smart-filters?mode=glow", headers=riya).json(); assert g["types"] == ["time"] and [x["id"] for x in g["templates"]] == [t["id"]]
    assert client.get("/smart-filters?mode=hush", headers=riya).json()["templates"] == []         # Hush doesn't have it on
    assert "history" not in g["templates"][0] and "by" not in g["templates"][0]
    assert g["templates"][0]["text"] == {"en": "GOLDEN HOUR · {time}"}                               # multilingual off: English only
    base_on(client, admin, sfMultilingual=True)
    assert set(client.get("/smart-filters?lang=ta", headers=riya).json()["templates"][0]["text"]) == {"en", "ta"}

def test_drafts_publish_disable_restore_and_history(client, admin, riya):
    base_on(client, admin); t = make(client, admin); tid = t["id"]
    assert client.get("/smart-filters", headers=riya).json()["templates"] == []                     # a draft isn't offered
    p = client.post(f"/admin/smart-filters/templates/{tid}/publish", headers=admin, json=R).json(); assert p["state"] == "published" and p["version"] == 2
    e = client.put(f"/admin/smart-filters/templates/{tid}", headers=admin, json={"version": 2, "name": "Sunset clock"}).json()
    assert e["state"] == "draft" and e["name"] == "Sunset clock" and client.get("/smart-filters", headers=riya).json()["templates"] == []   # an edit is a draft again
    assert client.put(f"/admin/smart-filters/templates/{tid}", headers=admin, json={"version": 2, "name": "x y z"}).status_code == 409   # stale
    r = client.post(f"/admin/smart-filters/templates/{tid}/restore", headers=admin, json={"version": 2, **R}).json()
    assert r["name"] == "Golden hour clock" and r["state"] == "draft" and r["version"] == 4 and [h["what"] for h in r["history"]][:2] == ["restore", "edit"]
    client.post(f"/admin/smart-filters/templates/{tid}/publish", headers=admin, json=R)
    assert client.post(f"/admin/smart-filters/templates/{tid}/disable", headers=admin, json=R).json()["state"] == "disabled"
    assert client.get("/smart-filters", headers=riya).json()["templates"] == []
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action.like("smartfilter.%")).count() >= 6
    assert client.request("DELETE", f"/admin/smart-filters/templates/{tid}", headers=admin, json=R).json() == {"ok": True}

def test_a_person_can_be_kept_away_and_plans_limit(client, admin, riya):
    base_on(client, admin); t = make(client, admin); client.post(f"/admin/smart-filters/templates/{t['id']}/publish", headers=admin, json=R)
    p = make(client, admin, name="Members clock", plans=["plan_backstage"]); client.post(f"/admin/smart-filters/templates/{p['id']}/publish", headers=admin, json=R)
    assert [x["id"] for x in client.get("/smart-filters", headers=riya).json()["templates"]] == [t["id"]]   # not on that plan
    assert client.put("/admin/smart-filters/users/usr_riya", headers=admin, json={"blocked": True, **R}).status_code == 200
    assert client.get("/smart-filters", headers=riya).json()["templates"] == []
    client.put("/admin/smart-filters/users/usr_riya", headers=admin, json={"blocked": False, **R})
    assert client.get("/smart-filters", headers=riya).json()["templates"]

@pytest.mark.parametrize("bad", [{"type": "gps"}, {"text": "Here: 12.97163, 77.59456"}, {"text": "{lat} {lng}"}, {"style": {"color": "red"}},
                                 {"style": {"script": "x"}}, {"style": {"size": 900}}, {"style": {"font": "https://x.example/f.ttf"}},
                                 {"style": {"animation": "explode"}}, {"style": {"position": {"x": 2, "y": 0}}}, {"text": {"xx": "hi"}}, {"name": ""}])
def test_templates_are_checked(client, admin, bad):
    assert client.post("/admin/smart-filters/templates", headers=admin, json={**T, **bad}).status_code == 422

def test_staff_only(client, riya):
    assert client.get("/admin/smart-filters/templates", headers=riya).status_code == 403
    assert client.get("/admin/smart-filters/templates", headers=as_role(client, "analyst")).status_code == 403
