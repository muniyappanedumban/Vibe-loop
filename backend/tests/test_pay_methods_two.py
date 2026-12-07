"""Payment methods: narrower by one person at once, wider by the owner or two; what can't be read is closed."""
import pytest
from app import models as M, pay_methods as P, makerchecker as MC
from app.db import SessionLocal
from tests.test_admin_roles import as_role

U = "/admin/money/methods"; NARROW = {"card": False, "wallet": False, "minOrder": 5000, "upi": {"collect": False, "maxPerTxn": 1_000_000}}
WIDER = [{"card": True}, {"wallet": True}, {"minOrder": 100}, {"upi": {"collect": True}}, {"upi": {"maxPerTxn": 1_000_001}}]
def row(v):
    with SessionLocal() as db:
        from sqlalchemy import JSON
        db.merge(M.KV(ns="money", key="methods", value=JSON.NULL if v is None else v)); db.commit()
def now():
    with SessionLocal() as db: return P.settings(db)
@pytest.fixture()
def fin(client, admin):
    h = as_role(client, "finance_admin"); r = client.put(U, json=NARROW, headers=h); assert r.status_code == 200, r.text
    return h

def test_narrower_is_one_persons(fin): assert (now()["card"], now()["minOrder"], now()["upi"]["maxPerTxn"], now()["netbanking"]) == (False, 5000, 1_000_000, True)
@pytest.mark.parametrize("b", WIDER)
def test_wider_waits_for_a_second_person(client, fin, b):
    was = now(); r = client.put(U, json=b, headers=fin); assert r.status_code == 202 and now() == was
@pytest.mark.parametrize("b", WIDER)
def test_a_wider_one_hidden_in_a_narrower(client, fin, b):
    was = now(); assert client.put(U, json={**b, "netbanking": False}, headers=fin).status_code == 202 and now() == was
def test_the_second_person_carries_it_out(client, admin, fin):
    i = client.put(U, json={"card": True}, headers=fin).json()["request"]["id"]
    with SessionLocal() as db: assert MC.decide(db, i, db.query(M.User).filter(M.User.role == "owner").first(), True, "looked").status == "executed"
    assert now()["card"] is True and now()["wallet"] is False
def test_not_onto_something_else(client, admin, fin):
    i = client.put(U, json={"card": True}, headers=fin).json()["request"]["id"]; assert client.put(U, json={"netbanking": False}, headers=fin).status_code == 200
    with SessionLocal() as db: assert MC.decide(db, i, db.query(M.User).filter(M.User.role == "owner").first(), True, "looked").status != "executed"
    assert now()["card"] is False
@pytest.mark.parametrize("mc,code", [(False, 200), (True, 202)])
def test_the_owner_alone_unless_maker_checker_is_on(client, admin, fin, mc, code):
    if mc: assert client.put("/admin/approvals/settings", json={"enabled": True}, headers=admin).status_code == 200
    assert client.put(U, json={"card": True}, headers=admin).status_code == code and now()["card"] is (not mc)
    if mc: row({})
@pytest.mark.parametrize("bad", [None, "x", [], 1, {"card": "yes"}, {"minOrder": "1"}, {"minOrder": True}, {"upi": []}, {"upi": {"enabled": 1}}, {"upi": {"maxPerTxn": -1}}, {"other": True}],
                         ids=["null", "text", "list", "number", "card", "min", "bool", "upi", "flow", "limit", "key"])
def test_what_cant_be_read_takes_no_payment(client, admin, riya, bad):
    row(bad); assert not any(P.enabled(now()).values()); assert now()["minOrder"] == P.DEFAULTS["minOrder"] and now()["upi"]["maxPerTxn"] == P.DEFAULTS["upi"]["maxPerTxn"]
    with SessionLocal() as db:
        with pytest.raises(P.HTTPException) as e: P.check_order(db, 5_000_000)
        assert e.value.status_code == 503
        P.public(db); before = db.query(M.Order).count()
    client.put("/admin/money/settings", json={"money": True, "tips": True}, headers=admin)
    assert client.post("/money/tips", json={"to": "u4", "amount": 5000}, headers=riya).status_code in (403, 503)
    with SessionLocal() as db: assert db.query(M.Order).count() == before
    assert client.get(U, headers=admin).json()["unreadable"] is True
    shown = client.get(U, headers=admin).json(); assert client.put(U, json=shown, headers=admin).status_code == 400      # as it is shown nothing is on
    h = as_role(client, "finance_admin"); assert client.put(U, json={**shown, "card": True}, headers=h).status_code == 202 and now().get("unreadable") is True
    r = client.put(U, json={**shown, "card": True}, headers=admin); assert r.status_code == 200, r.text       # from the page, with the flag in it: the owner writes it anew
    n = now(); assert "unreadable" not in n and P.enabled(n) == {"upi": False, "card": True, "netbanking": False, "wallet": False} and (n["minOrder"], n["upi"]["maxPerTxn"]) == (P.DEFAULTS["minOrder"], P.DEFAULTS["upi"]["maxPerTxn"])
def test_no_row_is_the_defaults(): 
    class D: get = staticmethod(lambda *a, **k: None)
    assert P.settings(D()) == P.DEFAULTS
@pytest.mark.parametrize("old,new,more", [({}, {}, []), ({"card": False}, {}, ["card"]), ({}, {"card": False}, []), ({"minOrder": 500}, {"minOrder": 499}, ["minOrder"]), ({"minOrder": 500}, {"minOrder": 501}, [])])
def test_what_counts_as_wider(old, new, more): assert P.wider({**P.DEFAULTS, **old}, {**P.DEFAULTS, **new}) == more
@pytest.mark.parametrize("k", P.FLOWS)
def test_each_upi_flow_counts(k): assert P.wider({**P.DEFAULTS, "upi": {**P.DEFAULTS["upi"], k: False}}, P.DEFAULTS) == [f"upi.{k}"]
