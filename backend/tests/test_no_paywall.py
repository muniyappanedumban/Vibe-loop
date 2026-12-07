"""L1469: privacy, safety and account recovery are never behind a plan. A plan layer may not switch them off, the owner neither."""


def put(client, h, layer, body): return client.put(f"/admin/config/{layer}", headers=h, json=body)


def test_a_plan_layer_cannot_take_safety_or_privacy(client, admin):
    for k in ("speakUp", "safetyNumbers"):      # a protected switch, an essential one
        r = put(client, admin, "plan:free", {"features": {k: False}})
        assert r.status_code == 403 and r.json()["detail"]["code"] == "no_paywall", r.text
    r = put(client, admin, "plan:free", {"safety": {"appeals": False}})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "no_paywall", r.text


def test_ordinary_plan_rules_still_work(client, admin):
    assert put(client, admin, "plan:free", {"features": {"polls": False}}).status_code == 200      # an ordinary feature may be per plan
    assert put(client, admin, "plan:pro", {"features": {"speakUp": True}}).status_code == 200      # turning a protection ON for a plan only adds
