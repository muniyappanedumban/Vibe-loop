"""Rising creators: real growth only, public known adults only, and only known adults see them."""
import pytest
from app import models as M, rising as R
from app.db import SessionLocal
pytestmark = pytest.mark.usefixtures("dated")

@pytest.fixture
def ready(client, monkeypatch):
    """Riya sees u1 (grown by 3 followers with old accounts); u2's followers have new accounts."""
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(R.BASE["features"], "risingCreators", True); monkeypatch.setattr(R, "NEW_MIN", 3); cache.clear(); now = M.now_ms()
    with SessionLocal() as db:
        db.query(M.Edge).filter(M.Edge.kind == "follow").delete()
        for who, age in (("u1", 40), ("u2", 5)):
            db.add(M.Post(id=f"rise-{who}", author_id=who, kind="thought", text="hello", interest="Life", mood="Happy", tags=[], at=now - 1000, audience="public"))
            for n in range(3):
                f = f"rise-{who}-{n}"; db.add(M.User(id=f, email=f"{f}@x.test", handle=f"@{f}", name="F", password_hash="x", created_at=now - age * R.DAY)); db.flush(); db.add(M.Edge(user_id=f, kind="follow", target=who, at=now - 1000))
        db.commit()
    yield
    cache.clear()

def change(**kw):
    from app.cache import cache
    with SessionLocal() as db:
        x = db.get(M.User, "u1")
        for k, v in kw.items(): setattr(x, k, v)
        db.commit()
    cache.clear()

def ids(client, h): return [x["user"]["id"] for x in client.get("/discovery/rising", headers=h).json()["items"]]

def test_only_real_growth(client, riya, ready): assert ids(client, riya) == ["u1"]

def test_off_is_not_found(client, riya, monkeypatch): assert client.get("/discovery/rising", headers=riya).status_code == 404

@pytest.mark.parametrize("why", ["blocked", "followed", "suspended", "private", "big", "quiet", "teen", "teen viewer", "limited by staff", "labelled sensitive", "muted", "muted edge", "not interested", "hidden profile"])
def test_who_is_left_out(client, riya, ready, monkeypatch, why):
    from app.cache import cache
    from app.private_account import set_private
    if why in ("blocked", "followed"):
        with SessionLocal() as db: db.add(M.Edge(user_id="usr_riya", kind="block" if why == "blocked" else "follow", target="u1")); db.commit()
    if why == "suspended": change(suspended=True)
    if why == "private":
        with SessionLocal() as db: x = db.get(M.User, "u1"); set_private(x, True); db.commit()
    if why == "big": monkeypatch.setattr(R, "MOST", 2)
    if why == "quiet":
        with SessionLocal() as db: db.query(M.Post).filter(M.Post.author_id == "u1").update({"audience": "circle"}); db.commit()      # every post of u1, also the seed's own
    if why == "limited by staff":
        with SessionLocal() as db: x = db.get(M.User, "u1"); x.settings = {**(x.settings or {}), "restrictedUntil": M.now_ms() + R.DAY}; db.commit()
    if why == "labelled sensitive":
        with SessionLocal() as db: db.add(M.KV(ns="user_label", key="u1", value={"sensitive": True})); db.commit()
    if why == "muted edge":
        with SessionLocal() as db: db.add(M.Edge(user_id="usr_riya", kind="mute", target="u1")); db.commit()
    if why in ("muted", "not interested", "hidden profile"):
        from app.content_prefs import ContentPref
        with SessionLocal() as db: db.add(ContentPref(user_id="usr_riya", module="glow", kind={"muted": "mute", "not interested": "ni"}.get(why, "hide"), target_type="profile" if why == "hidden profile" else "author", target="u1", **({"scope": "all"} if why == "muted" else {}))); db.commit()
    if why.startswith("teen"): monkeypatch.setattr("app.adult.is_known_adult", lambda x: x.id != ("usr_riya" if "viewer" in why else "u1"))
    cache.clear(); assert ids(client, riya) == []
