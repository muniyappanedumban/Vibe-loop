"""Monthly bills of LoopVib itself: typed by staff, beside the spend Connect recorded."""
from app import connect as C

def put(client, h, month, bills, v=0, **k): return client.put(f"/admin/costs/{month}", headers=h, json={"bills": [{"service": s, "amount": a} for s, a in bills], "v": v, **k})

def test_bills_and_budget(client, admin, riya):
    assert client.get("/admin/costs", headers=riya).status_code == put(client, riya, "2026-01", []).status_code == 403
    r = put(client, admin, "2026-01", [("Servers", 500_000), ("SMS", 40_000)], budget=500_000); assert r.status_code == 200, r.text
    assert (r.json()["total"], r.json()["over"], r.json()["v"]) == (540_000, True, 1)
    assert put(client, admin, "2026-01", [("Servers", 1)]).status_code == 409      # started from an older version: nothing is lost
    assert put(client, admin, "2026-01", [("Servers", 400_000)], v=1, budget=500_000).json()["over"] is False
    m = client.get("/admin/costs", headers=admin).json()["months"]; assert [x["total"] for x in m if x["month"] == "2026-01"] == [400_000]

def test_what_is_refused(client, admin):
    assert put(client, admin, "2026-02", [("SMS", 1), (" sms ", 2)]).status_code == put(client, admin, "2099-01", []).status_code == 400
    assert put(client, admin, "2026-13", []).status_code == put(client, admin, "2026-02", [("SMS", -1)]).status_code == 422
    assert not [x for x in client.get("/admin/costs", headers=admin).json()["months"] if x["month"] in ("2026-02", "2099-01")]

def test_recorded_spend_stands_beside_the_bills(client, admin, monkeypatch):
    real = C.usage; name = "sms-test"
    monkeypatch.setattr(C, "all_plugs", lambda db: [name]); monkeypatch.setattr(C, "usage", lambda p: {**real(p), "monthSpendPaise": 1234, "calls": 5})
    m = client.get("/admin/costs", headers=admin).json()["measured"]; assert [(x["service"], x["spend"], x["callsToday"]) for x in m] == [(name, 1234, 5)]


def test_burn_projects_measured_spend_to_the_month_end():
    """L1680: spend so far carried on at the same daily pace; over budget is said before it happens."""
    from app.costs import burn
    out = {"now": "2026-12", "months": [{"month": "2026-12", "budget": 1000}], "measured": [{"service": "ai", "spend": 900}]}
    b = burn(out)
    assert b["spentSoFar"] == 900 and b["projectedMonth"] >= 900 and b["perService"][0]["service"] == "ai"
    assert b["overBudgetSoon"] == (b["projectedMonth"] > 1000)
    assert burn({**out, "months": []})["budget"] is None and burn({**out, "months": []})["overBudgetSoon"] is False
    import datetime as dt
    at = lambda *t: burn(out, dt.datetime(2026, 12, *t))  # noqa: E731
    assert at(16, 12)["projectedMonth"] == 1800 and at(16, 12)["perService"][0]["projected"] == 1800      # half of the 31 days gone: twice as much
    assert at(31, 9)["projectedMonth"] > 900 and at(31, 23, 59)["projectedMonth"] == 900                  # the last day never ends below what is spent
    assert at(1, 0)["projectedMonth"] == 900 * 31                                                       # the first day counts as one whole day
