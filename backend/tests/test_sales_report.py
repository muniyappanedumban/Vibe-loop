"""Audit C-72: sold by item and by state; collected is not kept; few buyers are folded; test and demo orders don't count."""
from app import ledger as L, models as M, models_recon as R
from app.db import SessionLocal


def test_sales(client, admin, riya, monkeypatch):
    from app import sales_report as S
    now = M.now_ms()
    with SessionLocal() as db:
        o = lambda i, u, **k: db.add(M.Order(**{"id": i, "user_id": u, "kind": "tip", "ref_id": "x", "amount": 10500, "provider": "razorpay", "status": "paid", "test_mode": False, "paid_at": now, **k}))
        us = db.query(M.User).limit(14).all()
        for u in us: u.state = "TN"
        db.get(M.User, "usr_riya").state = "KL"
        tn = [u.id for u in us if u.id != "usr_riya"][:11]
        for i, u in enumerate(tn): o(f"s_{i}", u)
        o("s_kl", "usr_riya"); o("s_test", "u4", test_mode=True); o("s_demo", "u4", note="demo order"); o("s_old", "u4", paid_at=now - 400 * 86_400_000); o("s_open", "u4", status="created", paid_at=None); o("s_back", tn[0], status="refunded")
        db.flush(); db.add(R.Refund(order_id="s_back", amount=10500, status="processed", requested_by="x"))
        L._add(db, account="platform", creator_id=None, kind="tip", gross=10500, commission=500, net=500, status="booked", idem="t:s_0", order_id="s_0"); db.commit()
    assert client.get("/admin/finance/sales", headers=riya).status_code == 403
    r = client.get("/admin/finance/sales", headers=admin).json(); t = r["byKind"][0]
    assert (t["kind"], t["orders"], t["collected"], t["refunded"], t["kept"]) == ("tip", 13, 13 * 10500, 10500, 500)
    by = lambda: {x["state"]: x["orders"] for x in client.get("/admin/finance/sales", headers=admin).json()["byState"]}
    assert by() == {"Other": 13}                                   # one buyer in KL: TN joins them, or TN's number would give theirs away
    with SessionLocal() as db:
        for i in tn[-3:]: db.get(M.User, i).state = "KA"
        db.commit()
    monkeypatch.setattr(S, "FEW", 2); assert by() == {"TN": 9, "Other": 4}      # KL 1 + KA 3
    monkeypatch.setattr(S, "FEW", 1); assert by() == {"TN": 9, "KA": 3, "KL": 1}
    assert client.get("/admin/finance/sales?includeTest=true", headers=admin).json()["byKind"][0]["orders"] == 14


def test_order_stage(client, admin):
    """Audit C-66: an open dispute and a part refund show on the order."""
    with SessionLocal() as db:
        for i in ("g_paid", "g_part", "g_disp", "g_won"): db.add(M.Order(id=i, user_id="usr_riya", kind="tip", ref_id="x", amount=1000, provider="razorpay", status="paid", paid_at=M.now_ms()))
        db.flush(); db.add(R.Refund(order_id="g_part", amount=300, status="processed", requested_by="x")); db.add(R.Refund(order_id="g_paid", amount=300, status="requested", requested_by="x"))
        for i, st in (("g_disp", "open"), ("g_won", "won")): db.add(M.KV(ns="disputes", key=i, value={"id": i, "orderId": i, "status": st}))
        db.commit()
    got = {i: client.get(f"/admin/money/orders?q={i}", headers=admin).json()["orders"][0]["stage"] for i in ("g_paid", "g_part", "g_disp", "g_won")}
    assert got == {"g_paid": "paid", "g_part": "partly_refunded", "g_disp": "disputed", "g_won": "paid"}
