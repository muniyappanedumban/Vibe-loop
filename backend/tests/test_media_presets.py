from app.db import SessionLocal
from app import models as M
from tests.conftest import login

P = [{"id": "chai_glow", "lens": "chai", "name": "Chai glow", "i18n": {"ta": "டீ ஒளி"}, "params": {"light": 0.2, "warmth": 0.4}, "sort": 2},
     {"id": "south_only", "lens": "warm", "name": "South", "zones": ["IN-NORTHEAST"], "sort": 1},
     {"id": "no_teens", "lens": "noir", "name": "Noir", "teen": False},
     {"id": "off", "lens": "cool", "name": "Off", "enabled": False}]


def test_put_validate_and_serve(client, admin):
    client.put("/admin/rights/settings", json={"enforce": False}, headers=admin)  # rights gating is covered in test_rights.py
    assert client.put("/admin/media/presets", json=[{**P[0], "lens": "nope"}], headers=admin).status_code == 400
    assert client.put("/admin/media/presets", json=[{**P[0], "params": {"light": 0.9}}], headers=admin).status_code == 400
    assert client.put("/admin/media/presets", json=[P[0], P[0]], headers=admin).status_code == 400
    assert client.put("/admin/media/presets", json=[{**P[0], "evil": 1}], headers=admin).status_code == 400
    assert client.put("/admin/media/presets", json=[P[0]] * 0 + [{**P[0], "id": f"p{i:02d}"} for i in range(61)], headers=admin).status_code == 400
    r = client.put("/admin/media/presets", json=P, headers=admin); assert r.status_code == 200 and r.json()["configVersion"]
    ids = lambda cfg: [p["id"] for p in cfg["media"]["presets"]]  # noqa: E731
    north = client.get("/app-config?country=XX").json()
    assert ids(north) == ["no_teens", "chai_glow"]  # sorted by sort then id; disabled + other-zone hidden (India-only: every viewer is IN; default zone is not IN-NORTHEAST)
    db = SessionLocal(); assert db.query(M.Audit).filter_by(action="media.presets").count() == 1; db.close()

def test_teen_hidden_and_rbac(client, admin):
    client.put("/admin/rights/settings", json={"enforce": False}, headers=admin)
    client.put("/admin/media/presets", json=P, headers=admin)
    db = SessionLocal(); u = db.get(M.User, "u5"); u.profile = {**(u.profile or {}), "teen": True}; u.role = "moderator"; db.commit(); email = u.email; db.close()
    h = login(client, email)
    assert "no_teens" not in [p["id"] for p in client.get("/app-config", headers=h).json()["media"]["presets"]]
    assert client.put("/admin/media/presets", json=P, headers=h).status_code == 403
    assert client.get("/admin/media/presets", headers=h).status_code == 403
