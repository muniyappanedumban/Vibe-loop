"""vibeloop3's real-user check of joined-c1 (4 Dec): ad drafts while payments are off, a legal link only once published, a heading on a post page, legal drafts."""
from app.db import SessionLocal
from app import models as M
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # a business account is for known adults (as test_ad_creatives)


def money(client, admin, **k): assert client.put("/admin/money/settings", headers=admin, json={**k, "reason": "test setup"}).status_code == 200


def test_ads_on_payments_off_drafts_work_submit_says_why(client, admin, riya):
    money(client, admin, money=False, ads=True)
    r = client.post("/business/account", headers=riya, json={"businessName": "Riya Bakes", "email": "riya@example.in", "category": "other"})
    assert r.status_code in (200, 409), r.text          # 409: the seed already gave Riya one
    money(client, admin, ads=False)
    r = client.post("/business/campaigns", headers=riya, json={"name": "Off", "budget": 100000, "startAt": M.now_ms(), "endAt": M.now_ms() + 86_400_000})
    assert r.status_code == 403 and "switched off" in r.json()["detail"]


def test_footer_links_legal_pages_only_once_published(client, admin):
    from app.cache import cache
    with SessionLocal() as db:
        for s in ("privacy", "terms"):
            if (p := db.get(M.Page, s)): db.delete(p)
        db.commit()
    cache.clear()
    h = client.get("/_site/about").text
    assert "/legal/privacy" not in h and "/legal/terms" not in h
    r = client.post("/admin/legal/drafts", headers=admin); assert r.status_code == 200 and sorted(r.json()["made"]) == ["brand-agreement", "creator-agreement", "privacy", "refund-policy", "subscription-policy", "terms"]
    assert client.post("/admin/legal/drafts", headers=admin).json()["made"] == []          # never replaces staff's words
    cache.clear()
    assert "/legal/privacy" not in client.get("/_site/about").text and client.get("/_site/legal/privacy").status_code == 404   # drafts stay hidden
    with SessionLocal() as db:
        p = db.get(M.Page, "privacy"); assert "DRAFT FOR THE LAWYER" in p.body and not p.published; p.published = True; db.commit()
    cache.clear()
    h = client.get("/_site/about").text; assert "/legal/privacy" in h and "/legal/terms" not in h
    assert client.get("/_site/legal/privacy").status_code == 200


def test_legal_drafts_are_staff_only(client, riya): assert client.post("/admin/legal/drafts", headers=riya).status_code in (401, 403)
