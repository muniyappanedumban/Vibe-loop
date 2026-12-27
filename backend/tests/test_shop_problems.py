"""All problems in one list (problemDesk): each kind, who has it, notes only staff read, rights and places, closing, pages without doubles."""
import pytest
from sqlalchemy import delete
from app import models as M, models_lift as L, models_shop as S, shop_admin as SA, shop_problems as X
from app.config_resolver import BASE
from app.db import SessionLocal

D = "/admin/shop/desks/problems"; R = "checked for the test"
@pytest.fixture
def five(client, riya, monkeypatch):
    """One open problem of every kind."""
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("shop", X.PART): monkeypatch.setitem(BASE["features"], k, True)
    me = client.get("/me", headers=riya).json()["id"]; now = M.now_ms()
    with SessionLocal() as db:
        s = S.ShopStore(owner_id=me, name="Problem corner", state="open", kind="grocery", state_code="TN"); h = S.ShopStore(owner_id=me, name="Problem helper", state="open", kind="home_help", state_code="KL"); db.add_all([s, h]); db.flush()
        o = S.ShopOrder(number="PRB-1", buyer_id="u4", key="prb1", way="loopvib", total=100, costs=[]); db.add(o); db.flush(); p = S.ShopOrderPart(order_id=o.id, store_id=s.id, seller_id=me, service="standard", total=100, quote={}); db.add(p); db.flush()
        b = S.ShopProblem(part_id=p.id, buyer_id="u4", what="wrong", text="Not my rice", media=[], want="money", state="staff", at=now - 5)
        c = S.ShopCase(about="store", about_id=s.id, person_id=me, reason="Late again", proof=[], answer="It rained", state="answered", at=now - 4, answer_by=now + 9_000_000, steps=[{"what": "opened", "kind": "warning", "mistake": "other", "by": "x", "at": now}])
        m = S.ShopCase(about="money", about_id=s.id, person_id=me, reason="Where is the money", proof=[], answer="", state="asked", at=now - 3, steps=[{"what": "opened", "side": "store", "by": me, "at": now}])
        l = L.LiftOrder(number="LFT-1", person_id="u4", key="prb-lift", service="car", state="not_there", km=3000, begin_at=now, end_at=now, from_name="Bus stand", to_name="Temple", state_code="TN", at=now - 2)      # noqa: E741
        v = S.ShopBooking(store_id=h.id, user_id="u4", what="Cleaning", from_at=now, state="missed", data={"home": {}}, key="prb-home", at=now - 1)
        db.add_all([b, c, m, l, v]); db.add(M.KV(ns="disputes", key="dsp_prb", value={"id": "dsp_prb", "provider": "razorpay", "providerRef": "prb", "orderId": None, "amount": 100, "status": "unmatched", "reason": "Not known", "at": now, "history": []})); db.flush()
        ids = {"order": b.id, "case": c.id, "money": m.id, "lift": l.id, "home": v.id, "bank": "dsp_prb"}; keep = (s.id, h.id, o.id, p.id); db.commit()
    yield ids, me
    with SessionLocal() as db:
        db.execute(delete(M.KV).where(M.KV.ns == X.NS)); db.execute(delete(M.KV).where(M.KV.ns == "disputes", M.KV.key == "dsp_prb"))
        for t, i in ((S.ShopProblem, "order"), (S.ShopCase, "case"), (S.ShopCase, "money"), (L.LiftOrder, "lift"), (S.ShopBooking, "home")): db.execute(delete(t).where(t.id == ids[i]))
        db.execute(delete(S.ShopOrderPart).where(S.ShopOrderPart.id == keep[3])); db.execute(delete(S.ShopOrder).where(S.ShopOrder.id == keep[2])); db.execute(delete(S.ShopStore).where(S.ShopStore.id.in_(keep[:2]))); db.commit()

def rows(client, h, **q): r = client.get(D, params=q, headers=h); assert r.status_code == 200, r.text; return r.json()
def act(client, h, rid, action, code=200, **v): r = client.post(f"{D}/{rid}", json={"action": action, "reason": R, "values": v}, headers=h); assert r.status_code == code, r.text; return r.json()
def one(client, h, rid): r = client.get(f"{D}/{rid}", headers=h); assert r.status_code == 200, r.text; return r.json()

