"""RAJI series posts (rji_series): the plan from the person's own words, the cards drawn on the stand-in picture server, the team's look, the person's post. No model here."""
import io, shutil
import pytest
from PIL import Image
from sqlalchemy import select
from app import models as M, rji_pictures as P, rji_series as S
from app.config_resolver import BASE
from app.db import SessionLocal
from app.feature_registry import META
AT = "http://127.0.0.1:7799"

def _png(w=256, h=256):
    f = io.BytesIO(); Image.new("RGB", (w, h), (40, 90, 180)).save(f, "PNG"); return f.getvalue()

@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setenv("RJI_PICTURE_SERVERS", AT)
    for k in ("rji", "rjiStudio", "rajiPictures", "rajiPictureClips", "rajiSeries"): monkeypatch.setitem(BASE["features"], k, True)

@pytest.fixture()
def up(client, admin, on, monkeypatch):
    asked = []; monkeypatch.setattr(P, "_ask", lambda cfg, words, w, h, t: (asked.append(words), _png(w // 4, h // 4))[1])
    assert client.put("/admin/raji/pictures", headers=admin, json={"server": AT}).status_code == 200
    assert client.post("/admin/raji/pictures/test", headers=admin).json()["ok"] is True; asked.clear(); return asked

def _round():
    from app.rji_studio import run_studio
    with SessionLocal() as db: return run_studio(db)

def test_off_as_shipped_and_registered(client, riya):
    assert BASE["features"]["rajiSeries"] is False and META["rajiSeries"][3] == ["rji", "rjiStudio", "rajiPictures"]
    assert client.get("/raji/series", headers=riya).status_code == 404

def test_the_plain_plan_keeps_only_the_persons_words():
    pack = S.PACKS["health"]; plan = S.plain_plan(pack, "carrot and ginger, beetroot, amla", 3)
    assert [c["items"][0]["name"] for c in plan["cards"]] == ["carrot", "ginger", "beetroot"] and plan["cards"][0]["title"] == "Day 1" and "3 cards" in plan["caption"]

def test_from_words_to_cards_to_the_persons_post(client, riya, admin, up, monkeypatch):
    monkeypatch.setattr(S, "model_plan", lambda *a, **k: None)      # no server model: the plain plan
    d = client.get("/raji/series", headers=riya).json(); assert d["left"] == 2 and [p["key"] for p in d["packs"]][:2] == ["health", "food"]
    r = client.post("/raji/series", headers=riya, json={"pack": "health", "words": "Seven morning juices: carrot and ginger, beetroot, amla, cucumber and mint", "cards": 4}); assert r.status_code == 200, r.json()
    j = r.json(); assert j["status"] == "queued" and j["of"] == 5 and j["cards"] == [] and j["left"] == 1
    assert _round() >= 1; assert len(up) == 4 and all(S.STYLE in w for w in up)      # four drawings asked, in the pack's style; the closing card is drawn here
    it = client.get("/raji/series", headers=riya).json()["items"][0]; assert it["status"] == "checking" and it["made"] == 5 and it["cards"] == []      # nothing shown before our staff's yes
    lst = client.get("/admin/raji/pictures/list?state=checking", headers=admin).json()["items"]; row = next(x for x in lst if x["id"] == j["id"]); assert row["kind"] == "series" and row["cards"] == 5
    assert client.get(f"/admin/raji/pictures/{j['id']}/image", headers=admin).json()["jpg"]
    assert client.post(f"/admin/raji/pictures/{j['id']}", headers=admin, json={"do": "show"}).json()["state"] == "done"
    it = client.get("/raji/series", headers=riya).json()["items"][0]; assert it["status"] == "done" and len(it["cards"]) == 5 and it["caption"].endswith("Made with RAJI.")
    with SessionLocal() as db: assert all(db.get(M.MediaFile, u.split("/")[-1].split(".")[0]).scan_status == "clean" for u in it["cards"])
    v = client.post(f"/raji/series/{j['id']}/video", headers=riya, json={"secEach": 2}); assert v.status_code == (200 if shutil.which("ffmpeg") else 503), v.json()
    assert client.delete(f"/raji/series/{j['id']}", headers=riya).json()["ok"] is True
    with SessionLocal() as db: assert not db.scalar(select(M.MediaFile).where(M.MediaFile.id == it["cards"][0].split("/")[-1].split(".")[0]))

def test_never_words_claims_and_the_daily_limit(client, riya, admin, up, monkeypatch):
    monkeypatch.setattr(S, "model_plan", lambda *a, **k: None)
    r = client.post("/raji/series", headers=riya, json={"pack": "health", "words": "seven juices that cure diabetes"}); assert r.status_code == 422 and "topic" in r.json()["detail"]
    bad = dict(S.plain_plan(S.PACKS["food"], "dal, rice", 2)); bad["caption"] = "Best dal in town, 50% off"
    monkeypatch.setattr(S, "plain_plan", lambda *a, **k: bad)
    r = client.post("/raji/series", headers=riya, json={"pack": "food", "words": "dal, rice"}); assert r.status_code == 422 and "claim" in r.json()["detail"]
    assert client.put("/admin/raji/series", headers=admin, json={"perDay": 1, "packs": {"food": {"on": False}}}).json()["packs"]["food"]["on"] is False
    assert client.post("/raji/series", headers=riya, json={"pack": "food", "words": "dal, rice"}).status_code == 422      # a topic that is off is not offered
    assert client.post("/raji/series", headers=riya, json={"pack": "travel", "words": "Ooty, Coonoor, Kotagiri"}).status_code == 422      # plan was replaced above: the claim check still holds

def test_admin_rows_and_a_new_topic(client, riya, admin, on):
    assert client.get("/admin/raji/series", headers=riya).status_code in (401, 403)
    d = client.get("/admin/raji/series", headers=admin).json(); assert d["perDay"] == 2 and set(d["packs"]) >= {"health", "food", "fitness", "travel", "study", "festival"} and d["ready"] is False
    assert client.put("/admin/raji/series", headers=admin, json={"packs": {"pets": {"on": True}}}).status_code == 422      # a new topic needs a name
    d = client.put("/admin/raji/series", headers=admin, json={"maxCards": 8, "packs": {"pets": {"name": "Pets", "never": ["Cure", " cure "]}, "health": {"cards": 5}}}).json()
    assert d["maxCards"] == 8 and d["packs"]["pets"]["never"] == ["cure"] and d["packs"]["pets"]["cards"] == 7 and d["packs"]["health"]["cards"] == 5 and d["packs"]["health"]["name"] == "Health and home recipes"
