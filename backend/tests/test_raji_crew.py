"""RAJI skills, skill maker, crew, LoopVib research (owner 21 Dec): all OFF, LoopVib data only, nothing sent, admin control."""
import pytest
from app import models as M, models_shop as S
from app.config_resolver import BASE
from app.db import SessionLocal
from app.rji_ai import ENGINES

FLAGS = ("rajiSkills", "rajiSkillMaker", "rajiCrew", "rajiLoopResearch")

@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("rji", *ENGINES): monkeypatch.setitem(BASE["features"], k, True)

def _store(name, kind, town):
    with SessionLocal() as db:
        uid = db.query(M.User.id).first()[0]
        s = S.ShopStore(owner_id=uid, name=name, kind=kind, town=town, state="open"); db.add(s); db.commit(); return s.id

def test_all_off_by_default(client, riya, on):
    assert all(BASE["features"][k] is False for k in FLAGS)
    assert client.get("/raji/skills", headers=riya).status_code == 404
    assert client.get("/raji/research?q=bakery in Salem", headers=riya).status_code == 404
    assert client.post("/raji/crew/run", headers=riya, json={"goal": "find bakeries in Salem"}).status_code == 404

def test_research_is_loopvib_only(client, riya, on, monkeypatch):
    monkeypatch.setitem(BASE["features"], "rajiLoopResearch", True)
    _store("Salem Sweets Bakery", "bakery", "Salem"); _store("Erode Bakes", "bakery", "Erode")
    r = client.get("/raji/research?q=bakery in Salem", headers=riya).json()
    assert r["town"] == "Salem" and [x["name"] for x in r["items"]] == ["Salem Sweets Bakery"] and "LoopVib" in r["source"]

def test_skills_maker_and_limit(client, riya, on, monkeypatch):
    for k in FLAGS: monkeypatch.setitem(BASE["features"], k, True)
    m = client.post("/raji/skills/make", headers=riya, json={"text": "find bakery in Salem, then write an enquiry"}).json()
    assert [s["do"] for s in m["steps"]] == ["research", "draft"] and m["saved"] is False
    s = client.put("/raji/skills", headers=riya, json={"name": m["name"], "steps": m["steps"]}); assert s.status_code == 200
    assert client.get("/raji/skills", headers=riya).json()["mine"][0]["id"] == s.json()["id"]
    run = client.post("/raji/skills/run", headers=riya, json={"steps": m["steps"]}).json()["steps"]
    assert run[0]["do"] == "research" and run[1]["do"] == "draft"

def test_crew_sends_nothing(client, riya, on, monkeypatch):
    monkeypatch.setitem(BASE["features"], "rajiCrew", True)
    r = client.post("/raji/crew/run", headers=riya, json={"goal": "bakery in Salem"}).json()
    assert [t["who"] for t in r["thread"]] == ["Research helper", "Sales helper", "Writing helper", "Planner"] and "Nothing was sent" in r["note"]
    assert client.get("/raji/crew", headers=riya).json()["items"][0]["goal"] == "bakery in Salem"

def test_adminides_and_needs_permission(client, riya, admin, on, monkeypatch):
    monkeypatch.setitem(BASE["features"], "rajiSkills", True)
    assert client.get("/admin/raji/skills", headers=riya).status_code in (401, 403)
    assert client.put("/admin/raji/skills", headers=admin, json={"limit": 1, "hidden": ["find"]}).status_code == 200
    ids = [x["id"] for x in client.get("/raji/skills", headers=riya).json()["ready"]]
    assert not any(i.startswith("find:") for i in ids)
    st = [{"do": "research", "arg": "x"}]
    assert client.put("/raji/skills", headers=riya, json={"name": "one", "steps": st}).status_code == 200
    assert client.put("/raji/skills", headers=riya, json={"name": "two", "steps": st}).status_code == 429

def test_chart_card_draws_own_numbers_and_is_off():
    from app import studio_render as R
    assert BASE["features"]["studioCharts"] is False and R.charts_on() is False
    assert R.chart_pic({"kind": "chart", "bars": []}, 1080, 1920) is None
    t = R.chart_pic({"kind": "chart", "value": "Sales this week", "bars": [{"label": "Mon", "value": 12}, {"label": "Tue", "value": 30.5}]}, 1080, 1920)
    if t is None: pytest.skip("no font on this machine")
    im, x, y, how = t
    assert im.width < 1080 and 0 <= y <= 1920 - im.height and how == "left" and im.getbbox()
