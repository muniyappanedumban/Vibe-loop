"""One check decides whether a person may publish a file; every place that makes a file public uses it."""
import re
from pathlib import Path
import pytest
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
from tests.test_hardening import PNG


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
    b = client.post("/admin/brands", headers=admin, json={"name": "Canary Brand", "slug": "canary-brand"}); bid = (b.json() or {}).get("id")
    r = client.post(f"/admin/brands/{bid}/drops", headers=admin, json={"title": "Hello there", "body": "Hello there", "mediaUrl": url})
    assert bid and r.status_code == 400 and _public(url) is False


def test_staff_can_use_their_own_upload_in_a_brand_drop(client, admin):
    url = _up(client, admin); b = client.post("/admin/brands", headers=admin, json={"name": "Canary Brand", "slug": "canary-brand"})
    r = client.post(f"/admin/brands/{b.json()['id']}/drops", headers=admin, json={"title": "Hello there", "body": "Hello there", "mediaUrl": url}); assert r.status_code == 200, r.text
    assert _public(url) is True


def test_a_help_article_cannot_publish_a_persons_file(client, admin, riya):
    url = _up(client, riya)
    with SessionLocal() as db: slug = db.query(M.Page).first().slug
    assert client.put(f"/admin/help/{slug}/meta", headers=admin, json={"media": [{"url": url, "kind": "image", "alt": "A photo"}]}).status_code in (400, 422) and _public(url) is False


def test_nothing_else_makes_a_file_public():
    """A new "x.public = True" must go through publish(): the allowed lines are named here."""
    app = Path(__file__).parents[1] / "app"; found = set()
    for p in app.rglob("*.py"):
        for line in p.read_text().splitlines():
            if re.search(r"\b\w+\.public\s*=\s*True|public=True", line.split("#")[0]) and "storage.url" not in line: found.add((p.name, line.split("#")[0].strip()[:40]))
    assert {(f, l) for f, l in found if not l.startswith("mf.public = True") or f != "media_publish.py"} == {("render.py", 'mf = M.MediaFile(id=mid, owner_id=owner,')}
