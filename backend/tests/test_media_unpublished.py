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
    monkeypatch.setattr(routes_media, "MEDIA_DIR", str(tmp_path))
    if request.param == "s3":   # made-up credentials and region, no instance-metadata lookup: boto never looks on the network for keys (vibeloop6, 169.254.169.254)
        for k, v in {"AWS_ACCESS_KEY_ID": "testing", "AWS_SECRET_ACCESS_KEY": "testing", "AWS_SESSION_TOKEN": "testing", "AWS_DEFAULT_REGION": "ap-south-1",
                     "AWS_EC2_METADATA_DISABLED": "true"}.items(): monkeypatch.setenv(k, v)
    return Place(request.param, str(tmp_path), monkeypatch)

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

# ---- piece one, part 1: the answer of a case that has checked its reader gives a signed link; the plain one opens nothing
def opens(client, url): return get(client, url).status_code in (200, 307)
def test_evidence_opens_through_its_case_only(client, riya, admin, place):
    up = place.upload(client, riya); report(client, riya, up["url"]); name = up["url"].split("/")[-1]
    mine = client.get("/speakup/mine", headers=riya).json()[0]; assert mine["evidence"] == [up["url"]]      # plain: no link that opens for anybody
    assert client.get(f"/me/case-files/ticket/{mine['id']}/{name}", headers=riya).status_code == 200
    assert client.get(f"/admin/case-files/ticket/{mine['id']}/{name}", headers=admin).headers["cache-control"] == "no-store"
    other = login(client, OTHER)
    for p in (f"/me/case-files/ticket/{mine['id']}/{name}", f"/admin/case-files/ticket/{mine['id']}/{name}", f"/me/case-files/ticket/nope/{name}"): assert client.get(p, headers=other).status_code in (403, 404), p
def test_a_staff_role_alone_opens_nothing(client, riya, admin, place):
    up = place.upload(client, riya); report(client, riya, up["url"]); assert get(client, up["url"], admin).status_code == 404
@pytest.mark.parametrize("status,staff", [("pending", 200), ("blocked", 200), ("clean", 404)])
def test_staff_still_look_at_what_is_held(client, riya, admin, place, status, staff):
    up = place.upload(client, riya)
    with SessionLocal() as db: db.get(M.MediaFile, up["id"]).scan_status = status; db.commit()
    assert get(client, up["url"], admin).status_code == staff and get(client, up["url"]).status_code == 404 and get(client, up["url"], login(client, OTHER)).status_code == 404
def test_a_link_is_signed_only_for_a_clean_unused_file_of_its_owner(client, riya, place):
    from app.media_links import link, links
    up = place.upload(client, riya); url = up["url"]
    with SessionLocal() as db:
        assert link(db, url, "usr_riya") != url and link(db, url, "u1") == url and link(db, url, None) == url
        for x in (None, "", "https://x.test/a.jpg", "/media/none.jpg", "/media/../x", url + "?exp=1&sig=x", 3): assert link(db, x, "usr_riya") == x
        assert links(db, None, "usr_riya") == []
        m = db.get(M.MediaFile, up["id"])
        for k, v in (("view_once", True), ("scan_status", "pending"), ("public", True)):
            old = getattr(m, k); setattr(m, k, v); assert link(db, url, "usr_riya") == url, k; setattr(m, k, old)
    report(client, riya, url)
    with SessionLocal() as db: assert link(db, url, "usr_riya") == url      # evidence: never signed elsewhere
def test_a_paid_files_plain_link_opens_for_nobody(client, riya, place):
    up = place.upload(client, riya)
    with SessionLocal() as db: db.add(M.Product(id="prod_media", creator_id="usr_riya", title="Paid", desc="", price=100, media_url=up["url"], kind="digital")); db.commit()
    assert not opens(client, up["url"])

def test_a_private_link_lives_one_short_window(client, riya, place, monkeypatch):
    import time
    from app import media_links as ML
    up = place.upload(client, riya)
    with SessionLocal() as db: x = ML.link(db, up["url"], "usr_riya")
    exp = int(x.split("exp=")[1].split("&")[0]); assert 0 < exp - time.time() <= ML.PRIVATE_TTL_SEC == 300 and opens(client, x)
    monkeypatch.setattr(time, "time", lambda: exp + 1); assert not opens(client, x)
@pytest.mark.parametrize("sent,kept", [("/media/abc123.jpg?exp=123&sig=deadbeef", "/media/abc123.jpg"), ("/media/abc123.jpg", "/media/abc123.jpg"),
    ("/media/abc123.jpg?exp=1&sig=zz", None), ("/media/abc123.jpg?sig=ab&exp=1", None), ("/media/abc123.jpg?exp=1&sig=ab&x=1", None), ("https://x.test/a.jpg?exp=1&sig=ab", None)])
