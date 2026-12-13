"""R193 part 4: finance's invoice register (/admin/finance/invoices). OFF: 404; finance only; wallet deposits are receipts, never invoices."""
from app.config_resolver import BASE
from tests.test_r67_my_invoices import order


def test_register(client, admin, riya, monkeypatch):
    import time
    o, dep = order("usr_riya"), order("usr_riya", kind="ad_topup")
    m = time.strftime("%Y-%m")
    assert client.get(f"/admin/finance/invoices?from={m}&to={m}", headers=admin).status_code == 404
    monkeypatch.setitem(BASE["features"], "invoiceRegister", True); from app.cache import cache; cache.clear()
    r = client.get(f"/admin/finance/invoices?from={m}&to={m}", headers=admin).json()
    by = {x["ref"]: x for x in r["items"]}
    assert by[o]["document"] == "Receipt" and by[dep]["document"] == "Wallet deposit receipt"
    c = client.get(f"/admin/finance/invoices?from={m}&to={m}&format=csv", headers=admin)
    assert c.status_code == 200 and c.text.startswith("date,category") and dep in c.text
    assert client.get(f"/admin/finance/invoices?from={m}&to={m}", headers=riya).status_code in (401, 403)


def test_receipt_notice(client, riya, monkeypatch):
    from sqlalchemy import select, func
    from app.db import SessionLocal
    from app import models as M
    from app.routes_money import mark_paid
    def pay():
        with SessionLocal() as db:
            o = M.Order(id=M.nid("ord"), user_id="usr_riya", kind="tip", ref_id="x", creator_id="u4", amount=5000, provider="razorpay", status="created", test_mode=False)
            db.add(o); db.commit(); mark_paid(db, o.id, "razorpay"); mark_paid(db, o.id, "razorpay"); db.commit()
    n = lambda: SessionLocal().scalar(select(func.count()).select_from(M.Notice).where(M.Notice.user_id == "usr_riya", M.Notice.title == "Your receipt is ready"))
    pay(); assert n() == 0                                                   # OFF
    monkeypatch.setitem(BASE["features"], "invoiceNotice", True); from app.cache import cache; cache.clear()
    pay(); assert n() == 1                                                   # once, even when the webhook comes twice
