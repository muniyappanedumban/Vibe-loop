"""R192: with features.rjiBusinessFacts on, an auto-reply draft may use the owner's own live business page and active products. Off: nothing."""
import pytest
from app import models as M, models_ads as A
from app.db import SessionLocal
from app.kvutil import kv_put
from app.config_resolver import BASE


def _seed(db):
    u = db.query(M.User).filter(M.User.email == "riya@vibeloop.app").order_by(M.User.id).first()
    adv = A.Advertiser(owner_id=u.id, business_name="Riya Sarees", website="https://riyasarees.example", email="shop@riyasarees.example", category="retail", status="active"); db.add(adv); db.flush()
    from app.business_page import NS
    kv_put(db, NS, adv.id, {"live": True, "handle": "riyasareesx", "about": "Handloom sarees from Kanchipuram", "hours": [{"open": "10:00", "close": "19:00"}] * 6 + [None]})
    db.add(M.Product(creator_id=u.id, title="Silk saree", price=249900, active=True, demo=False))
    db.add(M.Product(creator_id=u.id, title="Hidden draft", price=100, active=False, demo=False))
    db.commit(); return u


@pytest.fixture(autouse=True)
def _tidy():
    yield
    with SessionLocal() as db:
        from app.business_page import NS
        for adv in db.query(A.Advertiser).filter(A.Advertiser.business_name == "Riya Sarees").all():
            db.query(M.KV).filter(M.KV.ns == NS, M.KV.key == adv.id).delete(); db.delete(adv)
        db.query(M.Product).filter(M.Product.title.in_(("Silk saree", "Hidden draft"))).delete(synchronize_session=False); db.commit()


def test_off_gives_nothing_and_on_gives_only_the_owners_public_facts(client, monkeypatch):
    from app import rji_auto, business_page, realtime
    monkeypatch.setattr(business_page, "on", lambda db, u: True)
    with SessionLocal() as db:
        u = _seed(db)
        monkeypatch.setattr(realtime, "feature", lambda db, u, k, side=None: False)
        assert rji_auto.business_facts(db, u) == ""
        monkeypatch.setattr(realtime, "feature", lambda db, u, k, side=None: True)
        f = rji_auto.business_facts(db, u)
        assert "Riya Sarees" in f and "Handloom sarees" in f and "Mon 10:00-19:00" in f and "Sun closed" in f and "riyasarees.example" in f
        assert "Silk saree, INR 2499" in f and "Hidden draft" not in f
        other = db.query(M.User).filter(M.User.email == "admin@vibeloop.app").order_by(M.User.id).first()
        assert rji_auto.business_facts(db, other) == ""


def test_the_draft_hands_the_facts_to_the_model(client, monkeypatch):
    from app import rji_auto, rji_models, business_page, realtime
    monkeypatch.setattr(business_page, "on", lambda db, u: True); monkeypatch.setattr(realtime, "feature", lambda db, u, k, side=None: True)
    seen = {}
    def gen(db, u, tier, msgs, prefer="auto"): seen["steer"] = msgs[0]["text"]; return {"text": "The silk saree is INR 2499.", "model": "stub", "source": "server"}
    monkeypatch.setattr(rji_models, "generate", gen)
    with SessionLocal() as db:
        u = _seed(db); text, _ = rji_auto.draft_for(db, u, "free", {}, "silk saree price?", False)
    assert "Silk saree, INR 2499" in seen["steer"] and "never invent prices" in seen["steer"] and "2499" in text