def test_only_our_own_signature_is_taken_off(sent, kept):
    from app.media_links import plain
    assert plain(sent) == (kept or sent)
def test_a_draft_sent_back_with_its_view_link_stores_the_plain_one(client, riya, place):
    up = place.upload(client, riya)
    d = client.put("/me/drafts/d_round1", json={"kind": "post", "body": {"text": "x", "mediaUrl": up["url"]}}, headers=riya).json(); shown = d["view"][up["url"]]
    d = client.put("/me/drafts/d_round1", json={"kind": "post", "body": {"text": "x", "mediaUrl": shown, "media": [{"url": shown}]}}, headers=riya).json()
    assert d["body"]["mediaUrl"] == up["url"] and d["body"]["media"] == [{"url": up["url"]}] and "sig=" not in str(d["body"])

# ---- staff and business content: public when it goes live, not when saved
def test_a_draft_page_cover_stays_closed_and_opens_when_published(client, admin, place):
    up = place.upload(client, admin)
    r = client.post("/admin/pages", json={"slug": "media-cover-t", "title": "T", "coverUrl": up["url"], "published": False}, headers=admin); assert r.status_code == 200, r.text
    assert row(up["id"])[0] is False and not opens(client, up["url"])
    assert client.patch("/admin/pages/media-cover-t", json={"published": True}, headers=admin).status_code == 200 and row(up["id"])[0] is True
def test_nobody_publishes_somebody_elses_private_file_as_a_cover(client, riya, admin, place):
    up = place.upload(client, riya); report(client, riya, up["url"])
    r = client.post("/admin/pages", json={"slug": "media-cover-x", "title": "X", "coverUrl": up["url"], "published": True}, headers=admin); assert r.status_code == 400 and row(up["id"])[0] is False

@pytest.mark.parametrize("who,code", [("admin", 200), ("analyst", 404)])
def test_held_files_open_only_for_who_decides(client, riya, admin, place, who, code):
    """The owner (admin) decides about held files; an analyst (moderation.read only) gets nothing. The analyst is made here, as the
    staff-role tests do (tests.test_admin_roles.as_role: a seeded person with that role), so this never skips."""
    up = place.upload(client, riya)
    with SessionLocal() as db: db.get(M.MediaFile, up["id"]).scan_status = "pending"; db.commit()
    if who == "admin": h = admin
    else:
        from tests.test_admin_roles import as_role
        h = as_role(client, "analyst")
    r = get(client, up["url"], h); assert r.status_code in ((200, 307) if code == 200 else (404,)) and (code != 200 or r.headers.get("cache-control") == "no-store")
def test_held_evidence_opens_only_through_its_case(client, riya, admin, place):
    up = place.upload(client, riya); report(client, riya, up["url"])
    with SessionLocal() as db: db.get(M.MediaFile, up["id"]).scan_status = "pending"; db.commit()
    tid = client.get("/speakup/mine", headers=riya).json()[0]["id"]
    assert get(client, up["url"], admin).status_code == 404 and client.get(f"/admin/case-files/ticket/{tid}/{up['url'][7:]}", headers=admin).status_code == 200

def test_a_scheduled_posts_file_opens_when_the_post_goes_live(client, riya, place, monkeypatch):
    from app import routes_schedule as RS
    monkeypatch.setattr(RS, "check_publish_at", lambda db, u, at, **k: int(at))
    up = place.upload(client, riya); at = M.now_ms() + 3_600_000
    r = client.post("/posts", json={"kind": "photo", "text": "later", "mediaUrl": up["url"], "publishAt": at}, headers=riya); assert r.status_code == 200, r.text
    assert row(up["id"])[0] is False and not opens(client, up["url"])
    with SessionLocal() as db: db.query(M.Post).filter_by(id=r.json()["id"]).update({"publish_at": 1}); db.commit(); RS.publish_due(db)
    assert row(up["id"])[0] is True and opens(client, up["url"])

def test_a_file_sent_privately_before_go_live_stays_closed_and_the_author_is_told(client, riya, place, monkeypatch):
    from app import routes_schedule as RS
    monkeypatch.setattr(RS, "check_publish_at", lambda db, u, at, **k: int(at))
    up = place.upload(client, riya); r = client.post("/posts", json={"kind": "photo", "text": "later", "mediaUrl": up["url"], "publishAt": M.now_ms() + 3_600_000}, headers=riya)
    report(client, riya, up["url"])      # used privately meanwhile
    with SessionLocal() as db:
        db.query(M.Post).filter_by(id=r.json()["id"]).update({"publish_at": 1}); db.commit(); RS.publish_due(db)
        assert db.query(M.Notice).filter_by(user_id="usr_riya", title="A photo or video of your scheduled post stayed private").count() == 1
    assert row(up["id"])[0] is False and not opens(client, up["url"])
