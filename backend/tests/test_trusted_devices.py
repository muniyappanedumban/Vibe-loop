from app import models as M
from app.db import SessionLocal
from conftest import login

def test_trusted_and_checkup(client, admin):
    h1 = login(client, "riya@vibeloop.app"); login(client, "riya@vibeloop.app")
    db = SessionLocal()
    try:
        ss = db.query(M.AuthSession).filter_by(user_id="usr_riya", revoked_at=None).all()
        for i, s in enumerate(ss): s.device_id = f"dev{i}"
        db.commit(); first = ss[0].id
    finally: db.close()
    assert client.put(f"/me/sessions/{first}/trust", json={"trusted": True}, headers=h1).json()["trustedDevices"] == ["dev0"]
    seen = {x["id"]: x.get("trusted") for x in client.get("/me/sessions", headers=h1).json()["items"]}      # the list of devices says which ones are trusted: the app draws its switches from it
    assert seen[first] is True and set(seen.values()) == {True, False}
    r = client.post("/me/sessions/revoke-untrusted", headers=h1).json(); assert r["revoked"] >= 0
    client.put("/admin/catalog10k/switch", json={"changes": [{"key": "M027.A08", "app": "global", "on": False}]}, headers=admin)
    assert client.post("/me/sessions/revoke-untrusted", headers=h1).status_code == 403
    assert all("trusted" not in x for x in client.get("/me/sessions", headers=h1).json()["items"])          # not offered: nothing to show


def test_revoke_untrusted_ends_exactly_the_untrusted_ones(client):
    """R114 port (vibeloop2): the trusted device and the one asking stay signed in; every other session ends."""
    h1 = login(client, "riya@vibeloop.app"); h2 = login(client, "riya@vibeloop.app"); h3 = login(client, "riya@vibeloop.app")
    db = SessionLocal()
    try:
        ss = sorted(db.query(M.AuthSession).filter_by(user_id="usr_riya", revoked_at=None).all(), key=lambda s: s.created_at or 0)
        for i, s in enumerate(ss): s.device_id = f"dev{i}"
        db.commit(); ids = [s.id for s in ss]
    finally: db.close()
    assert client.put(f"/me/sessions/{ids[-2]}/trust", json={"trusted": True}, headers=h1).status_code == 200
    assert client.put("/me/sessions/nope/trust", json={"trusted": True}, headers=h1).status_code == 404
    n = client.post("/me/sessions/revoke-untrusted", headers=h3).json()["revoked"]
    db = SessionLocal()
    try: live = {s.id for s in db.query(M.AuthSession).filter_by(user_id="usr_riya", revoked_at=None)}
    finally: db.close()
    assert ids[-2] in live and n == len(ids) - len(live) and len(live) <= 2
    assert client.get("/me", headers=h3).status_code == 200
