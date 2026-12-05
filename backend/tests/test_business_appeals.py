"""R169: a refused business appeals through the one appeals queue (features.businessAppeals, OFF); a reversal only sends it back to review."""
from app import models as M, models_ads as A
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal


def _biz(status="rejected", owner="usr_riya", aid="ba_a"):
    with SessionLocal() as db:
        db.add(A.Advertiser(id=aid, owner_id=owner, business_name="B", email="b@e.com", category="food", status=status)); db.commit()


def test_off_by_default_then_owner_only_and_back_to_review(client, admin, riya, monkeypatch):
    _biz(); _biz(status="verified", owner="u1", aid="ba_ok"); _biz(owner="u3", aid="ba_other")
    ask = lambda aid: client.post("/appeals", headers=riya, json={"kind": "business", "target": aid, "reason": "Our papers are in order now"})      # noqa: E731
    assert ask("ba_a").status_code == 404      # OFF: as if there were nothing to appeal
    for k in ("adsManager", "businessAppeals"): monkeypatch.setitem(BASE["features"], k, True)      # it needs the Ads Manager on
    cache.clear()
    assert ask("ba_ok").status_code == 404 and ask("ba_other").status_code == 404      # not riya's: only a refused business, only its owner
    ap = ask("ba_a"); assert ap.status_code == 200, ap.text
    assert ask("ba_a").status_code == 409      # one open appeal at a time
    assert client.post(f"/admin/appeals/{ap.json()['id']}/decide", headers=admin, json={"decision": "reverse", "note": "papers fine"}).status_code == 200
    with SessionLocal() as db:
        assert db.get(A.Advertiser, "ba_a").status == "pending"      # back to review: an appeal never verifies a business
        assert db.query(M.Notice).filter(M.Notice.user_id == "usr_riya", M.Notice.kind == "business").count() >= 1
    cache.clear()
