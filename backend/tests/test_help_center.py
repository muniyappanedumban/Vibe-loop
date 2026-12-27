"""EM-06/08: support hours + live availability, help search with misses, views, votes, popular, categories, related, contacts."""
import datetime as dt
from zoneinfo import ZoneInfo
from app.db import SessionLocal
from app import help_center as HC


def page(client, admin, slug, title, body="x", kind="guide"):
    assert client.post("/admin/pages", headers=admin, json={"slug": slug, "kind": kind, "title": title, "body": body, "published": True}).status_code == 200

def at(y, m, d, hh, mm=0): return dt.datetime(y, m, d, hh, mm, tzinfo=ZoneInfo("Asia/Kolkata"))


def test_hours_and_availability(client, admin, riya):
    assert client.put("/admin/support/hours", headers=riya, json={}).status_code == 403
    assert client.put("/admin/support/hours", headers=admin, json={"default": {"days": ["mon"], "open": "18:00", "close": "09:00"}}).status_code == 400
    client.put("/admin/support/hours", headers=admin, json={
        "default": {"days": ["mon", "tue", "wed", "thu", "fri"], "open": "09:00", "close": "18:00"},
        "departments": {"billing": {"days": ["mon", "tue", "wed", "thu", "fri", "sat"], "open": "10:00", "close": "16:00"}},
        "holidays": [{"date": "2026-12-25", "name": "Christmas", "kind": "public"}], "special": [{"date": "2026-12-24", "open": "09:00", "close": "13:00", "note": "Half day"}],
        "ai": {"available": True}, "responseHours": {"default": 24, "departments": {"billing": 8}}})
    with SessionLocal() as db:
        assert HC.availability(db, now=at(2026, 12, 1, 10))["status"] == "available"               # Tuesday 10:00 IST
        c = HC.availability(db, now=at(2026, 12, 1, 19)); assert c["status"] == "closed" and c["nextOpen"] == "2026-12-02T09:00"
        assert HC.availability(db, now=at(2026, 12, 6, 11))["status"] == "closed"                  # Sunday
        assert HC.availability(db, "billing", now=at(2026, 12, 5, 11))["status"] == "available"    # billing works Saturdays
        assert HC.availability(db, "billing", now=at(2026, 12, 1, 10))["estimatedResponseHours"] == 8
        h = HC.availability(db, now=at(2026, 12, 25, 11)); assert h["status"] == "holiday" and "Christmas" in h["message"]
        assert HC.availability(db, now=at(2026, 12, 24, 14))["status"] == "closed"                 # special half day
        assert HC.availability(db, now=at(2026, 12, 24, 12))["message"] == "Half day"
    client.put("/admin/support/hours", headers=admin, json={"closure": {"from": "2000-01-01", "to": "2100-01-01", "message": "System move"}})
    r = client.get("/support/availability").json(); assert r["status"] == "temporarily_closed" and r["ai"] is True and r["timezone"] == "Asia/Kolkata"


