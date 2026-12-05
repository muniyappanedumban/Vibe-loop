"""R144: location for ads, opt-in only (vibeloop5's DPDP read): separate consent with a notice version, coarse unless precise is both
chosen and allowed, one overwritten point, never for under-18s, withdrawal clears it, ads see only the coarse point with ad consent."""
import pytest
from app import models as M, ad_location as AL
from app.config_resolver import BASE
from app.db import SessionLocal

pytestmark = pytest.mark.usefixtures("dated")


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    from app import location_gate
    monkeypatch.setattr(location_gate, "allowed", lambda db, u: True)      # the one place gate is tested in test_location_gate; here it is open


def on(monkeypatch, *keys):
    from app.cache import cache
    for k in keys: monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()


def point(client, h, **k): return client.post("/me/location", headers=h, json={"lat": 12.12345, "lng": 78.15867, "trigger": "login", **k})


def test_off_by_default(client, riya):
    assert BASE["features"]["location_consent"] is False and client.get("/me/location-consent", headers=riya).status_code == 404


def test_consent_first_coarse_and_one_point(client, riya, monkeypatch):
    on(monkeypatch, "location_consent")
    assert client.get("/me/location-consent", headers=riya).json()["choice"] is None
    assert point(client, riya).status_code == 403                                                   # nothing without consent
    assert client.put("/me/location-consent", headers=riya, json={"choice": "approx", "noticeVersion": "old"}).status_code == 400
    assert client.put("/me/location-consent", headers=riya, json={"choice": "precise", "noticeVersion": AL.NOTICE_VERSION}).json()["choice"] == "precise"
    assert point(client, riya).json()["stored"] == "approx"                                         # precise chosen but the admin switch is off
    with SessionLocal() as db: v = db.get(M.KV, ("ad_loc", "usr_riya")).value; assert (v["lat"], v["lng"]) == (12.12, 78.16)
    point(client, riya, lat=13.0, trigger="switch")
    with SessionLocal() as db: assert db.query(M.KV).filter_by(ns="ad_loc", key="usr_riya").count() == 1 and db.get(M.KV, ("ad_loc", "usr_riya")).value["lat"] == 13.0
    on(monkeypatch, "location_precise"); assert point(client, riya).json()["stored"] == "approx"                    # never a precise point (DPDP minimisation)
    with SessionLocal() as db: assert db.get(M.KV, ("ad_loc", "usr_riya")).value["lat"] == 12.12
    assert client.put("/me/location-consent", headers=riya, json={"choice": "none", "noticeVersion": AL.NOTICE_VERSION}).status_code == 200
    with SessionLocal() as db: assert db.get(M.KV, ("ad_loc", "usr_riya")) is None                # withdrawn: cleared at once
    assert point(client, riya).status_code == 403


def test_under_18_never(client, monkeypatch):
    on(monkeypatch, "location_consent")
    with SessionLocal() as db: u = db.get(M.User, "u2"); u.profile = {**(u.profile or {}), "birthDate": "2012-01-01", "teen": True}; db.commit()
    from tests.conftest import login
    h = login(client, "u2@demo.vibeloop.app")
    assert client.put("/me/location-consent", headers=h, json={"choice": "approx", "noticeVersion": AL.NOTICE_VERSION}).status_code == 403


def test_ads_get_only_the_coarse_point_with_ad_consent(client, riya, monkeypatch):
    on(monkeypatch, "location_consent", "location_precise")
    client.put("/me/location-consent", headers=riya, json={"choice": "precise", "noticeVersion": AL.NOTICE_VERSION}); point(client, riya)
    import app.ads_auction as AA
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya")
        monkeypatch.setattr(AA, "personalized", lambda u, db=None: False); assert AL.for_ads(db, u) is None
        monkeypatch.setattr(AA, "personalized", lambda u, db=None: True); assert AL.for_ads(db, u) == (12.12, 78.16)    # coarse even when precise is kept
        r = db.get(M.KV, ("ad_loc", "usr_riya")); r.value = {**r.value, "at": M.now_ms() - 31 * 86_400_000}; db.commit()
        assert AL.for_ads(db, u) is None


def test_the_sweep_removes_old_points_of_inactive_people(client, riya, monkeypatch):
    on(monkeypatch, "location_consent")
    client.put("/me/location-consent", headers=riya, json={"choice": "approx", "noticeVersion": AL.NOTICE_VERSION}); point(client, riya)
    with SessionLocal() as db: r = db.get(M.KV, ("ad_loc", "usr_riya")); r.value = {**r.value, "at": M.now_ms() - 31 * 86_400_000}; db.commit()
    with SessionLocal() as db: assert AL.sweep(db) == 1 and db.get(M.KV, ("ad_loc", "usr_riya")) is None


def test_a_yes_can_be_removed_content_after_the_feature_is_switched_off(client, riya, monkeypatch):
    on(monkeypatch, "location_consent")
    yes = {"choice": "approx", "noticeVersion": AL.NOTICE_VERSION}; assert client.put("/me/location-consent", headers=riya, json=yes).status_code == 200
    assert point(client, riya).status_code == 200
    monkeypatch.setitem(BASE["features"], "location_consent", False)
    from app.cache import cache
    cache.clear()
    assert client.get("/me/location-consent", headers=riya).json()["choice"] == "approx" and client.put("/me/location-consent", headers=riya, json=yes).status_code == 404
    assert client.put("/me/location-consent", headers=riya, json={"choice": "none", "noticeVersion": "older"}).json()["choice"] == "none"
    with SessionLocal() as db: assert db.get(M.KV, ("ad_loc", "usr_riya")) is None


def test_the_place_gate_is_asked_each_time(client, riya, monkeypatch):
    """vibeloop4: whoever writes or serves a place asks location_gate.allowed(); closed = nothing stored, nothing given to ads."""
    on(monkeypatch, "location_consent")
    assert client.put("/me/location-consent", headers=riya, json={"choice": "approx", "noticeVersion": AL.NOTICE_VERSION}).status_code == 200
    assert point(client, riya).status_code == 200
    from app import location_gate
    monkeypatch.setattr(location_gate, "allowed", lambda db, u: False)
    assert point(client, riya).status_code == 403
    with SessionLocal() as db: assert AL.for_ads(db, db.get(M.User, "usr_riya")) is None


def test_the_point_goes_when_someone_is_no_longer_a_known_adult(client, riya, monkeypatch):
    on(monkeypatch, "location_consent")
    assert client.put("/me/location-consent", headers=riya, json={"choice": "approx", "noticeVersion": AL.NOTICE_VERSION}).status_code == 200
    assert point(client, riya).status_code == 200
    import app.adult as AD
    monkeypatch.setattr(AD, "is_known_adult", lambda u, *a, **k: False)
    with SessionLocal() as db:
        assert AL.for_ads(db, db.get(M.User, "usr_riya")) is None; db.commit()
        assert db.get(M.KV, (AL.NS_POINT, "usr_riya")) is None
