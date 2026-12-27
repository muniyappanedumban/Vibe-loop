"""RAJI help for Food & Catering and event planners (catering_raji): real rows only, estimates labelled, never a booking or a payment by RAJI."""
import itertools
from sqlalchemy import select
from app import models as M, models_shop as S, catering_raji as CR
from app.config_resolver import BASE
from app.db import SessionLocal
from app.feature_registry import META
N = itertools.count(1)

def _u(db): return db.scalar(select(M.User).where(M.User.id == "usr_riya"))

def _store(db, kind="catering", owner=None, state="open"):
    s = S.ShopStore(name=f"{kind} {next(N)}", kind=kind, owner_id=owner or db.scalar(select(M.User.id).where(M.User.id != "usr_riya").limit(1)), state=state, address="x", pin="636701", town="Dharmapuri", district="Dharmapuri", state_code="TN", hours={}, services=[], order_ways=[], settings={})
    db.add(s); db.flush(); return s

def _booking(db, u, sid, state, price=None):
    b = S.ShopBooking(store_id=sid, user_id=u.id, what="Catering: Wedding lunch", from_at=M.now_ms() + 7 * 86_400_000, people=150, state=state, key=f"cat-{next(N)}", data={"cater": {"event": "wedding", **({"price": price} if price else {})}})
    db.add(b); db.flush(); return b

def test_off_as_shipped_and_quiet_for_other_words(client, riya, monkeypatch):
    assert BASE["features"]["rajiCatering"] is False and META["rajiCatering"][0] == "shop"
    with SessionLocal() as db:
        u = _u(db); assert CR.raji(db, u, "find a caterer for 150 guests") is None      # the part is off: not a word
        monkeypatch.setattr(CR, "_may", lambda db, u: True)
        assert CR.raji(db, u, "buy rice") is None and CR.raji(db, u, "open my bookings") is None      # not about catering

def test_real_rows_estimates_quotes_fees_and_never_a_booking(client, riya, monkeypatch):
    monkeypatch.setattr(CR, "_may", lambda db, u: True)
    with SessionLocal() as db:
        u = _u(db)
        r = CR.raji(db, u, "find a caterer for a wedding"); assert r["rows"][0]["to"] == "CateringHome" and ("No caterer is open" in r["say"] or "open on LoopVib" in r["say"]) and "never book" in r["say"]
        before = CR._open(db, "catering"); s = _store(db); _store(db, "event_plan"); db.commit()
        r = CR.raji(db, u, "i need catering for 150 guests"); assert f"{before + 1} caterer" in r["say"] and "event planner" in r["say"] and r["rows"][0]["params"]["guests"] == 150
        r = CR.raji(db, u, "how much rice and chicken for 150 guests at the wedding feast"); assert r["say"].startswith("An estimate for 150 guests") and "rice: about 22.5 kg" in r["say"] and "chicken: about 27 kg" in r["say"]
        r = CR.raji(db, u, "how many servers for 200 guests buffet catering"); assert "estimate" in r["say"].lower() and r["rows"][0]["to"] == "CateringFind"
        r = CR.raji(db, u, "compare my catering quotes"); assert "no quote to compare" in r["say"]
        _booking(db, u, s.id, "quoteSent", {"total": 5_000_000, "fees": 50_000, "advance": 2_000_000, "balance": 3_000_000}); db.commit()
        r = CR.raji(db, u, "compare my catering quotes"); assert "1 quote to compare" in r["say"] and "₹50000" in r["say"] and r["rows"][0]["to"] == "CateringCompare"
        r = CR.raji(db, u, "what fees and advance do i pay the caterer"); assert "total ₹50000 to the provider" in r["say"] and "LoopVib fee ₹500" in r["say"] and "advance ₹20000" in r["say"] and r["rows"][0]["to"] == "CateringBooking"
        r = CR.raji(db, u, "where is my catering booking"); assert "Wedding lunch" in r["say"] and "you accept or change it" in r["say"]
        r = CR.raji(db, u, "how do i register as a caterer"); assert r["rows"][0]["to"] == "CateringSetup" and "our people look at it" in r["say"]
        assert not any(w in r["say"].lower() for w in ("model", " ai ", "gpt"))
