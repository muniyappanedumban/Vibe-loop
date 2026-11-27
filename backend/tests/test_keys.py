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
