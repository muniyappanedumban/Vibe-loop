from app import focus_modes as FM, models as M
from app.db import SessionLocal

def _me(c, h): return c.get("/me", headers=h).json()

def test_focus_modes_flow(client, riya, admin):
    assert client.get("/me/focus", headers=riya).json()["current"] is None
    r = client.post("/me/focus/activate", json={"mode": "sleep", "minutes": 60}, headers=riya).json()
    assert r["current"] == "sleep"
    assert client.put("/me/focus/sleep", json={"allowContacts": ["u1"], "mute": {"glow": False}}, headers=riya).status_code == 200
    db = SessionLocal()
    try:
        u = db.get(M.User, "usr_riya")
        assert FM.gate(db, u, "social", {}) is True            # Glow not muted in this mode
        assert FM.gate(db, u, "chat", {"params": {"id": "nope"}}) is False  # Hush held back
        assert FM.data(u)["stats"]["sleep"] == 1; db.commit()
    finally: db.close()
    assert client.get("/me/focus/insight", headers=riya).json()["heldBack"]["sleep"] == 1
    # admin switches the Sleep quick toggle off for Hush and Glow -> activation refused
    for app in ("hush", "glow"):
        client.put("/admin/catalog10k/switch", json={"changes": [{"key": FM.iid("sleep", "toggle"), "app": app, "on": False}]}, headers=admin)
    assert client.post("/me/focus/activate", json={"mode": "sleep"}, headers=riya).status_code == 403
    assert client.get("/me/focus", headers=riya).json()["current"] is None   # active mode no longer applies
    assert client.put("/me/focus/work", json={"schedule": {"from": 9, "to": 18, "days": [0, 1, 2, 3, 4]}}, headers=riya).json()["modes"]["work"]["schedule"]["days"] == [0, 1, 2, 3, 4]
    assert client.delete("/me/focus/work", headers=riya).json()["modes"]["work"]["schedule"] is None
    assert client.post("/me/focus/activate", json={"mode": "bogus"}, headers=riya).status_code == 400
