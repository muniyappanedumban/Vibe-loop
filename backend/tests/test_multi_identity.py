"""L1179 Multi Identity (features.multiIdentity, OFF): one account, personal and creator Glow presentations (/me/identity).
OFF: every endpoint 403. ON: the creator one needs a professional account mode (reached through PUT /me/account-mode, whose upgrade
still asks for fresh auth); switching presentations never re-asks; others see only the active one; blocks still hide it; back to
general shows the personal one again. No second account: the same user id and the same followers."""
import pytest
from sqlalchemy import select
from app import models as M
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_account_mode import old_token

ME, OTHER = "mi_me", "mi_other"
CREATOR = {"name": "Mi Studio", "bio": "Daily sketches", "links": ["https://example.com/mi"], "category": "artist"}


def people():
    from app import seed
    from app.security import hash_password
    pw = hash_password(seed.DEMO_PASSWORD)
    with SessionLocal() as db:
        for i in (ME, OTHER):
            if not db.get(M.User, i): db.add(M.User(id=i, email=f"{i}@example.com", handle=f"@{i}", name=i, bio=f"{i} personal", role="creator", hue=1, password_hash=pw, verified=True, profile={"birthDate": "1990-01-01"}))
        db.commit()


@pytest.fixture()
def on(monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "multiIdentity", True); cache.clear(); yield; cache.clear()

@pytest.fixture()
def h(client):
    people(); return {i: login(client, f"{i}@example.com") for i in (ME, OTHER)}

def pro(client, hd):
    r = client.put("/me/account-mode", headers=hd, json={"mode": "professional"}); assert r.status_code == 200, r.text


def test_off_by_default_and_refused(client, h):
    assert BASE["features"]["multiIdentity"] is False
    assert client.get("/me/identity", headers=h[ME]).status_code == 403
    assert client.put("/me/identity/creator", headers=h[ME], json=CREATOR).status_code == 403
    assert client.put("/me/identity/active", headers=h[ME], json={"active": "personal"}).status_code == 403
    assert client.get(f"/users/{ME}/identity", headers=h[OTHER]).status_code == 403

def test_creator_needs_professional_mode(client, h, on):
    v = client.get("/me/identity", headers=h[ME]).json()
    assert v["active"] == "personal" and not v["creatorAvailable"] and v["creator"] is None
    assert client.put("/me/identity/creator", headers=h[ME], json=CREATOR).status_code == 403
    assert client.put("/me/identity/active", headers=h[ME], json={"active": "creator"}).status_code == 403

def test_account_mode_upgrade_still_needs_fresh_auth(client, h, on):
    assert client.put("/me/account-mode", headers=old_token(client, h[ME]), json={"mode": "professional"}).status_code == 401
    pro(client, h[ME])
    assert client.get("/me/identity", headers=h[ME]).json()["creatorAvailable"]

def test_switch_and_others_see_the_active_one(client, h, on):
    pro(client, h[ME])
    assert client.put("/me/identity/active", headers=h[ME], json={"active": "creator"}).status_code == 400   # not set up yet
    v = client.put("/me/identity/creator", headers=h[ME], json=CREATOR).json(); assert v["creator"]["category"] == "artist" and v["active"] == "personal"
    seen = client.get(f"/users/{ME}/identity", headers=h[OTHER]).json(); assert seen["active"] == "personal" and seen["bio"] == f"{ME} personal"
    stale = old_token(client, h[ME])
    assert client.put("/me/identity/active", headers=stale, json={"active": "creator"}).json()["active"] == "creator"   # switching never re-asks
    seen = client.get(f"/users/{ME}/identity", headers=h[OTHER]).json()
    assert seen["active"] == "creator" and seen["name"] == "Mi Studio" and seen["bio"] == "Daily sketches" and seen["category"] == "artist"
    assert client.put("/me/identity/active", headers=h[ME], json={"active": "personal"}).json()["active"] == "personal"
    assert client.get(f"/users/{ME}/identity", headers=h[OTHER]).json()["bio"] == f"{ME} personal"

def test_back_to_general_shows_personal(client, h, on):
    pro(client, h[ME]); client.put("/me/identity/creator", headers=h[ME], json=CREATOR); client.put("/me/identity/active", headers=h[ME], json={"active": "creator"})
    assert client.put("/me/account-mode", headers=h[ME], json={"mode": "general"}).json()["mode"] == "general"   # downgrade: no prompt
    assert client.get(f"/users/{ME}/identity", headers=h[OTHER]).json()["active"] == "personal"

def test_blocks_hide_it_and_bad_input(client, h, on):
    pro(client, h[ME])
    assert client.put("/me/identity/creator", headers=h[ME], json={**CREATOR, "links": ["http://x.example"]}).status_code == 400
    assert client.put("/me/identity/creator", headers=h[ME], json={**CREATOR, "links": [f"https://e.com/{i}" for i in range(6)]}).status_code == 400
    assert client.put("/me/identity/creator", headers=h[ME], json={**CREATOR, "avatar": "/media/not_mine.jpg"}).status_code == 400
    with SessionLocal() as db: db.add(M.Edge(user_id=ME, target=OTHER, kind="block")); db.commit()
    assert client.get(f"/users/{ME}/identity", headers=h[OTHER]).status_code == 404

def test_one_account_no_second_session(client, h, on):
    pro(client, h[ME]); client.put("/me/identity/creator", headers=h[ME], json=CREATOR); client.put("/me/identity/active", headers=h[ME], json={"active": "creator"})
    assert client.get("/me", headers=h[ME]).json()["id"] == ME
    with SessionLocal() as db: assert db.scalar(select(M.User.id).where(M.User.email == f"{ME}@example.com")) == ME

def test_profile_header_shows_the_active_one(client, h, monkeypatch):
    user = lambda: client.get(f"/users/{ME}/posts", headers=h[OTHER]).json()["user"]
    monkeypatch.setitem(BASE["features"], "multiIdentity", True)
    pro(client, h[ME]); client.put("/me/identity/creator", headers=h[ME], json=CREATOR)
    assert user()["name"] == ME and "identity" not in user()   # creator saved but not active
    client.put("/me/identity/active", headers=h[ME], json={"active": "creator"})
    u = user(); assert u["name"] == "Mi Studio" and u["bio"] == "Daily sketches" and u["links"] == CREATOR["links"] and u["category"] == "artist" and u["identity"] == "creator"
    assert client.get(f"/users/{ME}/identity", headers=h[OTHER]).json()["name"] == "Mi Studio"   # by user id too
    monkeypatch.setitem(BASE["features"], "multiIdentity", False); cache.clear()     # the resolved config is cached (CONFIG_CACHE_TTL_SEC)
    u = user(); assert u["name"] == ME and u["bio"] == f"{ME} personal" and "identity" not in u and "category" not in u   # OFF: exactly as before
