"""My bills (own_bills.py). Rows of this database only: no other app's server is asked."""
import datetime as dt
from sqlalchemy import select
from app import models as M, models_shop as S, own_bills as OB
from app.config_resolver import BASE
from app.crypto_store import encrypt
from app.db import SessionLocal
from app.kvutil import kv_put
from app.models_onetap import OneTapOrder as O
from tests.test_shop_orders import shop as real  # noqa: F401

AT = int(dt.datetime(2031, 3, 1, 0, 30, tzinfo=OB.IST).timestamp() * 1000)      # half past midnight in India: already March

def turn(mp, *off):
    for k in ("ownBills", *OB.PARTS.values()): mp.setitem(BASE["features"], k, k not in off)

def put(uid, app="food", state="delivered", total=31000, cur="INR", at=AT, text="Hotel Annapoorna"):
    with SessionLocal() as db:
        o = O(user_id=uid, app=app, client_key=f"k{at}{app}{state}{total}", asked_hash="x", state=state, total_minor=total, currency=cur, text_enc=encrypt(text), at=at); db.add(o); db.commit(); return o.id

def bill(x, total=10000, back=0):
    """A delivered part of a shop order with its papers, as shop_pay writes them."""
    from tests.test_shop_orders import buy, ok, put as cart
    ok(cart(x, x.rice, 2)); o = buy(x); pid = o["parts"][0]["id"]
    with SessionLocal() as db:
        p = db.get(S.ShopOrderPart, pid); p.state = "delivered"; p.state_at = AT + 5
        kv_put(db, "shop_bill", pid, {"papers": [{"kind": "bill", "total": total, "at": AT, "test": False}, *([{"kind": "credit", "total": back, "at": AT, "test": False}] if back else [])]}); db.commit()
    return pid, o["id"]

def test_off_is_not_there(client, riya):
    assert BASE["features"]["ownBills"] is False and client.get("/me/all-bills?month=2031-03", headers=riya).status_code == 404
    assert client.put("/me/all-bills/office", headers=riya, json={"on": True, "ids": ["food:x"]}).status_code == 404 and client.post("/me/all-bills/food/x/share", headers=riya, json={"convId": "c"}).status_code == 404

def test_one_list_files_and_the_office(real, monkeypatch):
    turn(monkeypatch); x = real; c = x.c; uid = c.get("/me", headers=x.buyer).json()["id"]
    food = put(uid); ride = put(uid, "ride", "done", None, None, AT + 1, "Auto"); put(uid, state="cancelled"); put(uid, state="placed"); put(uid, total=777, at=AT - 3_600_000); pid, oid = bill(x, 10000, 2500)
    d = c.get("/me/all-bills?month=2031-03", headers=x.buyer).json()
    assert d["total"] == 38500 and [(i["id"], i["amount"]) for i in d["items"]] == [(pid, 7500), (ride, None), (food, 31000)] and d["items"][0]["open"] == {"screen": "ShopBill", "id": oid}
    assert {s["id"]: (s["total"], s["count"]) for s in d["sources"]} == {"food": (31000, 1), "ride": (0, 1), "shop": (7500, 1)}
    one = c.get("/me/all-bills?month=2031-03&source=shop", headers=x.buyer).json(); assert len(one["items"]) == 1 and one["total"] == 38500
    assert c.get("/me/all-bills?month=2031-03", headers=x.other).json()["items"] == [] and c.get("/me/all-bills?month=2031-13", headers=x.buyer).status_code == 422
    f = lambda **q: c.get("/me/all-bills/file", headers=x.buyer, params={"month": "2031-03", **q})      # noqa: E731
    assert f().content[:4] == b"%PDF" and f(format="xlsx").content[:2] == b"PK" and f(office=True).status_code == 404
    put_ = lambda h, on, *ids: c.put("/me/all-bills/office", headers=h, json={"on": on, "ids": list(ids)})      # noqa: E731
    assert put_(x.other, True, f"food:{food}").status_code == 404 and put_(x.buyer, True, f"food:{food}", "ride:nope").status_code == 404 and put_(x.buyer, True, f"food:{food}", f"ride:{ride}").status_code == 200
    seen = {}; monkeypatch.setattr("app.invoice_pdf.render_table", lambda t: seen.update(t) or b"%PDF"); assert f(office=True).status_code == 200
    assert [r[2] for r in seen["rows"]] == ["Hotel Annapoorna", "Auto"] and seen["total"][-1] == "310.00" and seen["rows"][1][-1] == "" and OB.NOTE in seen["below"] and len(seen["below"]) == 2
    put_(x.buyer, False, f"food:{food}"); assert [i["id"] for i in c.get("/me/all-bills?month=2031-03", headers=x.buyer).json()["items"] if i["office"]] == [ride]

def test_a_cost_goes_on_the_chats_tab_once(real, monkeypatch):
    turn(monkeypatch); x = real; c = x.c; uid, other = (c.get("/me", headers=h).json()["id"] for h in (x.buyer, x.other)); bid = put(uid, total=1001, at=AT + 9)
    with SessionLocal() as db: cv = M.Conv(members=[uid, other], group=False); db.add(cv); db.commit(); cid = cv.id
    go = lambda h=x.buyer, **b: c.post(f"/me/all-bills/food/{bid}/share", headers=h, json={"convId": cid, **b})      # noqa: E731
    assert go(x.other).status_code == 404 and go(members=[other, "u_no"]).status_code == 400 and c.get("/me/all-bills?month=2031-03", headers=x.buyer).json()["items"][0]["shared"] is None
    r = go(); assert r.status_code == 200, r.text
    assert go().status_code == 409 and c.get("/me/all-bills?month=2031-03", headers=x.buyer).json()["items"][0]["shared"] == cid
    with SessionLocal() as db: t = db.scalars(select(M.Tab).where(M.Tab.conv_id == cid)).all(); assert len(t) == 1 and t[0].amount == 1001 and sum(t[0].split.values()) == 1001 and t[0].paid_by == uid

def test_each_part_has_its_own_switch(client, riya, monkeypatch):
    calls = {"ownBillsFiles": ("get", "/me/all-bills/file?month=2031-03", None), "ownBillsOffice": ("put", "/me/all-bills/office", {"on": True, "ids": ["food:x"]}), "ownBillsShare": ("post", "/me/all-bills/food/x/share", {"convId": "c"})}
    for k, (m, p, b) in calls.items():
        turn(monkeypatch, k); r = client.request(m, p, headers=riya, json=b); assert r.status_code == 404 and r.json()["detail"] == "Not available", k
        c = client.get("/me/all-bills?month=2031-03", headers=riya).json()["can"]; assert [OB.PARTS[n] for n, v in c.items() if not v] == [k]
