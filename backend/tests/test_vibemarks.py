"""R166 VibeMarks: ids unique and well-formed; OFF = the app gets nothing (today's icons); a draft goes live only when a SECOND
staff member publishes it; versions roll back; taking art off keeps it in history. Every row has a built-in icon or a text label."""
import json, pathlib, re
from app import models as M
from app.vibemarks import LIB
from app.config_resolver import BASE

ROOT = pathlib.Path(__file__).resolve().parents[2]


def test_library_ids_unique_named_and_mirrored():
    ids = [r["id"] for r in LIB]
    assert len(ids) == len(set(ids)) and all(re.fullmatch(r"VL_[A-Z]+_[A-Z0-9_]+", i) for i in ids)
    assert all(r["name"] for r in LIB) and BASE["features"]["vibeMarks"] is False
    assert json.loads((ROOT / "mobile/src/lib/vibemarks.json").read_text()) == LIB


def test_off_then_two_person_publish_and_rollback(client, riya, admin, monkeypatch):
    from app.db import SessionLocal
    from app.cache import cache
    db = SessionLocal(); db.add(M.MediaFile(id="vmimg1", owner_id="usr_admin", kind="image", mime="image/png", size=10)); db.add(M.MediaFile(id="vmimg2", owner_id="usr_admin", kind="image", mime="image/png", size=10)); db.commit(); db.close()
    assert client.get("/vibemarks", headers=riya).json() == {}
    body = {"light": "/media/vmimg1.png", "alt": "Home"}
    assert client.put("/admin/vibemarks/VL_NAV_HOME", headers=admin, json=body).status_code == 200
    assert client.post("/admin/vibemarks/VL_NAV_HOME/publish", headers=admin).status_code == 403      # the drafter can't publish
    from tests.conftest import login
    db = SessionLocal(); x = db.get(M.User, "u5"); x.role = "owner"; email = x.email; db.commit(); db.close()
    second = login(client, email)                                                                              # a real second staff member
    assert client.put("/admin/vibemarks/VL_NAV_HOME", headers=second, json={**body, "light": "/media/vmimg2.png"}).status_code == 400   # not their upload
    r = client.post("/admin/vibemarks/VL_NAV_HOME/publish", headers=second); assert r.status_code == 200, r.text
    assert r.json()["live"]["version"] == 1
    monkeypatch.setitem(BASE["features"], "vibeMarks", True); cache.clear()
    assert client.get("/vibemarks", headers=riya).json()["VL_NAV_HOME"]["light"] == "/media/vmimg1.png"
    assert client.post("/admin/vibemarks/VL_NAV_HOME/off", headers=admin).json()["live"] is None
    assert "VL_NAV_HOME" not in client.get("/vibemarks", headers=riya).json()
    assert client.post("/admin/vibemarks/VL_NAV_HOME/rollback", headers=admin, json={"version": 1}).json()["live"]["light"] == "/media/vmimg1.png"
    assert client.put("/admin/vibemarks/VL_NOPE", headers=admin, json=body).status_code == 404
