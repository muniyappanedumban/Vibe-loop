"""C/9: the count of what is left from outside India finds each kind, names nobody and changes nothing."""
import contextlib, io
from app import models as M, models_ads as A
from app.db import SessionLocal, engine
from scripts import legacy_countries as L


def test_each_kind_is_found_and_india_is_not(client):
    with engine.connect() as c: before = {r[:2] for r in L.found(c)}
    with SessionLocal() as db:
        u, v = db.get(M.User, "u1"), db.get(M.User, "u4"); u.phone, u.profile = "+4470000001", {**(u.profile or {}), "country": "gb"}; v.phone, v.profile = "+919876500001", {**(v.profile or {}), "country": "IN"}
        for cur in ("USD", "INR"): db.add(M.Order(user_id="u1", kind="tip", ref_id="z", amount=100, currency=cur, provider="razorpay"))
        adv = A.Advertiser(owner_id="u1", business_name="Z", email="z@z.test", category="food", phone="9876500002"); db.add(adv); db.flush()
        db.add(A.Campaign(advertiser_id=adv.id, name="Z", budget=1, start_at=1, end_at=2, targeting={"countries": ["IN", "US"]}))
        db.merge(M.KV(ns="config", key="country:FR", value={})); db.merge(M.KV(ns="config", key="country:IN", value={})); db.commit()
    with engine.connect() as c: rows = L.found(c)
    new = {r[:2] for r in rows} - before
    assert {("orders.currency", "USD"), ("users.phone", "not +91"), ("users.profile.country", "GB"), ("campaigns.targeting.countries", "US"), ("config layer", "country:FR")} <= new | before
    assert not any(w in ("INR", "IN", "country:IN") for _, w, *_ in rows) and not any(r[0] == "advertisers.phone" for r in rows)
    said = io.StringIO()
    with contextlib.redirect_stdout(said): assert L.main() == 0
    said = said.getvalue(); assert "nothing changed" in said and "+44" not in said and "u1" not in said
