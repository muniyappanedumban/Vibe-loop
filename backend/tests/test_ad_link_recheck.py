"""Gap L1525: an approved ad's links are checked again later (adworks.linkRecheck, OFF); a link that turned bad sends it back to review."""
import pytest
from app.db import SessionLocal
from app import ad_link_recheck as AL
from app.config_resolver import BASE
from tests.test_ad_creatives import setup, go_live, upload, fake_provider  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")


def _approved(client, admin, riya):
    a, cp = setup(client, admin, riya)
    cr = client.post(f"/business/campaigns/{cp['id']}/creatives", json={"format": "image", "title": "Fresh dosa", "url": "https://dosa.example.in/menu",
                                                                        "media": [{"mediaId": upload(client, riya)}]}, headers=riya).json()
    client.post(f"/business/creatives/{cr['id']}/submit", headers=riya)
    client.post(f"/admin/ads/creatives/{cr['id']}/review", json={"action": "approve", "note": "ok"}, headers=admin)
    go_live(client, admin, riya, cp); return cr


def status(cid):
    from app.routes_ad_creatives import AdCreative
    with SessionLocal() as db: x = db.get(AdCreative, cid); return x.status, x.review_note


def test_off_by_default_then_a_link_that_turned_bad_goes_back_to_review(client, admin, riya, monkeypatch):
    from app.cache import cache
    cr = _approved(client, admin, riya); assert status(cr["id"])[0] == "approved"
    with SessionLocal() as db: assert AL.recheck(db) == 0                                # OFF: nothing looked at
    monkeypatch.setitem(BASE["features"], "adworks.linkRecheck", True); cache.clear()
    with SessionLocal() as db: assert AL.recheck(db) == 0                                # still fine
    assert status(cr["id"])[0] == "approved"
    import app.routes_ad_creatives as RC
    real = RC.safety_settings; monkeypatch.setattr(RC, "safety_settings", lambda db: {**real(db), "blockedDomains": ["example.in"]})   # staff add the domain later
    with SessionLocal() as db: assert AL.recheck(db) == 1
    st, note = status(cr["id"]); assert st == "pending" and "dosa.example.in" in note
    with SessionLocal() as db:      # vibeloop4: the business is told why its ad stopped
        from sqlalchemy import select
        from app import models as M
        assert db.scalar(select(M.Notice).where(M.Notice.user_id == "usr_riya", M.Notice.title == "Your ad is paused while its link is checked again"))


def test_the_lookup_hook_can_refuse_a_link(monkeypatch):
    monkeypatch.setattr(AL, "lookup", lambda u: "Known phishing page" if "bad" in u else None)
    assert AL.problem_of("https://bad.example.in/x", []) == "Known phishing page" and AL.problem_of("https://good.example.in", []) is None
    assert AL.problem_of("http://plain.example.in", []) and AL.problem_of("https://1.2.3.4/x", [])
