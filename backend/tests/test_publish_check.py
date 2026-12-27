"""One check decides whether a person may publish a file; every place that makes a file public uses it."""
import re
from pathlib import Path
import pytest
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
from tests.test_hardening import PNG
pytestmark = pytest.mark.usefixtures("dated")   # who buys and sells here is an adult; the seed's people have no date


@pytest.fixture(autouse=True)
def _all_on(client, admin): yield


def _up(client, h): return client.post("/media", headers=h, files={"file": ("a.png", PNG, "image/png")}).json()["url"]
def _mid(url): return url.split("/")[-1].split(".")[0]
def _public(url):
    with SessionLocal() as db: return db.get(M.MediaFile, _mid(url)).public
def _grant(url):
    with SessionLocal() as db: db.add(M.MediaGrant(media_id=_mid(url), conv_id=db.query(M.Conv).first().id)); db.commit()
def _once(url):
    with SessionLocal() as db: db.get(M.MediaFile, _mid(url)).view_once = True; db.commit()
def _ticket(url, where):
    with SessionLocal() as db:
        db.add(M.Ticket(code="SU-TST01", reporter_id="usr_riya", category="other", details="x", evidence=[url] if where == "evidence" else [],
                        history=[{"at": 1, "from": "user", "msg": "x", "attachments": [url]}] if where == "reply" else [])); db.commit()
def _kv(url, ns):
    with SessionLocal() as db: db.merge(M.KV(ns=ns, key="usr_riya", value={"verification": {"evidence": [url]}, "evidence": [url]})); db.commit()


BAD = {"chat": _grant, "view-once": _once, "evidence": lambda u: _ticket(u, "evidence"), "support reply": lambda u: _ticket(u, "reply"),
       "profile proof": lambda u: _kv(u, "pro_verify"), "organisation proof": lambda u: _kv(u, "org")}
WAYS = {"post": lambda c, h, u: c.post("/posts", headers=h, json={"kind": "photo", "text": "x", "mediaUrl": u}),
        "blink": lambda c, h, u: c.post("/sparks", headers=h, json={"text": "x", "mediaUrl": u}),
        "avatar": lambda c, h, u: c.patch("/me/profile", headers=h, json={"avatar_social": u}),
        "cover": lambda c, h, u: c.patch("/me/profile", headers=h, json={"cover": u})}


@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("state", BAD)
def test_a_private_file_cannot_be_published(client, riya, way, state):
    url = _up(client, riya); BAD[state](url)
    assert WAYS[way](client, riya, url).status_code == 400 and _public(url) is False


@pytest.mark.parametrize("way", WAYS)
def test_a_fresh_upload_can(client, riya, way):
    url = _up(client, riya); r = WAYS[way](client, riya, url); assert r.status_code == 200, r.text
    assert _public(url) is True


@pytest.mark.parametrize("way", WAYS)
def test_a_file_that_is_public_already_stays_usable_after_being_sent_in_a_chat(client, riya, way):
    url = _up(client, riya); assert WAYS["post"](client, riya, url).status_code == 200; _grant(url)
    assert WAYS[way](client, riya, url).status_code == 200 and _public(url) is True


@pytest.mark.parametrize("way", WAYS)
def test_somebody_elses_upload_cannot(client, riya, way):
    url = _up(client, login(client, "u4@demo.vibeloop.app")); WAYS[way](client, riya, url); assert _public(url) is False


@pytest.mark.parametrize("who", ["chat", "other", "view-once", "evidence"])
def test_staff_cannot_publish_a_persons_private_file_with_a_brand_drop(client, admin, riya, who):
    url = _up(client, riya)
    if who != "other": BAD[who](url)
    b = client.post("/admin/brands", headers=admin, json={"name": "Canary Brand", "ownership": "own"}); bid = (b.json() or {}).get("id")
    r = client.post(f"/admin/brands/{bid}/drops", headers=admin, json={"title": "Hello there", "body": "Hello there", "mediaUrl": url})
    assert bid and r.status_code == 400 and _public(url) is False


