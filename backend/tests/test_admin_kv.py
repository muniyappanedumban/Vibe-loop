"""GET /admin/kv/{ns} reads settings, never people's data."""
from app import models as M
from app.db import SessionLocal


def test_only_settings_can_be_read(client, admin):
    with SessionLocal() as db: db.merge(M.KV(ns="duress", key="usr_riya", value={"hash": "secret-hash"})); db.commit()
    r = client.get("/admin/kv/duress", headers=admin); assert r.status_code == 403 and "secret-hash" not in r.text
    for ns in ("kill", "settings", "emoji", "feature"): assert client.get(f"/admin/kv/{ns}", headers=admin).status_code == 200      # what the admin pages read
