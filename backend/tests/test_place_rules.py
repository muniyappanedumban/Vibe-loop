"""Owner 12 Dec (#35): languages and creator shares per state, both OFF. A state with nothing set follows all India."""
import pytest
from app import place_rules as PR, ledger, realtime
from app import models as M
from app.db import SessionLocal

WHY = {"reason": "owner decision 35"}


@pytest.fixture()
def on(monkeypatch):
    real = realtime.feature
    monkeypatch.setattr(PR, "feature", lambda db, u, flag, side=None: True if flag in ("placeLanguages", "placePayouts") else real(db, u, flag, side))


def _state(uid, st):
    with SessionLocal() as db:
        u = db.get(M.User, uid); old = u.state; u.state = st; db.commit(); return old


def test_off_changes_nothing(client, admin):
    assert client.get("/languages/suggested", headers=admin).json() == {"on": False, "state": "", "first": []}
    assert client.put("/admin/places/payout-shares", json={"state": "TN", "creatorShareBps": 9000, **WHY}, headers=admin).status_code == 200
    old = _state("u4", "TN")
    try:
        with SessionLocal() as db:
            assert PR.share_for(db, "u4") is None and not ledger.split(db, 10000, "tip", "u4")["source"].startswith("place")
    finally:
        _state("u4", old); client.put("/admin/places/payout-shares", json={"state": "TN", "creatorShareBps": None, **WHY}, headers=admin)


def test_languages_of_the_state_come_first(client, admin, on):
    with SessionLocal() as db: me = db.scalar(__import__("sqlalchemy").select(M.User.id).where(M.User.email == "admin@vibeloop.app"))
    old = _state(me, "TN")
    try:
        assert client.get("/languages/suggested", headers=admin).json() == {"on": True, "state": "TN", "first": ["ta"]}
        assert client.put("/admin/places/languages", json={"state": "TN", "languages": ["ta", "xx"], **WHY}, headers=admin).status_code == 400
        assert client.put("/admin/places/languages", json={"state": "ZZ", "languages": ["ta"], **WHY}, headers=admin).status_code == 422
        r = client.put("/admin/places/languages", json={"state": "TN", "languages": ["ta", "te", "ta"], **WHY}, headers=admin).json()
        assert next(x for x in r["states"] if x["state"] == "TN")["languages"] == ["ta", "te"]
        assert client.get("/languages/suggested", headers=admin).json()["first"] == ["ta", "te"]
        _state(me, "")
        assert client.get("/languages/suggested", headers=admin).json() == {"on": True, "state": "", "first": []}      # no place: all India
    finally:
        _state(me, old)
        with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns == "places").delete(); db.commit()


def test_a_state_share_is_used_and_others_follow_all_india(client, admin, on):
    old = _state("u4", "TN")
    try:
        with SessionLocal() as db: base = ledger.split(db, 10001, "tip", "u4")
        assert client.put("/admin/places/payout-shares", json={"state": "TN", "creatorShareBps": 10001, **WHY}, headers=admin).status_code == 422
        assert client.put("/admin/places/payout-shares", json={"state": "TN", "creatorShareBps": 9000, **WHY}, headers=admin).json()["states"][0]["creatorShareBps"] == 9000
        with SessionLocal() as db:
            s = ledger.split(db, 10001, "tip", "u4")
            assert s["source"] == "place:TN" and s["creatorShare"] == 9000 and s["commission"] == 1001 and s["creatorShare"] + s["commission"] == 10001   # the platform takes the remainder
        _state("u4", "KA")
        with SessionLocal() as db: assert ledger.split(db, 10001, "tip", "u4") == base            # no share for KA: all India
        _state("u4", "TN")
        client.put("/admin/places/payout-shares", json={"state": "TN", "creatorShareBps": None, **WHY}, headers=admin)
        with SessionLocal() as db: assert ledger.split(db, 10001, "tip", "u4") == base
    finally:
        _state("u4", old)
        with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns == "places").delete(); db.commit()


def test_a_creators_own_rule_beats_the_state(client, admin, on):
    old = _state("u4", "TN")
    try:
        client.put("/admin/places/payout-shares", json={"state": "TN", "creatorShareBps": 9000, **WHY}, headers=admin)
        with SessionLocal() as db:
            r = ledger.CommissionRule(scope="creator", product="any", subject_id="u4", creator_share_bps=7000, effective_from=M.now_ms() - 1000, created_by="t"); db.add(r); db.commit(); rid = r.id
            try: assert ledger.split(db, 10000, "tip", "u4")["creatorShare"] == 7000
            finally: db.delete(db.get(ledger.CommissionRule, rid)); db.commit()
    finally:
        _state("u4", old)
        with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns == "places").delete(); db.commit()


def test_every_default_language_is_one_the_app_has():
    from app.config_resolver import ALL_LANGS
    from app.geo_india import STATES
    codes = {s[0] for s in STATES}
    assert all(c in ALL_LANGS for v in PR.DEFAULT_LANGS.values() for c in v) and set(PR.DEFAULT_LANGS) <= codes
