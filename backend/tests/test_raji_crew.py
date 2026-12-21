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

# ---- part 2 (owner 21 Dec, ideas 8-12) ----
from tests.conftest import login
@pytest.fixture()
def arjun(client): return login(client, "u2@demo.vibeloop.app")
FLAGS2 = ("rajiSkillChains", "rajiSharedSkills", "rajiCrewSchedule", "rajiReplyDrafts", "rajiPriceWatch")

def test_part2_off_by_default(client, riya, on, monkeypatch):
    monkeypatch.setitem(BASE["features"], "rajiSkills", True)
    assert all(BASE["features"][k] is False for k in FLAGS2)
    for path in ("/raji/skills/shared", "/raji/schedule", "/raji/replies", "/raji/pricewatch"): assert client.get(path, headers=riya).status_code == 404
    assert client.post("/raji/chains/run", headers=riya, json={"ids": ["a", "b"]}).status_code == 404

def _two_skills(client, h):
    return [client.put("/raji/skills", headers=h, json={"name": n, "steps": [{"do": "research", "arg": "bakery in Salem"}]}).json()["id"] for n in ("one", "two")]

def test_chain_one_step_at_a_time(client, riya, on, monkeypatch):
    for k in FLAGS + FLAGS2: monkeypatch.setitem(BASE["features"], k, True)
    ids = _two_skills(client, riya)
    a = client.post("/raji/chains/run", headers=riya, json={"ids": ids, "at": 0}).json(); assert a["skill"] == "one" and a["next"] == 1
    b = client.post("/raji/chains/run", headers=riya, json={"ids": ids, "at": 1}).json(); assert b["skill"] == "two" and b["next"] is None

def test_shared_skill_add_and_admin_hide(client, riya, arjun, admin, on, monkeypatch):
    for k in FLAGS + FLAGS2: monkeypatch.setitem(BASE["features"], k, True)
    sid = _two_skills(client, riya)[0]; sh = client.post(f"/raji/skills/{sid}/share", headers=riya).json()
    assert any(x["id"] == sh["id"] for x in client.get("/raji/skills/shared", headers=arjun).json()["items"])
    assert client.post(f"/raji/skills/shared/{sh['id']}/add", headers=arjun).json()["from"] == sh["id"]
    assert client.put("/admin/raji/shared-skills", headers=arjun, json={"hidden": [sh["id"]]}).status_code == 403
    assert client.put("/admin/raji/shared-skills", headers=admin, json={"hidden": [sh["id"]]}).status_code == 200
    assert client.get("/raji/skills/shared", headers=arjun).json()["items"] == []
    assert client.post(f"/raji/skills/shared/{sh['id']}/add", headers=arjun).status_code == 404

def test_schedule_runs_once_and_sends_nothing(client, riya, on, monkeypatch):
    for k in FLAGS + FLAGS2: monkeypatch.setitem(BASE["features"], k, True)
    from app import raji_crew2 as R
    sid = _two_skills(client, riya)[0]
    assert client.put("/raji/schedule", headers=riya, json={"skill": sid, "hour": 8, "days": [0, 1, 2, 3, 4, 5, 6]}).status_code == 200
    at8 = 1797830000000 - (1797830000000 % 86_400_000) + (8 * 60 - 330) * 60_000 + 60_000      # 08:01 India time
    with SessionLocal() as db: assert R.run_due(db, at8) == 1 and R.run_due(db, at8 + 60_000) == 0
    j = client.get("/raji/schedule", headers=riya).json(); assert j["runs"][0]["name"] == "one"
    monkeypatch.setitem(BASE["features"], "rajiCrewSchedule", False)
    with SessionLocal() as db: assert R.run_due(db, at8 + 86_400_000) == 0

def test_reply_drafts_only_unanswered_on_my_posts(client, riya, arjun, on, monkeypatch):
    monkeypatch.setitem(BASE["features"], "rajiReplyDrafts", True)
    p = client.post("/posts", headers=riya, json={"kind": "thought", "text": "Salem mangoes are here"}).json()["id"]
    c = client.post(f"/posts/{p}/comments", headers=arjun, json={"text": "Where can I buy them?"})
    assert c.status_code == 200, c.text
    items = client.get("/raji/replies", headers=riya).json()["items"]; assert [x["text"] for x in items] == ["Where can I buy them?"]
    assert "Where can I buy them?" not in [x["text"] for x in client.get("/raji/replies", headers=arjun).json()["items"]]

