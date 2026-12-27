"""Prices and rules: draft, preview, second person, a day, and back (ruleChanges, OFF)."""
import datetime as dt
import pytest
from app import models as M, rule_changes as RC
from app.db import SessionLocal
from tests.test_price_book import second
from tests.test_subs_lifecycle import fake_provider, setup      # noqa: F401
from tests.test_v5 import set_features
pytestmark = pytest.mark.usefixtures("dated")
U, P = "/admin/rule-changes", "plan_backstage.price"

def field(c, h, kind, key): return next(f for k in c.get(U, headers=h).json()["kinds"] if k["kind"] == kind for f in k["fields"] if f["key"] == key)["value"]
def make(c, h, values, kind="plans", **kw): return c.post(U, headers=h, json={"kind": kind, "values": values, "reason": "New prices for 2027", **kw})
def day(n): return (dt.datetime.now(RC.IST).date() + dt.timedelta(days=n)).isoformat()
def newest(r): return r.json()["items"][0]

def test_off(client, admin, riya):
    from app.config_resolver import BASE
    setup(client, admin); assert BASE["features"]["ruleChanges"] is False and make(client, admin, {P: 12000}).status_code == 404 and client.get(U, headers=riya).status_code == 403

def test_draft_ask_yes_and_back(client, admin, riya):
    setup(client, admin); set_features(client, admin, ruleChanges=True); was = field(client, admin, "plans", P)
    for bad in ({P: was}, {P: -1}, {P: "x"}, {P: True}, {"nope.price": 5}): assert make(client, admin, bad).status_code in (404, 422), bad
    assert make(client, admin, {P: 12000}, day=day(0)).status_code == 422
    x = newest(make(client, admin, {P: 12000, "plan_backstage.trialDays": 5})); assert x["state"] == "draft" and {l["key"]: (l["from"], l["to"]) for l in x["lines"]}[P] == (was, 12000) and field(client, admin, "plans", P) == was
    r = client.post(f"{U}/{x['id']}/ask", headers=admin); assert r.status_code == 202 and field(client, admin, "plans", P) == was      # also the owner's own change waits
    assert client.put(f"{U}/{x['id']}", headers=admin, json={"kind": "plans", "values": {P: 1}, "reason": "Quietly another"}).status_code == 409      # not edited while somebody reads it
    assert second(client, r)["state"] == "done" and field(client, admin, "plans", P) == 12000 and field(client, admin, "plans", "plan_backstage.trialDays") == 5
    b = newest(client.post(f"{U}/{x['id']}/back", headers=admin, json={"reason": "It was too much"})); assert b["of"] == x["id"] and b["state"] == "draft"
    second(client, client.post(f"{U}/{b['id']}/ask", headers=admin)); assert field(client, admin, "plans", P) == was

def test_a_day_and_what_changed_meanwhile(client, admin, riya):
    setup(client, admin); set_features(client, admin, ruleChanges=True, rji=True); was = field(client, admin, "raji", "plus.month"); ids = []
    for v in (was + 100, was + 200):
        x = newest(make(client, admin, {"plus.month": v}, "raji", day=day(3))); ids.append(x["id"]); assert second(client, client.post(f"{U}/{x['id']}/ask", headers=admin)) == {"state": "planned", "day": day(3)}
    db = SessionLocal(); assert RC.tick(db) == 0 and field(client, admin, "raji", "plus.month") == was
    for i in ids: r = db.get(M.KV, (RC.NS, i)); r.value = {**r.value, "day": day(0)}
    db.commit(); assert RC.tick(db) == 1 and RC.tick(db) == 0; db.close()      # the second one would write over the first: stopped
    st = {i["id"]: i for i in client.get(U, headers=admin).json()["items"]}; assert sorted(st[i]["state"] for i in ids) == ["done", "stopped"] and "changed by somebody" in next(st[i]["note"] for i in ids if st[i]["state"] == "stopped")

def test_no_by_the_second_person_and_dropping(client, admin, riya):
    from tests.test_admin_roles import as_role
    setup(client, admin); set_features(client, admin, ruleChanges=True, myDay=True); x = newest(make(client, admin, {"plan.month": 9900}, "myday")); r = client.post(f"{U}/{x['id']}/ask", headers=admin)
    client.post(f"/admin/prices/rule-requests/{r.json()['request']['id']}/reject", headers=as_role(client, "finance_approver"), json={"note": "Too dear"})
    x = next(i for i in client.get(U, headers=admin).json()["items"] if i["id"] == x["id"]); assert x["state"] == "draft" and x["note"] == "Too dear"
    assert newest(client.delete(f"{U}/{x['id']}", headers=admin))["state"] == "dropped" and client.post(f"{U}/{x['id']}/ask", headers=admin).status_code == 409

def test_fee(client, admin, riya):
    setup(client, admin); set_features(client, admin, ruleChanges=True); was = field(client, admin, "fees", "feePercent"); x = newest(make(client, admin, {"feePercent": was + 1.5}, "fees"))
    second(client, client.post(f"{U}/{x['id']}/ask", headers=admin)); assert client.get("/admin/money/settings", headers=admin).json()["feePercent"] == was + 1.5
