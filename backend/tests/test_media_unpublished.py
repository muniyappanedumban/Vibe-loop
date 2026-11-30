"""Who opens a file that was never published. Reproduction first: on 302eed5f every "refused" below is expected to be red, because serve() asks for a sign-in only
for view-once files and for files that were sent in a chat. Nothing here guesses a name: the plain link is the one the app itself gives out."""
import os
import pytest
from app import models as M, routes_media, storage
from app.db import SessionLocal
from tests.conftest import login
from tests.test_media_privacy import jpeg_with_exif

OTHER = "u1@demo.vibeloop.app"
class Place:
    """Where the file lies. "s3" is a stand-in for the bucket (the file is gone from the disk; a link and a stream are made up): it shows which way serve() chooses, not S3 itself (test_storage_s3 has moto)."""
    def __init__(self, mode, d, mp): self.mode, self.d, self.mp = mode, d, mp
    def upload(self, client, h):
        self.mp.delenv("MEDIA_BACKEND", raising=False); r = client.post("/media", headers=h, files={"file": ("p.jpg", jpeg_with_exif(), "image/jpeg")}); assert r.status_code == 200, r.text
        if self.mode == "s3":
            os.remove(os.path.join(self.d, r.json()["url"].split("/")[-1])); self.mp.setattr(storage, "is_s3", lambda: True)
            self.mp.setattr(storage, "url", lambda name, **k: f"https://bucket.test/{name}"); self.mp.setattr(storage, "open_stream", lambda name: (iter([b"x"]), 1))
        return r.json()
@pytest.fixture(params=["local", "s3"])
def place(request, tmp_path, monkeypatch):
    monkeypatch.setattr(routes_media, "MEDIA_DIR", str(tmp_path)); return Place(request.param, str(tmp_path), monkeypatch)

def get(client, url, h=None): return client.get(url, headers=h or {}, follow_redirects=False)
def row(mid):
    with SessionLocal() as db: m = db.get(M.MediaFile, mid); return m.public, m.view_once, m.scan_status, db.query(M.MediaGrant).filter_by(media_id=mid).count()
def put(ns, key, value):
    with SessionLocal() as db: db.merge(M.KV(ns=ns, key=key, value=value)); db.commit()

def nothing(client, h, url): pass
def draft(client, h, url): r = client.put("/me/drafts/d_media1", json={"kind": "post", "body": {"text": "not yet", "mediaUrl": url}}, headers=h); assert r.status_code == 200, r.text
def report(client, h, url): r = client.post("/speakup", json={"category": "other", "details": "see the file", "evidence": [url]}, headers=h); assert r.status_code == 200, r.text
def support(client, h, url):
    r = client.post("/support/tickets", json={"module": "glow", "category": "technical", "subject": "A question", "details": "See the attached file", "attachments": [url]}, headers=h)
    assert r.status_code == 200, r.text
def company_proof(client, h, url): put("org", "adv_media", {"verification": {"status": "pending", "evidence": [url]}})
def person_proof(client, h, url): put("pro_verify", "usr_riya", {"status": "pending", "kind": "document", "evidence": [url]})
USES = [nothing, draft, report, support, company_proof, person_proof]

@pytest.mark.parametrize("use", USES, ids=lambda f: f.__name__)
def test_the_plain_link_of_an_unpublished_file_opens_for_nobody_else(client, riya, place, use):
    up = place.upload(client, riya); url = up["url"]; use(client, riya, url)
    assert row(up["id"]) == (False, False, "clean", 0)      # unpublished, not view-once, checked, in no chat
    for h in (None, login(client, OTHER)):
        r = get(client, url, h); assert r.status_code == 404 and "location" not in r.headers and "public" not in r.headers.get("cache-control", ""), (use.__name__, bool(h), r.status_code)
    r = get(client, url, riya); assert r.status_code == 200 and "public" not in r.headers["cache-control"]      # its owner opens it, and no shared cache keeps it

def test_a_published_file_still_opens_for_everybody(client, riya, place):
    """The other side: it must stay green."""
    up = place.upload(client, riya)
    with SessionLocal() as db: db.get(M.MediaFile, up["id"]).public = True; db.commit()
    assert get(client, up["url"]).status_code == (307 if place.mode == "s3" else 200)