def test_one_list_for_all_kinds(client, admin, five):
    ids, _ = five; all_ = [f"{k}:{i}" for k, i in ids.items()]; got = [r["id"] for r in rows(client, admin, limit=100)["rows"]]; assert set(all_) <= set(got)
    mine = [x for x in got if x in all_]; assert mine == [f"{k}:{ids[k]}" for k in ("bank", "home", "lift", "money", "case", "order")]      # the newest first
    seen, after = [], ""
    while True:
        r = rows(client, admin, limit=2, after=after); seen += [x["id"] for x in r["rows"]]; after = r["next"]
        if not after: break
    assert len(seen) == len(set(seen)) and set(all_) <= set(seen)
    for x in all_: o = one(client, admin, x); assert o["link"]["page"] and o["title"]
    assert "Not my rice" in str(one(client, admin, all_[0])) and rows(client, admin, q="PRB-1")["rows"][0]["id"] == f"order:{ids['order']}"
    assert {r["id"] for r in rows(client, admin, state="TN", limit=100)["rows"]} & set(all_) == {f"{k}:{ids[k]}" for k in ("order", "case", "lift")}

def test_who_has_it_notes_and_closing(client, admin, riya, five):
    ids, me = five; aid = client.get("/me", headers=admin).json()["id"]
    for k in ids:
        rid = f"{k}:{ids[k]}"; act(client, admin, rid, "take"); act(client, admin, rid, "take", 409); act(client, admin, rid, "note", text="Called the store"); assert "Called the store" in str(one(client, admin, rid)["facts"]) and rid in [r["id"] for r in rows(client, admin, tab="mine", limit=100)["rows"]]
    with SessionLocal() as db: c = db.get(S.ShopCase, ids["case"]); assert c.agent_id == aid and c.notes[0]["text"] == "Called the store" and db.get(M.KV, (X.NS, f"case:{ids['case']}")) is None      # a case keeps it itself
    assert "Called the store" not in client.get(f"/shop/cases/{ids['case']}", headers=riya).text
    act(client, admin, f"order:{ids['order']}", "close", 409, result="no"); act(client, admin, f"lift:{ids['lift']}", "close", result="Both were called"); assert f"lift:{ids['lift']}" not in [r["id"] for r in rows(client, admin, limit=100)["rows"]] and f"lift:{ids['lift']}" in [r["id"] for r in rows(client, admin, tab="done", limit=100)["rows"]]
    act(client, admin, f"lift:{ids['lift']}", "open"); assert f"lift:{ids['lift']}" in [r["id"] for r in rows(client, admin, limit=100)["rows"]]
    act(client, admin, f"order:{ids['order']}", "give", 422, who="@riya"); act(client, admin, f"order:{ids['order']}", "leave")
    with SessionLocal() as db: X.erase(db, "u4"); db.commit(); assert db.get(M.KV, (X.NS, f"lift:{ids['lift']}")) is None and db.get(M.KV, (X.NS, "bank:dsp_prb"))

def test_rights_places_and_the_own_problem(client, admin, riya, five, monkeypatch):
    ids, me = five; assert client.get(D, headers=riya).status_code == 403
    with SessionLocal() as db:
        a = db.get(M.User, client.get("/me", headers=admin).json()["id"]); see = lambda w: {r["id"].split(":")[0] for r in X._desk(db, a, SA.Ask(w, limit=100))["rows"] if r["id"].split(":", 1)[1] in ids.values()}      # noqa: E731
        assert see(SA.Where(("KL",))) == {"home"} and see(SA.Where(("TN",))) == {"order", "case", "lift"}      # payments: staff for all of India
        monkeypatch.setattr(SA, "_may", lambda db, a, area, write=False: area == "shop_help"); assert not see(SA.Where()) & {"money", "bank"}; assert X._one(db, a, "bank:dsp_prb") is None
        monkeypatch.undo()
    monkeypatch.setitem(BASE["features"], "shop", True); monkeypatch.setitem(BASE["features"], X.PART, True)
    with SessionLocal() as db: db.get(S.ShopCase, ids["case"]).person_id = db.get(S.ShopCase, ids["case"]).person_id; o = X._one(db, db.get(M.User, me), f"case:{ids['case']}"); assert o is None or not o["actions"]
    with SessionLocal() as db:
        c = db.get(S.ShopCase, ids["case"]); c.person_id = client.get("/me", headers=admin).json()["id"]; c.notes = [{"by": "x", "at": 1, "text": "About this colleague"}]; db.commit()
    o = one(client, admin, f"case:{ids['case']}"); assert o["actions"] == [] and "colleague" not in str(o)      # nobody works on their own
    monkeypatch.setitem(BASE["features"], X.PART, False); assert client.get(D, headers=admin).status_code == 404
