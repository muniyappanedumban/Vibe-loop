"""R155.15 LiveCart (tab vibeloop9, FEATURE_COMPLETION_REGISTER): a live selling session is OFF until the admin turns it on, needs an invitation in
Hush, shows the seller's products only to whoever may open the session, and is refused for a minor."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_loop_sessions import put_rule, handle, MIN
from tests.test_v5 import set_features      # merges into the base: PUT /admin/config/base replaces it
pytestmark = pytest.mark.usefixtures("dated")


def on(client, admin):
    set_features(client, admin, liveCart=True)
    r = put_rule(client, admin, "liveCart", {"functions": {"video": True}}); assert r.status_code == 200, r.text


def body(**kw): return {"module": "liveCart", "side": "hush", "title": "Saree sale tonight", "how": "video", "startsAt": M.now_ms() + 10 * MIN, "minutes": 60, "seats": 2, **kw}


def test_live_cart_is_off_then_shows_the_sellers_products_to_the_invited_only(client, riya, admin):
    u1, u3 = login(client, "u1@demo.vibeloop.app"), login(client, "u3@demo.vibeloop.app")
    assert client.post("/loop-sessions", headers=riya, json=body(invite=[handle(client, u1)])).status_code == 404      # OFF by default
    on(client, admin)
    try:
        assert client.post("/loop-sessions", headers=riya, json=body()).status_code == 400      # Hush: invite at least one person
        r = client.post("/loop-sessions", headers=riya, json=body(invite=[handle(client, u1)])); assert r.status_code == 200, r.text
        sid = r.json()["id"]
        got = client.get(f"/loop-sessions/{sid}", headers=u1); assert got.status_code == 200 and "products" in got.json()
        assert client.get(f"/loop-sessions/{sid}", headers=u3).status_code == 404      # not invited: the session isn't there for them
    finally:
        set_features(client, admin, liveCart=False)


def test_a_minor_cannot_host_a_live_sale(client, riya, admin):
    on(client, admin)
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); was = dict(u.profile or {}); u.profile = {**was, "birthDate": "2012-01-01"}; db.commit()
    try: assert client.post("/loop-sessions", headers=riya, json=body(invite=["@u1"])).status_code in (403, 404)
    finally:
        with SessionLocal() as db: db.get(M.User, "usr_riya").profile = was; db.commit()
        set_features(client, admin, liveCart=False)
