"""An answer without the browser's permission header reaches the admin panel, the Ads Manager and the web app as "no internet".
The layer that adds the header therefore stands outside every other one, and the answers the outer layers give carry it too."""
import asyncio
from fastapi.testclient import TestClient
from app.main import app
from app.config import CORS_ORIGINS

c = TestClient(app)
SITE = "https://admin.example.com" if "*" in CORS_ORIGINS else CORS_ORIGINS[0]
H = {"Origin": SITE}


def test_the_browser_layer_is_the_outermost():
    first = app.user_middleware[0].cls.__name__
    assert first == "CORSMiddleware", f"{first} was added after the browser layer in main.py: move its line above that layer"
    assert [m.cls.__name__ for m in app.user_middleware].count("CORSMiddleware") == 1


def test_a_closed_raji_door_is_an_answer_and_not_no_internet():
    r = c.get("/rji/voice/capabilities", headers=H)
    assert r.status_code == 404 and r.headers.get("access-control-allow-origin") in ("*", SITE)


def test_the_question_before_the_call_is_answered_for_a_closed_door():
    r = c.options("/rji/voice/capabilities", headers={**H, "Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": "authorization,x-device-id"})
    assert r.status_code == 200 and "GET" in r.headers["access-control-allow-methods"]


def test_the_admin_may_send_why_a_change_is_made():
    r = c.options("/admin/money/settings", headers={**H, "Access-Control-Request-Method": "PUT", "Access-Control-Request-Headers": "authorization,content-type,x-step-up,x-reason"})
    assert r.status_code == 200 and "x-reason" in r.headers["access-control-allow-headers"].lower()


def test_a_slow_answer_says_so_to_the_browser():
    """The layers that answer 503, 504 and 429 stood outside the browser layer; the app and the panels have words for each of them."""
    from starlette.middleware.cors import CORSMiddleware
    from app.middleware import TimeoutMiddleware

    async def slow(scope, receive, send): await asyncio.sleep(5)
    layer = next(m for m in app.user_middleware if m.cls is CORSMiddleware)
    r = TestClient(CORSMiddleware(TimeoutMiddleware(slow, timeout=0.05), **layer.kwargs)).get("/feed", headers=H)
    assert r.status_code == 504 and r.headers.get("access-control-allow-origin") in ("*", SITE) and r.json()["detail"]