def test_price_watch_needs_shop_price_history(client, riya, on, monkeypatch):
    monkeypatch.setitem(BASE["features"], "rajiPriceWatch", True)
    assert client.get("/raji/pricewatch", headers=riya).status_code == 404
    for k in ("shop", "priceHistory"): monkeypatch.setitem(BASE["features"], k, True)
    assert client.get("/raji/pricewatch", headers=riya).json()["items"] == []

# ---- Studio chapters (owner 21 Dec, idea 1) ----
def test_chapters_owner_sets_others_see(client, riya, arjun, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    with SessionLocal() as db:
        p = M.Post(id="p_chap1", author_id="usr_riya", kind="motion", text="Salem walk", media_kind="video", media_url="/media/abc.mp4"); db.add(p); db.commit()
    assert client.get("/posts/p_chap1/chapters", headers=riya).status_code == 404       # OFF
    monkeypatch.setitem(BASE["features"], "studioChapters", True)
    assert client.put("/posts/p_chap1/chapters", headers=arjun, json={"items": [{"at": 10, "name": "x"}]}).status_code == 404
    assert client.put("/posts/p_chap1/chapters", headers=riya, json={"items": [{"at": 30, "name": "Market"}, {"at": 32, "name": "Too close"}]}).status_code == 400
    r = client.put("/posts/p_chap1/chapters", headers=riya, json={"items": [{"at": 30, "name": "Market"}]}).json()
    assert [x["name"] for x in r["items"]] == ["Start", "Market"]
    assert [x["at"] for x in client.get("/posts/p_chap1/chapters", headers=arjun).json()["items"]] == [0.0, 30.0]

# ---- Studio two-camera cut (owner 21 Dec, idea 3) ----
def test_angles_line_up_by_sound_and_off_by_default(client, riya):
    from app.studio_angles import best_offset
    a = [0.0] * 300; a[120] = 50.0; a[121] = 30.0           # a clap at 1.2 s in A
    b = [0.0] * 400; b[270] = 50.0; b[271] = 30.0           # the same clap at 2.7 s in B
    off, sure = best_offset(a, b, most=3.0); assert abs(off - 1.5) < 0.011 and sure > 0.9
    assert client.post("/studio/angles/sync", headers=riya, json={"a": "/media/a.mp4", "b": "/media/b.mp4"}).status_code == 404

# ---- version pairs (owner 21 Dec, idea 7) ----
def test_version_pair_shows_b_to_half_and_keeps(client, riya, arjun, monkeypatch):
    from app import config
    from app.version_pairs import side
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    with SessionLocal() as db:
        db.add(M.Post(id="p_pair1", author_id="usr_riya", kind="motion", text="Title A", media_kind="video", media_url="/media/abc.mp4", edit={})); db.commit()
    assert client.put("/posts/p_pair1/pair", headers=riya, json={"text": "Title B"}).status_code == 404       # OFF
    monkeypatch.setitem(BASE["features"], "versionPairs", True)
    assert client.put("/posts/p_pair1/pair", headers=arjun, json={"text": "x"}).status_code == 404
    assert client.put("/posts/p_pair1/pair", headers=riya, json={"text": "Title B"}).status_code == 200
    want = "Title B" if side("u2", "p_pair1") == "b" else "Title A"
    assert client.get("/posts/p_pair1", headers=arjun).json()["text"] == want
    assert client.get("/posts/p_pair1", headers=riya).json()["text"] == "Title A"          # the author sees A
    r = client.get("/posts/p_pair1/pair", headers=riya).json(); assert r["running"] and r["b"]["text"] == "Title B" and r["a"]["viewers"] == 0
    assert client.post("/posts/p_pair1/pair/keep", headers=riya, json={"side": "b"}).json()["kept"] == "b"
    assert client.get("/posts/p_pair1", headers=arjun).json()["text"] == "Title B"

def test_raji_script_off_and_needs_camera_script(client, riya, on, monkeypatch):
    assert client.post("/raji/script", headers=riya, json={"topic": "Salem mangoes"}).status_code == 404
    monkeypatch.setitem(BASE["features"], "rajiScript", True)
    assert client.post("/raji/script", headers=riya, json={"topic": "Salem mangoes"}).status_code == 404       # cameraScript OFF
    for k in ("makeCamera", "cameraScript"): monkeypatch.setitem(BASE["features"], k, True)
    assert client.post("/raji/script", headers=riya, json={"topic": "Salem mangoes"}).status_code in (200, 503)