def test_staff_can_use_their_own_upload_in_a_brand_drop(client, admin):
    url = _up(client, admin); b = client.post("/admin/brands", headers=admin, json={"name": "Canary Brand", "ownership": "own"})
    r = client.post(f"/admin/brands/{b.json()['id']}/drops", headers=admin, json={"title": "Hello there", "body": "Hello there", "mediaUrl": url}); assert r.status_code == 200, r.text
    assert _public(url) is True


def test_a_help_article_cannot_publish_a_persons_file(client, admin, riya):
    url = _up(client, riya)
    with SessionLocal() as db: slug = db.query(M.Page).first().slug
    assert client.put(f"/admin/help/{slug}/meta", headers=admin, json={"media": [{"url": url, "kind": "image", "alt": "A photo"}]}).status_code in (400, 422) and _public(url) is False


@pytest.mark.parametrize("where", ["history text", "history note", "history public", "details", "profile text", "organisation text", "longer name", "evidence of another file", "named by somebody else", "staff reply"])
def test_a_files_address_written_somewhere_decides_nothing(client, riya, where):
    url = _up(client, riya); mid = _mid(url); text = f"look at /media/{mid}.png please"
    ev = [f"/media/{mid}x.png"] if where == "longer name" else ["/media/somethingelse.png"] if where.startswith("evidence") else []
    if where == "named by somebody else": ev = [url]
    h = {"history text": {"at": 1, "msg": text}, "history note": {"at": 1, "note": text}, "staff reply": {"at": 1, "from": "staff", "attachments": [url]}, "history public": {"at": 1, "public": f"/media/{mid}.png"}}.get(where, {"at": 1})
    with SessionLocal() as db:
        db.add(M.Ticket(code="SU-TST02", reporter_id="u4", category="other", details=text if where == "details" else "x", evidence=ev, history=[h]))
        if where == "profile text": db.merge(M.KV(ns="pro_verify", key="u4", value={"note": f"/media/{mid}.png", "evidence": []}))
        if where == "organisation text": db.merge(M.KV(ns="org", key="u4", value={"name": f"/media/{mid}.png", "verification": {"note": f"/media/{mid}.png", "evidence": []}}))
        db.commit()
    assert WAYS["post"](client, riya, url).status_code == 200 and _public(url) is True


REVIEWER = "can't be shown publicly. Reject it and ask for a new upload"


def _ad(client, admin, riya, n=1):
    from tests.test_ad_creatives import setup
    a, cp = setup(client, admin, riya, placements=("feed",)); ups = [_up(client, riya) for _ in range(n)]
    body = {"format": "carousel", "url": "https://example.com", "media": [{"mediaId": _mid(u)} for u in ups]} if n > 1 else {"format": "image", "url": "https://example.com", "media": [{"mediaId": _mid(ups[0])}]}
    r = client.post(f"/business/campaigns/{cp['id']}/creatives", headers=riya, json=body); assert r.status_code == 200, r.text
    return r.json()["id"], ups


def _money(client, admin, monkeypatch):
    from app.providers import razorpay
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})


def _gone(url):
    with SessionLocal() as db: db.delete(db.get(M.MediaFile, _mid(url))); db.commit()


@pytest.mark.parametrize("state", list(BAD))
def test_an_ad_is_refused_at_submit_with_the_advertisers_sentence(client, admin, riya, monkeypatch, state):
    _money(client, admin, monkeypatch); cid, ups = _ad(client, admin, riya, 2); BAD[state](ups[1])
    r = client.post(f"/business/creatives/{cid}/submit", headers=riya); assert r.status_code == 400 and r.json()["detail"].startswith("File 2: ")
    assert [_public(u) for u in ups] == [False, False]


