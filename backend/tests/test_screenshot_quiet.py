"""Screenshots are allowed by default; the person told about one gets a single quiet notice per chat per day, never a repeat."""
from app import config
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M
from app.ratelimit import limiter


def test_allowed_by_default_and_no_repeat_notice(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    assert client.get("/me/screen-protection", headers=riya).json()["hush"]["inForce"] is False
    monkeypatch.setitem(BASE["features"], "screenProtection", True)
    monkeypatch.setitem(BASE.setdefault("defaults", {}), "hush", {"screenshotProtection": True})
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); s = dict(u.settings or {}); s["hush"] = {**(s.get("hush") or {}), "blockScreenshots": True}; u.settings = s; db.commit()
    limiter._hits.clear()
    for _ in range(3):
        assert client.post("/conv/cv_u1/screenshot", headers=riya).status_code == 200
    with SessionLocal() as db:
        n = db.query(M.Notice).filter(M.Notice.user_id == "u1", M.Notice.kind == "screenshot").count()
    assert n == 1
