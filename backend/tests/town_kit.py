"""Shared set-up for the Town page extras' tests (test_town_board/polls/media/files): an owner, an admin, two members and an outsider in one Hood."""
from app import models as M
from app.db import SessionLocal
from tests.conftest import login

OWNER, ADMIN, MEM, MEM2, OUT = "tk_owner", "tk_admin", "tk_mem", "tk_mem2", "tk_out"
ALL = [OWNER, ADMIN, MEM, MEM2, OUT]


def people(prefix: str) -> dict:
    from app import seed
    from app.security import hash_password
    pw = hash_password(seed.DEMO_PASSWORD); ids = {k: f"{prefix}_{k[3:]}" for k in ALL}
    with SessionLocal() as db:
        for i in ids.values():
            if not db.get(M.User, i): db.add(M.User(id=i, email=f"{i}@example.com", handle=f"@{i}", name=i, role="creator", hue=1, password_hash=pw, verified=True, profile={"birthDate": "1990-01-01"}))
        db.commit()
    return ids


def heads(client, ids: dict) -> dict:
    return {k: login(client, f"{v}@example.com") for k, v in ids.items()}


def hood(client, ids: dict, h: dict, open_=True) -> str:
    r = client.post("/towns", headers=h[OWNER], json={"name": "Kit Hood", "open": open_}); assert r.status_code == 200, r.text
    tid = r.json()["id"]
    with SessionLocal() as db:
        db.add_all([M.TownMember(town_id=tid, user_id=ids[ADMIN], role="admin"), M.TownMember(town_id=tid, user_id=ids[MEM], role="member"), M.TownMember(town_id=tid, user_id=ids[MEM2], role="member")]); db.commit()
    from app.cache import cache
    cache.clear()      # POST /towns resolved the config while the test's switch was still OFF (cached CONFIG_CACHE_TTL_SEC): the test's `on` fixture runs after this
    return tid


def ban(tid: str, uid: str, by: str):
    with SessionLocal() as db:
        if (m := db.get(M.TownMember, (tid, uid))): db.delete(m)
        db.add(M.TownBan(town_id=tid, user_id=uid, by=by)); db.commit()


def block(a: str, b: str):
    with SessionLocal() as db:
        if not db.get(M.Edge, (a, "block", b)): db.add(M.Edge(user_id=a, kind="block", target=b)); db.commit()


def upload(uid: str, mid: str, kind="image", mime="image/jpeg", size=1000, scan="clean") -> str:
    with SessionLocal() as db:
        if not db.get(M.MediaFile, mid): db.add(M.MediaFile(id=mid, owner_id=uid, mime=mime, size=size, kind=kind, scan_status=scan, name=f"{mid}.bin")); db.commit()
    return f"/media/{mid}.bin"
