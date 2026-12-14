"""Owner directive 5 Dec (FEATURE_COMPLETION_REGISTER FC-01..FC-10): every named module that had no test of its own is tried end to end
on the shared engines: OFF by default, ON through the admin (switch + its functions), a published item reaches another person,
and OFF again closes it. R155.2 Trip Circles, .3 LifeSync (Glow side), .8 EventPulse, .9 FocusRooms (sessions); .10 LocalLoop (posts)."""
import pytest
from app import models as M
from tests.conftest import login
from tests.test_loop_sessions import base, rule, body as session_body
pytestmark = pytest.mark.usefixtures("dated")
MIN = 60_000


@pytest.fixture()
def u1(client): return login(client, "u1@demo.vibeloop.app")


@pytest.mark.parametrize("module,kind", [("tripCircles", None), ("lifeSync", None), ("eventPulse", "talk"), ("focusRooms", None)])
def test_a_session_module_is_off_then_on_then_off(client, riya, admin, u1, module, kind):
    b = session_body(module=module, title=f"{module} test", **({"kind": kind} if kind else {}))
    assert client.post("/loop-sessions", headers=riya, json=b).status_code == 404                     # OFF by default
    rule(client, admin, module, "video", "anyHost", "noReview", *([f"kind_{kind}"] if kind else []))
    r = client.post("/loop-sessions", headers=riya, json=b); assert r.status_code == 200, r.text
    sid = r.json()["id"]
    seen = [x["id"] for x in client.get(f"/loop-sessions?module={module}&side=glow", headers=u1).json()["items"]]
    assert sid in seen                                                                                  # another person finds it
    base(client, admin, {"features": {module: False}})
    assert client.get(f"/loop-sessions/options?module={module}", headers=u1).status_code == 404         # OFF again: closed on the server


def test_localloop_posts_are_off_then_on_then_off(client, riya, admin, u1):
    b = {"module": "localLoop", "side": "glow", "type": "notice", "kind": "general", "title": "Water off on Sunday", "area": "Adyar"}
    assert client.post("/loop-posts", headers=riya, json=b).status_code == 404
    rule(client, admin, "localLoop", "anyHost", "noReview", "kind_general")
    r = client.post("/loop-posts", headers=riya, json=b); assert r.status_code == 200, r.text
    pid = r.json()["id"]
    assert pid in [x["id"] for x in client.get("/loop-posts?module=localLoop&side=glow", headers=u1).json()["items"]]
    base(client, admin, {"features": {"localLoop": False}})
    assert client.post("/loop-posts", headers=riya, json=b).status_code == 404
