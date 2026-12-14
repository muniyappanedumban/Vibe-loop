"""R24: the app's Insights ask how often a Drop was opened on the website (features["publicSite.views"], OFF)."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_public_discover import put

pytestmark = pytest.mark.usefixtures("dated")
ONE, TWO = {"user-agent": "Mozilla/5.0 (Android 14) Firefox/130"}, {"user-agent": "Mozilla/5.0 (iPhone) Safari/605"}


def drop(**kw):
    with SessionLocal() as db:
        db.get(M.User, "usr_riya").verified = True
        p = M.Post(author_id="usr_riya", kind="thought", text="Open me", **{"audience": "public", **kw}); db.add(p); db.commit(); return p.id

def seen(client, pid, h): r = client.get(f"/posts/{pid}/web-views", headers=h); assert r.status_code == 200, r.text; return r.json()["webViews"]


def test_off_counts_nothing(client, riya):
    pid = drop(); assert client.get(f"/_site/p/{pid}", headers=ONE).status_code == 200 and seen(client, pid, riya) == 0
    assert client.get(f"/posts/{pid}/web-views", headers=riya).json()["on"] is False      # the app then shows no line


def test_each_visitor_counts_once_and_only_the_author_reads_it(client, admin, riya):
    pid, closed = drop(), drop(audience="followers"); put(client, admin, **{"publicSite.views": True})
    for h in (ONE, ONE, TWO, {"user-agent": "Googlebot/2.1"}, {"user-agent": "WhatsApp/2.24"}): assert client.get(f"/_site/p/{pid}", headers=h).status_code == 200
    assert seen(client, pid, riya) == 2 and client.get(f"/posts/{pid}/web-views", headers=riya).json()["on"] is True
    with SessionLocal() as db: assert (db.get(M.Post, pid).views or 0) == 0      # ranking's number stays the app's
    client.get(f"/_site/p/{closed}", headers=ONE); assert seen(client, closed, riya) == 0      # no page, no visit
    assert client.get(f"/posts/{pid}/web-views", headers=login(client, "u1@demo.vibeloop.app")).status_code == 404


def test_one_address_with_made_up_browsers_is_stopped(client, admin, riya, monkeypatch):
    from app import web_views
    monkeypatch.setattr(web_views, "PER_IP", 3); pid = drop(); put(client, admin, **{"publicSite.views": True})
    for i in range(6): client.get(f"/_site/p/{pid}", headers={"user-agent": f"Mozilla/5.0 made up {i}"})
    assert seen(client, pid, riya) == 3


def test_a_fault_never_stops_the_page(client, admin, monkeypatch):
    from app import ratelimit
    pid = drop(); put(client, admin, **{"publicSite.views": True})
    def broken(*a): raise RuntimeError("down")
    monkeypatch.setattr(ratelimit.limiter, "hit", broken); r = client.get(f"/_site/p/{pid}", headers=ONE); assert r.status_code == 200 and "Open me" in r.text
