"""R167-03 VibeSync: open Glow sessions starting soon, across the session modules; OFF; known adults; blocks; what one joined before first."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_loop_sessions import body as session_body, rule
pytestmark = pytest.mark.usefixtures("dated")
MIN = 60_000


@pytest.fixture()
def u1(client): return login(client, "u1@demo.vibeloop.app")


def test_now_lists_what_starts_soon_and_respects_the_rules(client, riya, admin, u1, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    assert client.get("/vibesync/now", headers=u1).status_code == 404                                   # OFF
    rule(client, admin, "focusRooms", "video", "anyHost", "noReview")
    soon = client.post("/loop-sessions", headers=riya, json=session_body(module="focusRooms", title="Study now", startsAt=M.now_ms() + 20 * MIN)).json()["id"]
    later = client.post("/loop-sessions", headers=riya, json=session_body(module="focusRooms", title="Study tonight", startsAt=M.now_ms() + 600 * MIN)).json()["id"]
    monkeypatch.setitem(BASE["features"], "vibeSync", True)
    got = client.get("/vibesync/now?within=60", headers=u1).json()
    assert [x["id"] for x in got["items"]] == [soon] and got["modules"] == ["focusRooms"] and later not in str(got)
    assert client.get("/vibesync/now", headers=riya).json()["items"] == []                              # not one's own
    me = client.get("/me", headers=u1).json()["id"]; host = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db: db.merge(M.Edge(user_id=me, kind="block", target=host)); db.commit()
    assert client.get("/vibesync/now", headers=u1).json()["items"] == []                                # a block hides the host
    with SessionLocal() as db: db.query(M.Edge).filter_by(user_id=me, kind="block", target=host).delete(); u = db.get(M.User, me); u.profile = {**(u.profile or {}), "teen": True}; db.commit()
    assert client.get("/vibesync/now", headers=u1).json()["items"] == []                                # under 18: nothing
