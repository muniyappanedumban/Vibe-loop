"""All Keys inventory: every plug + server secret + build key, no values ever returned, staff-only."""
from app import routes_integrations as RI


def test_inventory_lists_every_plug_and_never_leaks(client, admin, riya):
    assert client.get("/admin/keys", headers=riya).status_code == 403
    client.put("/admin/integrations", headers=admin, json={"razorpay": {"keyId": "rzp_test_abc", "keySecret": "very-secret-value-9876"},
                                                            "msg91": {"authKey": "msg91-secret-key-1234", "emailTemplateId": "t1", "emailSender": "a@b.in"}})
    d = client.get("/admin/keys", headers=admin).json()
    ids = {x["id"] for x in d["items"]}
    assert set(RI.SPEC) <= ids and {"JWT_SECRET", "MASTER_KEY", "android-keystore"} <= ids
    assert "very-secret-value-9876" not in str(d) and "msg91-secret-key-1234" not in str(d)
    rz = next(x for x in d["items"] if x["id"] == "razorpay")
    assert rz["configured"] and rz["controlledIn"] == "admin" and rz["secrets"]["keySecret"].startswith("••••") and any("Test mode" in g for g in rz["gaps"])
    m = next(x for x in d["items"] if x["id"] == "msg91")
    assert any("SMS template" in g for g in m["gaps"])                       # the owner's file has no SMS template yet
    srv = next(x for x in d["items"] if x["id"] == "JWT_SECRET"); assert srv["controlledIn"] == "server" and set(srv) >= {"configured"} and "value" not in srv
    assert d["summary"]["total"] == len(d["items"]) and d["sections"][0] == "payments"


def test_last_day_and_who_looks_after_it(client, admin, riya):
    import datetime as dt
    from app import erase_extra, models as M
    from app.db import SessionLocal
    from tests.test_admin_roles import as_role
    one = lambda k: next(x for x in client.get("/admin/keys", headers=admin).json()["items"] if x["id"] == k)      # noqa: E731
    put = lambda k, h=admin, **b: client.put(f"/admin/keys/{k}/care", headers=h, json={"reason": "yearly check", **b})      # noqa: E731
    me = client.get("/me", headers=admin).json()["handle"]; today = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).date(); day = lambda n: (today + dt.timedelta(days=n)).isoformat()      # noqa: E731
    assert put("razorpay", riya, lastDay=day(5)).status_code == 403 and put("razorpay", as_role(client, "support"), lastDay=day(5)).status_code == 403
    assert put("nope").status_code == 404 and put("razorpay", person="riya").status_code == 400 and one("razorpay")["lastDay"] is None
    for n, word in ((5, "Ends in 5 days"), (1, "Ends in 1 day"), (0, "Ends today"), (-1, "Its last day has passed")):
        assert put("razorpay", lastDay=day(n), person="@" + me).status_code == 200; x = one("razorpay"); assert x["lastDay"] == day(n) and x["person"]["handle"] == me and word in x["gaps"]
    put("razorpay", lastDay=day(31)); x = one("razorpay"); assert x["person"] is None and not any("End" in g or "last day" in g for g in x["gaps"])
    put("JWT_SECRET", person=me); put("razorpay")
    with SessionLocal() as db: assert not db.get(M.KV, ("keylastday", "razorpay")) and db.get(M.KV, ("keyperson", "JWT_SECRET")) and erase_extra.BY_OWNER["keyperson"] == "by"
