"""Helpers shared by the R167 module tests (tab vibeloop7)."""
from tests.conftest import login
from app import models as M
from app.db import SessionLocal


def u(c, i): return login(c, f"{i}@demo.vibeloop.app")


def on(c, admin, *keys, **more):
    r = c.put("/admin/config/base", headers=admin, json={"features": {**{k: True for k in keys}, "extensions": True, **more}}); assert r.status_code == 200, r.text


def own_off(c, h, key): assert c.put(f"/me/extensions/{key}", headers=h, json={"on": False}).status_code == 200


def teen(uid):
    with SessionLocal() as db:
        x = db.get(M.User, uid); x.profile = {**(x.profile or {}), "birthDate": "2012-01-01", "teen": True}; db.commit()


def kv(ns):
    with SessionLocal() as db: return [(r.key, r.value) for r in db.query(M.KV).filter(M.KV.ns == ns)]


def leaving(uid):
    """Their deletion is running (leaving.py lists them on flush)."""
    with SessionLocal() as db:
        x = db.get(M.User, uid); x.settings = {**(x.settings or {}), "deleteAt": 2**45}; db.commit()
