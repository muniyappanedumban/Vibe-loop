"""Papers of the shop: the admin adds one for everyone, a place or one store; GST stays optional; a "not right" always has a reason; only staff who may open papers see the desk."""
import datetime as dt
import pytest
from sqlalchemy import delete
from app import models as M, models_shop as S, shop_paper_rules as R
from app.config_resolver import BASE
from app.db import SessionLocal
from app.trust_models import TrustDoc
from tests.test_v6 import u  # noqa: F401
WHY = "checked for the test"; ASK, ONE = "/admin/shop/desks/ask-papers", "/admin/shop/desks/papers"
NEW = {"paper": "new", "name": "Kitchen photo", "side": "store", "who": "everyone", "which": None, "level": "needed", "photo": True, "number": False, "ends": False, "again": None, "by": "person", "why": "We look at how clean it is"}

@pytest.fixture(autouse=True)
def clean(client):
    def wipe():
        with SessionLocal() as db:
            db.execute(delete(S.ShopStore).where(S.ShopStore.id == "t_pap")); db.execute(delete(M.KV).where((M.KV.ns == R.ONE) | ((M.KV.ns == R.NS) & (M.KV.key == R.KEY)))); db.execute(delete(TrustDoc).where(TrustDoc.user_id == "usr_riya")); db.commit()
    wipe()
    with SessionLocal() as db: db.add(S.ShopStore(id="t_pap", owner_id="usr_riya", name="Paper store", kind="food", state="open", state_code="TN", district="TN:dharmapuri")); db.commit()
    yield; wipe()

def post(client, h, desk, rid, action, **v): return client.post(f"{desk}/{rid}", headers=h, json={"action": action, "reason": WHY, "values": v})
def asked(side="store"):
    with SessionLocal() as db: return {p["name"]: p["level"] for p in R.asked(db, side, db.get(S.ShopStore, "t_pap") if side == "store" else None)}

def test_a_new_paper_for_everyone_and_not_for_one_store(client, admin):
    for bad in ({"name": ""}, {"name": "Full Aadhaar card"}, {"why": " "}, {"photo": False}, {"again": 2}, {"side": "x"}, {"who": "place", "which": "ZZ"}, {"paper": "gstin"}, {"more": 1}): assert post(client, admin, ASK, "new", "add", **{**NEW, **bad}).status_code == 422, bad
    assert post(client, admin, ASK, "new", "add", **NEW).status_code == 200 and asked() == {}      # it starts off
    i = next(r["id"] for r in client.get(ASK, headers=admin).json()["rows"] if r["id"] != "new"); assert post(client, admin, ASK, i, "on").status_code == 200 and asked() == {"Kitchen photo": "needed"} and asked("driver") == {}
    with SessionLocal() as db: code = R._rules(db)[i]["paper"]; assert code.startswith("own-") and len(code) <= 24 and R.known(db, code) and not R.known(db, "own-x")
    assert post(client, admin, ASK, "new", "add", **NEW).status_code == 409
    assert post(client, admin, ASK, "new", "add", **{**NEW, "paper": code, "who": "store", "which": "t_pap", "level": "no"}).status_code == 200; j = next(r["id"] for r in client.get(ASK, headers=admin).json()["rows"] if r["id"] not in ("new", i))
    assert post(client, admin, ASK, j, "on").status_code == 200 and asked() == {} and post(client, admin, ASK, j, "remove").status_code == 200 and asked() == {"Kitchen photo": "needed"}

def test_one_more_paper_and_a_no_with_a_reason(client, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "shop", True); day = (dt.date.today() + dt.timedelta(days=9)).isoformat(); more = {"paper": "pan", "name": None, "why": "The bank asks for it", "until": day}
    assert post(client, admin, ONE, "t_pap", "more", **{**more, "until": "2020-01-01"}).status_code == 422 and post(client, admin, ONE, "t_pap", "more", **more).status_code == 200 and asked() == {"PAN": "needed"}
    with SessionLocal() as db: db.add_all([TrustDoc(id="td_papertest1", user_id="usr_riya", kind="pan", last4="234F"), TrustDoc(id="td_papertest2", user_id="usr_riya", kind="passport", last4="9999")]); db.commit()
    d = client.get(f"{ONE}/t_pap", headers=admin).json(); assert ["PAN", "Needed", "To check"] == d["table"]["rows"][[r[0] for r in d["table"]["rows"]].index("PAN")][:3] and "Passport" not in str(d["table"])      # only what the shop asks for
    no = next(a["key"] for a in d["actions"] if a["key"].startswith("no:")); assert post(client, admin, ONE, "t_pap", no).status_code == 422 and post(client, admin, ONE, "t_pap", no, why="    ").status_code == 422
    assert post(client, admin, ONE, "t_pap", no, ready="0").status_code == 200
    with SessionLocal() as db: x = db.get(TrustDoc, "td_papertest1"); assert (x.status, x.reason) == ("reupload", R.WHY[0])
    yes = next(a["key"] for a in client.get(f"{ONE}/t_pap", headers=admin).json()["actions"] if a["key"].startswith("yes:")); assert post(client, admin, ONE, "t_pap", yes).status_code == 200
    with SessionLocal() as db: assert db.get(TrustDoc, "td_papertest1").status == "accepted"
    assert post(client, admin, ONE, "t_pap", "less", paper="pan").status_code == 200 and asked() == {}
    assert "t_pap" in [r["id"] for r in client.get(f"{ONE}?tab=all", headers=admin).json()["rows"]]
    assert {"t_pap", "u:usr_riya"} <= {r["id"] for r in client.get(f"{ONE}?tab=all&q=@Riya.makes", headers=admin).json()["rows"]}      # the exact @name of a person finds the person and the store

def test_only_staff_who_may_open_papers(client, admin, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "shop", True); assert client.get(f"{ONE}/t_pap", headers=riya).status_code == 403
    assert "papers" in {d["key"] for d in client.get("/admin/shop", headers=admin).json()["desks"]}
    monkeypatch.setattr(R.SA, "_may", lambda db, a, area, write=False: area != "trust_docs")
    assert "papers" not in {d["key"] for d in client.get("/admin/shop", headers=admin).json()["desks"]}      # no desk in the list that would only say no
    assert client.get(ONE, headers=admin).status_code == 403 and client.get(f"{ONE}/t_pap", headers=admin).status_code == 403 and post(client, admin, ONE, "t_pap", "more").status_code == 403
