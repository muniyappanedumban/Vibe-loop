"""Links staff put into banners, announcements and promotions (app/safe_links.py)."""
import pytest
from app import safe_links as S

@pytest.mark.parametrize("link", [None, "", "vibeloop://open/Settings", "vibeloop://open/Pro?tab=a", "https://example.org/x", "https://www.example.org:443/"])
def test_allowed(link): assert S.problem(link, ["bad.in"]) is None

@pytest.mark.parametrize("link", ["vibeloop://open/DeleteAccount", "vibeloop://open/Payout?x=1", "http://example.org", "javascript:alert(1)", "https://1.2.3.4/x", "https://[::1]/", "https://u:p@example.org",
                                  "https://example.org:8443/", "https://localhost/", "https://xn--dndo-0ra.store/", "https://exаmple.org/", "https://a.bad.in/x", "https://bad.in./x", "https://example.org\\@evil.org/", "https://[x/", "/x"])
def test_refused(link): assert S.problem(link, ["bad.in"])

def test_a_banner(client, admin):
    put = lambda l: client.put("/admin/config/zone:IN-SOUTH", headers=admin, json={"banner": {"id": "x", "text": "Hi", "link": l}})  # noqa: E731
    assert [put(l).status_code for l in ("vibeloop://open/DeleteAccount", "https://1.2.3.4", 5)] == [400] * 3 and put("vibeloop://open/Settings").status_code == 200

def test_the_staff_blocklist_counts(client):
    from fastapi import HTTPException
    from app import models as M
    from app.db import SessionLocal
    with SessionLocal() as db:
        db.merge(M.KV(ns="safety", key="links", value={"blockedDomains": ["bad.in"], "version": 1})); db.flush(); S.need(db, None, "https://example.org")
        with pytest.raises(HTTPException) as e: S.need(db, "https://example.org", "https://x.bad.in")
        assert e.value.status_code == 400
