"""The last item can't be sold twice: an opened payment keeps its item for half an hour, under the product's lock."""
import threading
import pytest
from app import models as M, routes_store as S
from app.db import SessionLocal
from app.providers import razorpay
from app.routes_money import mark_paid
from tests.conftest import login
H = 3_600_000

@pytest.fixture(autouse=True)
def fake_provider(monkeypatch): monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})
@pytest.fixture()
def shop(client, admin):
    client.put("/admin/money/settings", json={"money": True, "store": True}, headers=admin)
    client.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "w"}}, headers=admin)
    return lambda stock: product(stock)
def product(stock, price=4900):
    with SessionLocal() as db: p = M.Product(creator_id="u4", title="Zine", price=price, media_url="/media/x.pdf", kind="digital", stock=stock); db.add(p); db.commit(); return p.id
def buyers(c, n=3): return [login(c, f"u{i}@demo.vibeloop.app") for i in (1, 2, 3)][:n]
def buy(c, h, pid): return c.post("/store/orders", json={"productId": pid}, headers=h)
def set_order(oid, **kw):
    with SessionLocal() as db:
        o = db.get(M.Order, oid)
        for k, v in kw.items(): setattr(o, k, v)
        db.commit()
def stock(pid):
    with SessionLocal() as db: return db.get(M.Product, pid).stock
def pay(oid):
    with SessionLocal() as db: mark_paid(db, oid, "razorpay"); db.commit()
def told(oid):
    with SessionLocal() as db: return db.query(M.Audit).filter(M.Audit.action == "order.unknown_alert", M.Audit.detail.startswith(oid), M.Audit.detail.contains("sold out")).count()
def count(pid):
    with SessionLocal() as db: return db.query(M.Order).filter_by(kind="product", ref_id=pid).count()

@pytest.mark.parametrize("n,codes", [(1, [200, 409, 409]), (2, [200, 200, 409]), (3, [200, 200, 200]), (None, [200, 200, 200]), (0, [409, 409, 409])])
def test_one_after_another(client, shop, n, codes):
    p = shop(n); assert [buy(client, h, p).status_code for h in buyers(client)] == codes and count(p) == codes.count(200)   # a refused buyer leaves no order behind
@pytest.mark.parametrize("n,sold", [(1, 1), (2, 2), (None, 3)])
def test_at_once(client, shop, n, sold):
    p, hs = shop(n), buyers(client); b, out = threading.Barrier(3), []
    def go(h): b.wait(10); out.append(buy(client, h, p).status_code)
    ts = [threading.Thread(target=go, args=(h,)) for h in hs]; [t.start() for t in ts]; [t.join(30) for t in ts]
    assert sorted(out) == [200] * sold + [409] * (3 - sold) and count(p) == sold
def test_a_payment_and_a_new_order_at_once(client, shop):
    p = shop(1); a, b, _ = buyers(client); oid = buy(client, a, p).json()["orderId"]; bar, out = threading.Barrier(2), []
    def go(f): bar.wait(10); out.append(f())
    ts = [threading.Thread(target=go, args=(f,)) for f in (lambda: pay(oid), lambda: buy(client, b, p).status_code)]; [t.start() for t in ts]; [t.join(30) for t in ts]
    assert sorted(out, key=str) == [409, None] and stock(p) == 0 and count(p) == 1
@pytest.mark.parametrize("status,age,kept", [("created", 0, True), ("created", H, False), ("creating", H, True), ("unknown", H, True), ("unknown", 25 * H, False), ("failed", 0, False), ("expired", 0, False), ("voided", 0, False)])
def test_what_keeps_an_item(client, shop, status, age, kept):
    p = shop(1); a, b, _ = buyers(client); oid = buy(client, a, p).json()["orderId"]; set_order(oid, status=status, at=M.now_ms() - age)
    assert buy(client, b, p).status_code == (409 if kept else 200)
def test_your_own_opened_page_never_stops_you(client, shop): p = shop(1); a = buyers(client)[0]; assert [buy(client, a, p).status_code for _ in range(2)] == [200, 200]
def test_one_person_with_two_pages_takes_one_item(client, shop): p = shop(2); a, b, _ = buyers(client); buy(client, a, p); buy(client, a, p); assert buy(client, b, p).status_code == 200
def test_another_item_isnt_touched(client, shop): p, q = shop(1), shop(1); a, b, _ = buyers(client); assert buy(client, a, p).status_code == 200 and buy(client, b, q).status_code == 200
@pytest.mark.parametrize("n,after,t", [(1, 0, 0), (2, 1, 0), (0, 0, 1), (None, None, 0)])
def test_paid(client, shop, n, after, t):
    """Paid late, after the item went to somebody else: the money is booked and a person decides. Nothing is refunded by itself."""
    p = shop(5); oid = buy(client, buyers(client)[0], p).json()["orderId"]
    with SessionLocal() as db: db.get(M.Product, p).stock = n; db.commit()
    pay(oid); pay(oid); assert stock(p) == after and told(oid) == t
    with SessionLocal() as db: assert db.get(M.Order, oid).status == "paid"
def test_a_paused_product_meanwhile(client, shop):
    p = shop(1)
    with SessionLocal() as db:
        u = db.get(M.User, "u1"); db.get(M.Product, p).active = False; db.flush()
        with pytest.raises(Exception) as e: S.keep_one(db, u, p)
        assert e.value.status_code == 404
