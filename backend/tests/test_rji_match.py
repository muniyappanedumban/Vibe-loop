"""R192 matched audience (safe form of mobile-number targeting): opt-in + adult + ads-personalised only, numbers never stored, a hard floor,
counts shown as a band only, a daily cap, near-duplicate refusal, 30-day expiry, and it only narrows reach. OFF by default."""
import pytest
from app import models as M, rji_match
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_promotions import brand, P, staff, live

FIND_NS = "contact_find"

@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("rji", "rjiMatchedAudience", "promotions", "contactMatch"): monkeypatch.setitem(BASE["features"], k, True)

def _live_promo(client, admin):
    client.put("/admin/promotions/settings", headers=admin, json={"enabled": True})
    reviewer = staff(client, "u1", "marketing_admin"); bid = brand(client, admin)
    return live(client, admin, reviewer, P(bid, surfaces=["home"], text="hi"))["id"]

def _people(n, prefix, phone_base, findable=True, adult=True, ads=True):
    with SessionLocal() as db:
        for i in range(n):
            uid = f"{prefix}{i}"
            db.merge(M.User(id=uid, email=f"{uid}@x.vibeloop.app", handle=f"@{uid}", name=uid, role="user", password_hash="x",
                            phone=f"{phone_base}{i:03d}", phone_verified=True,
                            profile={"birthDate": "1995-01-01", "teen": False} if adult else {"teen": True},
                            social={"adPrefs": {"personalized": bool(ads)}}))   # R32 opt-in lives on u.social, read by ads_auction.personalized
            if findable: db.merge(M.KV(ns=FIND_NS, key=uid, value=True))
        if ads: db.merge(M.KV(ns="ads", key="policy", value={"personalization": True}))   # admin personalisation switch ON (R32)
        db.commit()
    return [f"{phone_base}{i:03d}" for i in range(n)]

def test_off_by_default(client, admin):
    assert client.post("/admin/rji/audience/x", headers=admin, json={"numbers": ["919000000001"], "consent": "lawful basis here ok"}).status_code == 404

def test_floor_refuses_and_never_shows_a_number(client, admin, on):
    pid = _live_promo(client, admin); nums = _people(3, "maa", "9199000")
    r = client.post(f"/admin/rji/audience/{pid}", headers=admin, json={"numbers": nums, "attested": True, "consent": "They opted in on my shop form, basis kept."})
    assert r.status_code == 422 and "3" not in r.json()["detail"] and str(rji_match.MIN_FLOOR) in r.json()["detail"]   # no exact count leaked

def test_only_opted_in_adults_with_ads_on_match(client, admin, monkeypatch, on):
    monkeypatch.setattr(rji_match, "MIN_FLOOR", 2)
    pid = _live_promo(client, admin)
    ok = _people(2, "mok", "9188100")                                    # opt-in adult, ads on
    _people(2, "mno", "9188200", findable=False)                         # not findable
    _people(2, "mtn", "9188300", adult=False)                            # teen
    _people(2, "mad", "9188400", ads=False)                              # ads off
    allnums = [f"9188{b}00{i:03d}" for b in (1, 2, 3, 4) for i in range(2)]
    r = client.post(f"/admin/rji/audience/{pid}", headers=admin, json={"numbers": allnums, "attested": True, "consent": "Collected with consent on the order form."})
    assert r.status_code == 200, r.text; body = r.json()
    assert body["matched"] == "0–50" and "userIds" not in body                    # only the 2 opted-in adults → band "0–50", never a number
    with SessionLocal() as db:
        assert set((db.get(M.KV, ("rji", f"audience:{pid}")).value or {}).get("userIds")) == {"mok0", "mok1"}

def test_serve_only_to_members_cap_duplicate_and_expiry(client, admin, monkeypatch, on):
    monkeypatch.setattr(rji_match, "MIN_FLOOR", 2)
    pid = _live_promo(client, admin); nums = _people(2, "msv", "9177100")
    assert client.post(f"/admin/rji/audience/{pid}", headers=admin, json={"numbers": nums, "attested": True, "consent": "Consent kept on the order form here."}).status_code == 200
    assert client.post(f"/admin/rji/audience/{pid}", headers=admin, json={"numbers": nums, "attested": True, "consent": "Consent kept on the order form here."}).status_code == 409  # near-duplicate
    from app.promotions import candidates
    with SessionLocal() as db:
        inn = [p.id for p in candidates(db, db.get(M.User, "msv0"), "card", "", "", surface="home")]
        out = [p.id for p in candidates(db, db.get(M.User, "usr_riya"), "card", "", "", surface="home")]
    assert pid in inn and pid not in out
    with SessionLocal() as db:                                            # expire it → promotion falls back to its own targeting
        row = db.get(M.KV, ("rji", f"audience:{pid}")); row.value = {**row.value, "expiresAt": M.now_ms() - 1}; db.merge(row); db.commit()
    with SessionLocal() as db:
        assert pid in [p.id for p in candidates(db, db.get(M.User, "usr_riya"), "card", "", "", surface="home")]
    assert client.delete(f"/admin/rji/audience/{pid}", headers=admin).status_code == 200

def test_daily_cap(client, admin, monkeypatch, on):
    monkeypatch.setattr(rji_match, "MIN_FLOOR", 2); monkeypatch.setattr(rji_match, "OVERLAP", 1.1)   # don't let the duplicate rule mask the cap
    made = 0
    for j in range(rji_match.DAILY_CAP + 1):
        pid = _live_promo(client, admin); nums = _people(2, f"mdc{j}", f"9166{j}00")
        r = client.post(f"/admin/rji/audience/{pid}", headers=admin, json={"numbers": nums, "attested": True, "consent": "Consent kept on the order form here."})
        if r.status_code == 200: made += 1
        else: assert r.status_code == 429
    assert made == rji_match.DAILY_CAP


def test_attestation_required(client, admin, on):
    pid = _live_promo(client, admin)
    r = client.post(f"/admin/rji/audience/{pid}", headers=admin, json={"numbers": ["919900000001"], "consent": "basis kept on the form"})
    assert r.status_code == 422 and "DPDP" in r.json()["detail"]                       # no attestation -> refused
    g = client.get(f"/admin/rji/audience/{pid}", headers=admin).json()
    assert "DPDP" in g["dpdpNote"] and g["has"] is False                                # the note is shown on the upload screen


def test_refused_attempts_count_against_cap(client, admin, on):
    """A floor-refusal must not be a free probe: 3 refused attempts, the 4th is capped (vibeloop5 MED)."""
    pid = _live_promo(client, admin)
    for i in range(3):
        r = client.post(f"/admin/rji/audience/{pid}", headers=admin, json={"numbers": [f"9198{i:07d}"], "attested": True, "consent": "basis kept on the order form"})
        assert r.status_code == 422, (i, r.json())            # fewer than the floor
    r = client.post(f"/admin/rji/audience/{pid}", headers=admin, json={"numbers": ["919800000099"], "attested": True, "consent": "basis kept on the order form"})
    assert r.status_code == 429                               # the refusals counted; no more probes today
