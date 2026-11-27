# Business intelligence overview: acquisition, engagement, creators, monetisation, funnel.
from app import models as M, activity as A
from app.db import SessionLocal
from tests.test_admin_roles import as_role

def test_bi_overview(client, admin, riya):
    db = SessionLocal(); t = M.now_ms()
    db.add(M.User(id="bi_new1", email="bi1@x.app", handle="@bi.one", name="Bi One", role="fan", password_hash="!x", created_at=t - 2 * 86_400_000, profile={"country": "IN"}))
    db.add(M.User(id="bi_new2", email="bi2@x.app", handle="@bi.two", name="Bi Two", role="fan", password_hash="!x", created_at=t, profile={"country": "US"}))
    db.flush()
    db.add_all([A.ActiveDay(user_id="bi_new1", day=A.day_add(A.today(), -2)), A.ActiveDay(user_id="bi_new1", day=A.today())])
    db.add(M.Order(id="ord_bi1", user_id="bi_new1", kind="tip", ref_id="usr_riya", creator_id="usr_riya", amount=5000, provider="razorpay", status="paid", fee=400, test_mode=False, paid_at=t))
    db.add(M.Order(id="ord_bi2", user_id="bi_new2", kind="tip", ref_id="usr_riya", creator_id="usr_riya", amount=9999, provider="razorpay", status="paid", test_mode=True, paid_at=t))
    db.commit(); db.close()
    client.post("/posts", headers=riya, json={"kind": "thought", "text": "bi"})
    d = client.get("/admin/bi/overview?days=30", headers=admin).json()
    assert d["acquisition"]["newUsers"] >= 2 and any(c["country"] == "IN" for c in d["acquisition"]["byCountry"])
    assert d["monetisation"]["payingUsers"] == 1 and d["monetisation"]["gross"] == 5000 and d["monetisation"]["arppu"] == 5000   # test-mode order ignored
    f = {s["step"]: s["users"] for s in d["funnel"]}; assert f["returned"] >= 1 and f["paid"] == 1
    assert d["creators"]["active"] >= 1 and len(d["acquisition"]["perDay"]) == 30

def test_bi_needs_analytics(client):
    assert client.get("/admin/bi/overview", headers=as_role(client, "support")).status_code == 403
    assert client.get("/admin/bi/overview", headers=as_role(client, "analyst")).status_code == 200


def test_bi_verified_accounts_kpi(client, admin, riya):
    from app import models as M
    from app.db import SessionLocal
    before = client.get("/admin/bi/overview", headers=admin).json()["verified"]
    with SessionLocal() as db:
        uid = db.query(M.User).filter_by(handle="@riya.makes").one().id
        db.add(M.KV(ns="pro_verify", key=uid, value={"status": "verified"})); db.commit()
    after = client.get("/admin/bi/overview", headers=admin).json()["verified"]
    assert after["professionals"] == before["professionals"] + 1 and after["emailVerified"] >= 1 and "organisations" in after