@pytest.mark.parametrize("state", [*BAD, "gone"])
def test_an_approval_with_one_bad_file_changes_nothing_and_gives_no_reason(client, admin, riya, monkeypatch, state):
    _money(client, admin, monkeypatch); cid, ups = _ad(client, admin, riya, 2); assert client.post(f"/business/creatives/{cid}/submit", headers=riya).status_code == 200
    with SessionLocal() as db: notices, audits = db.query(M.Notice).count(), db.query(M.Audit).filter_by(action="creative.approve").count()
    (_gone if state == "gone" else BAD[state])(ups[1])
    r = client.post(f"/admin/ads/creatives/{cid}/review", headers=admin, json={"action": "approve"})
    assert r.status_code == 400 and r.json()["detail"] == "File 2 of this ad " + REVIEWER
    from app.routes_ad_creatives import AdCreative
    with SessionLocal() as db: assert db.get(AdCreative, cid).status == "pending" and (db.query(M.Notice).count(), db.query(M.Audit).filter_by(action="creative.approve").count()) == (notices, audits)
    assert _public(ups[0]) is False and client.post(f"/admin/ads/creatives/{cid}/review", headers=admin, json={"action": "reject", "note": "new upload please"}).status_code == 200


def test_a_good_ad_is_approved_and_public(client, admin, riya, monkeypatch):
    _money(client, admin, monkeypatch); cid, ups = _ad(client, admin, riya, 2); client.post(f"/business/creatives/{cid}/submit", headers=riya)
    assert client.post(f"/admin/ads/creatives/{cid}/review", headers=admin, json={"action": "approve"}).status_code == 200 and [_public(u) for u in ups] == [True, True]


@pytest.mark.parametrize("state", list(BAD))
def test_a_logo_approval_gives_no_reason(client, riya, state):
    from fastapi import HTTPException
    from app.routes_app_family import _publish
    url = _up(client, riya); BAD[state](url)
    if state == "view-once": return   # refused before, by its own check
    with SessionLocal() as db:
        with pytest.raises(HTTPException) as e: _publish(db, url, "usr_riya")
        assert e.value.detail == "This picture " + REVIEWER
    assert _public(url) is False


def test_nothing_else_makes_a_file_public():
    """A new "x.public = True" must go through publish(): the allowed lines are named here."""
    app = Path(__file__).parents[1] / "app"; found = set()
    for p in app.rglob("*.py"):
        for line in p.read_text().splitlines():
            if re.search(r"\b\w+\.public\s*=\s*True|MediaFile\(.*public=True", line.split("#")[0]) and "storage.url" not in line: found.add((p.name, line.split("#")[0].strip()[:40]))
    assert {(f, l) for f, l in found if not l.startswith("mf.public = True") or f != "media_publish.py"} == {("render.py", 'mf = M.MediaFile(id=mid, owner_id=owner,'),
        ("more_parts.py", "db.merge(M.MediaUse(media_id=mf.id, plac"),      # where somebody waits for a lift: a checked photo never used before; only the two people of that lift open it, asked at every opening (media_scope "lift_spot"), deleted when the lift is over
        ("mobility.py", "f = own_photo(db, u, x); db.merge(M.Medi")}      # a rental's record photo, never used before (lift_parcels._own): only its two sides open it, asked at every opening (media_scope "rental_record")


def test_staff_can_put_their_own_picture_into_a_help_article(client, admin):
    url = _up(client, admin)
    with SessionLocal() as db: slug = db.query(M.Page).first().slug
    r = client.put(f"/admin/help/{slug}/meta", headers=admin, json={"media": [{"url": url, "kind": "image", "alt": "A photo"}]}); assert r.status_code == 200, r.text
    assert _public(url) is True


def test_a_good_logo_is_approved(client, riya):
    from app.routes_app_family import _publish
    url = _up(client, riya)
    with SessionLocal() as db: _publish(db, url, "usr_riya"); db.commit()
    assert _public(url) is True


def test_an_owner_can_put_a_gif_into_the_library(client, riya):
    from app.gif_library import OK_MIME
    from app.media_publish import publish
    url = _up(client, riya)
    with SessionLocal() as db: m = db.get(M.MediaFile, _mid(url)); assert m.mime in OK_MIME; publish(db, m, "usr_riya"); db.commit()
    assert _public(url) is True