def test_search_views_votes_popular_categories(client, admin, riya):
    page(client, admin, "reset-password", "Reset your password", "Use Forgot password on the sign-in screen.")
    page(client, admin, "change-number", "Change your phone number", "Settings → Account → Phone.")
    r = client.get("/support/help/search?q=password").json(); assert r["items"][0]["slug"] == "reset-password"  # title match ranks first
    assert client.get("/support/help/search?q=zebra%20crossing").json()["contactSupport"] is True
    for _ in range(3): client.get("/support/help/reset-password")
    a = client.get("/support/help/reset-password").json(); assert a["views"] == 4
    client.post("/support/help/reset-password/vote", headers=riya, json={"helpful": True})
    client.post("/support/help/reset-password/vote", headers=riya, json={"helpful": True})   # same vote twice counts once
    v = client.post("/support/help/reset-password/vote", headers=riya, json={"helpful": False}); assert v.json() == {"views": 4, "helpful": 0, "unhelpful": 1}
    assert client.get("/support/help/popular").json()[0]["slug"] == "reset-password"
    client.put("/admin/help/categories", headers=admin, json=[{"id": "login", "name": "Login & account", "names": {"ta": "உள்நுழைவு"}}])
    assert client.put("/admin/help/reset-password/meta", headers=admin, json={"category": "nope"}).status_code == 400
    client.put("/admin/help/reset-password/meta", headers=admin, json={"category": "login", "related": ["change-number"], "actions": [{"label": "Open settings", "route": "Settings"}]})
    a = client.get("/support/help/reset-password").json()
    assert a["related"] == [{"slug": "change-number", "title": "Change your phone number"}] and a["actions"][0]["route"] == "Settings"
    client.put("/admin/help/welcome", headers=admin, json={"en": "Hi! How can we help?", "ta": "வணக்கம்!"})
    h = client.get("/support/help/home?lang=ta").json()
    assert h["welcome"] == "வணக்கம்!" and h["categories"][0]["name"] == "உள்நுழைவு" and h["categories"][0]["articles"][0]["slug"] == "reset-password"
    s = client.get("/admin/help/stats", headers=admin).json()
    assert s["unansweredSearches"][0]["q"] == "zebra crossing" and s["articles"][0]["slug"] == "reset-password"


def test_typed_contacts(client, admin):
    client.put("/admin/support/contacts", headers=admin, json={"privacy": {"email": "privacy@example.org", "verified": True},
                                                              "business": {"email": "biz@example.org", "verified": False}})
    ch = client.get("/support/contacts?module=glow").json()["channels"]
    assert ch == {"privacy": {"email": "privacy@example.org"}}
    client.put("/admin/support/contacts?state=TN", headers=admin, json={"privacy": {"email": "tn-privacy@example.org", "verified": True}})
    assert client.get("/support/contacts?module=glow&state=tn").json()["channels"]["privacy"]["email"] == "tn-privacy@example.org"
    assert client.get("/support/contacts?module=glow&state=KA").json()["channels"]["privacy"]["email"] == "privacy@example.org"
    assert client.get("/admin/support/contacts?state=TN", headers=admin).json()["state"] == "TN"


def test_article_media(client, admin):
    from tests.test_v4 import upload, PNG
    page(client, admin, "scan-qr", "Scan a group QR code")
    img = upload(client, admin, "step1.png", PNG)
    url = img["url"] if isinstance(img, dict) else img
    bad = client.put("/admin/help/scan-qr/meta", headers=admin, json={"media": [{"url": "/media/nope0000.png", "alt": "Step one"}]})
    assert bad.status_code == 400
    assert client.put("/admin/help/scan-qr/meta", headers=admin, json={"media": [{"url": url, "alt": "<b>x</b>"}]}).status_code == 400
    ok = client.put("/admin/help/scan-qr/meta", headers=admin, json={"media": [{"url": url, "alt": "Tap the QR icon", "caption": "Step 1", "afterParagraph": 1}]})
    assert ok.status_code == 200
    m = client.get("/support/help/scan-qr").json()["media"]
    assert m == [{"url": url, "alt": "Tap the QR icon", "caption": "Step 1", "afterParagraph": 1}]


def test_small_words_and_pieces_of_words_find_no_page():
    from app.help_center import ranked
    a = [{"title": "Data Receipt", "summary": "What this shows", "body": "It is your own profile."}, {"title": "Change your photo", "body": "Open your profile and tap the photo."}, {"title": "Reset password", "body": "Use a code."}]
    t = lambda q, s=0: [x["title"] for x in ranked(a, q, s)]
    assert t("How do I change my profile photo?") == ["Change your photo", "Data Receipt"] and t("How do I change my profile photo?", .6) == ["Change your photo"]
    assert t("pass") == ["Reset password"] and t("how is it") == ["Data Receipt"] and t("word") == [] and t("zebra crossing") == []
