"""Growth 06: tags, tasks, the same person in two forms, one step back (leadMore, OFF)."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_lead_forms import person, setup
pytestmark = pytest.mark.usefixtures("dated")
def ok(r, code=200): assert r.status_code == code, r.text[:300]; return r.json()


def test_more_about_a_lead(client, admin, riya, monkeypatch):
    who = person("lm1"); ids = []
    for _ in range(2):
        f, code = setup(client, admin, riya); ok(client.post(f"/f/{code['web']}", json={"values": {"name": "Asha", "phone": "98765 43210", "guests": "40"}, "consent": True}, headers=who)); ids.append((f["id"], ok(client.get(f"/lead-forms/{f['id']}/responses", headers=riya))[0]["id"]))
    (f1, r1), (f2, r2) = ids; u = f"/lead-forms/{f1}/responses/{r1}"; more = lambda: ok(client.get(f"/lead-forms/{f1}/more", headers=riya))["items"][r1]
    ok(client.get(f"/lead-forms/{f1}/more", headers=riya), 404); monkeypatch.setitem(BASE["features"], "leadMore", True)
    assert ok(client.put(u + "/tags", json={"tags": ["Hot  one", "hot one", "Salem"]}, headers=riya))["tags"] == ["hot one", "Salem"]; ok(client.put(u + "/tags", json={"tags": [str(i) for i in range(11)]}, headers=riya), 409)
    t = ok(client.post(u + "/tasks", json={"text": "Call back", "due": 1000}, headers=riya))["tasks"][0]["id"]; ok(client.post(u + "/tasks", json={"text": "  "}, headers=riya), 422)
    assert [x["late"] for x in ok(client.get("/lead-tasks", headers=riya))["items"] if x["id"] == t] == [True]; ok(client.patch(f"{u}/tasks/{t}", json={"done": True}, headers=riya)); assert not [x for x in ok(client.get("/lead-tasks", headers=riya))["items"] if x["id"] == t]
    for m, p, b in (("get", f"/lead-forms/{f1}/more", None), ("put", u + "/tags", {"tags": []}), ("post", u + "/undo", None), ("post", u + "/same", {"with": r2})): ok(client.request(m, p, json=b, headers=who), 404)      # only the owner
    ok(client.patch(u, json={"status": "contacted"}, headers=riya)); assert more()["undo"]; assert ok(client.post(u + "/undo", headers=riya))["status"] == "new"; ok(client.post(u + "/undo", headers=riya), 409)
    assert [x["id"] for x in more()["same"]] == [r2] and more()["with"] == []; ok(client.post(u + "/same", json={"with": r2}, headers=riya)); assert [x["id"] for x in more()["with"]] == [r2] and more()["same"] == []
    ok(client.delete(u + "/same", headers=riya)); assert more()["with"] == [] and more()["tags"] == ["hot one", "Salem"]
    ok(client.delete(u, headers=riya))
    with SessionLocal() as db: assert db.get(M.KV, ("leadmore", r1)) is None and db.get(M.KV, ("leadmore", r2)) is not None


def test_money_that_went_back_cant_be_undone(client, admin, riya, monkeypatch):
    from app import lead_billing as LB
    monkeypatch.setitem(BASE["features"], "leadMore", True); f, code = setup(client, admin, riya); ok(client.post(f"/f/{code['web']}", json={"values": {"name": "Asha", "phone": "98765 43210", "guests": "40"}, "consent": True}, headers=person("lm2")))
    r = ok(client.get(f"/lead-forms/{f['id']}/responses", headers=riya))[0]["id"]; monkeypatch.setattr(LB, "refund_fee", lambda *a: {"id": "x"}); u = f"/lead-forms/{f['id']}/responses/{r}"
    ok(client.patch(u, json={"status": "invalid"}, headers=riya)); assert "Money" in ok(client.post(u + "/undo", headers=riya), 409)["detail"]
