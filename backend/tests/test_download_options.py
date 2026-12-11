"""Downloads with / without watermark under admin control (config "downloads": cleanFree, watermarkRequired), the author's
"others may save my media" default inherited by new Drops, blocked viewers answered 404, Hush never."""
import pytest
from app.db import SessionLocal
from app import models as M, entitlements as E
pytestmark = pytest.mark.usefixtures("dated")


def _post(media=None):
    db = SessionLocal(); p = M.Post(author_id="usr_riya", kind="photo", text="dl opts", media=media or [{"url": "/media/abc777.jpg", "kind": "image"}])
    db.add(p); db.commit(); pid = p.id; db.close(); return pid

def _base(client, admin, **layer):
    assert client.put("/admin/config/base", json=layer, headers=admin).status_code in (200, 201)

def _allow(client, riya, pid): assert client.put(f"/posts/{pid}/download-settings", json={"downloads": True}, headers=riya).status_code == 200


def test_clean_needs_entitlement_unless_clean_free(client, admin, riya):
    pid = _post(); _base(client, admin, features={"mediaDownloads": True})
    try:
        _allow(client, riya, pid)
        r = client.get(f"/posts/{pid}/download?clean=1", headers=admin); assert r.status_code == 402      # as today
        assert client.get(f"/posts/{pid}/download-settings", headers=admin).json()["items"][0]["clean"] is False
        assert client.get(f"/posts/{pid}/download", headers=admin).json()["watermark"]                    # "Save with watermark"
        _base(client, admin, features={"mediaDownloads": True}, downloads={"cleanFree": True})
        o = client.get(f"/posts/{pid}/download-settings", headers=admin).json(); assert o["cleanFree"] is True and o["items"][0]["clean"] is True
        r = client.get(f"/posts/{pid}/download?clean=1", headers=admin); assert r.status_code == 200 and r.json()["watermark"] is None and "sig=" in r.json()["url"]
        with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "media.download", M.Audit.detail.contains("free")).count() >= 1
        # still only where the author allows it
        pid2 = _post(); assert client.get(f"/posts/{pid2}/download?clean=1", headers=admin).status_code == 403
        # the author's own file is clean even on a standard save
        assert client.get(f"/posts/{pid}/download", headers=riya).json()["watermark"] is None
    finally: _base(client, admin, features={"mediaDownloads": False}, downloads={"cleanFree": False})


def test_author_default_is_inherited_by_new_drops(client, admin, riya):
    assert client.put("/me/downloads-default", json={"allow": True}, headers=riya).status_code == 403     # switch off
    _base(client, admin, features={"mediaDownloads": True})
    try:
        assert client.get("/me/downloads-default", headers=riya).json() == {"allow": False}
        assert client.put("/me/downloads-default", json={"allow": True}, headers=riya).json() == {"allow": True}
        pid = client.post("/posts", headers=riya, json={"kind": "photo", "text": "inherits the default"}).json()["id"]
        assert client.get(f"/posts/{pid}/download-settings", headers=riya).json()["downloads"] is True
        assert client.put(f"/posts/{pid}/download-settings", json={"downloads": False}, headers=riya).json() == {"downloads": False}   # per post still
        client.put("/me/downloads-default", json={"allow": False}, headers=riya)
        pid = client.post("/posts", headers=riya, json={"kind": "photo", "text": "no default"}).json()["id"]
        assert client.get(f"/posts/{pid}/download-settings", headers=riya).json()["downloads"] is False
    finally: _base(client, admin, features={"mediaDownloads": False})


def test_blocked_viewer_refused(client, admin, riya):
    pid = _post(); _base(client, admin, features={"mediaDownloads": True}, downloads={"cleanFree": True})
    try:
        _allow(client, riya, pid)
        aid = client.get("/me", headers=admin).json()["id"]
        assert client.post(f"/edges/block/{aid}", headers=riya, json={"on": True}).status_code in (200, 204)
        # 404 like anyone who can't see it: a blocked viewer learns nothing about whether the post exists
        assert client.get(f"/posts/{pid}/download", headers=admin).status_code == 404
        assert client.get(f"/posts/{pid}/download?clean=1", headers=admin).status_code == 404
        assert client.get(f"/posts/{pid}/download-settings", headers=admin).status_code == 404
        assert client.get("/posts/nope-missing/download", headers=admin).status_code == 404
        client.post(f"/edges/block/{aid}", headers=riya, json={"on": False})
    finally: _base(client, admin, features={"mediaDownloads": False}, downloads={"cleanFree": False})


def test_config_validated_and_hush_never():
    assert E.DOWNLOADS == {"cleanFree": False, "watermarkRequired": True}
    assert E.validate({"downloads": {"cleanFree": True}}) is None
    assert E.validate({"downloads": {"cleanFree": "yes"}}) and E.validate({"downloads": {"allowHushMedia": True}})   # Hush media: no key, never
    from app import media_rights
    assert not any("conv" in r.path or "hush" in r.path for r in media_rights.router.routes)
