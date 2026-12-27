from app.db import SessionLocal
from app import models as M
from tests.conftest import login


def test_states_seed_and_pin(client):
    s = client.get("/geo/states").json()
    assert len(s) == 36 and sum(x["kind"] == "ut" for x in s) == 8
    tn = next(x for x in s if x["code"] == "TN"); assert tn["gstCode"] == "33"
    p = client.get("/geo/pin/636701").json(); assert p["district"] == "Dharmapuri" and p["state"]["code"] == "TN" and p["demo"]
    assert client.get("/geo/pin/012345").status_code == 400
    assert client.get("/geo/pin/999999").status_code == 404
    assert client.get("/geo/states/XX/districts").status_code == 404

def test_import_upsert_clear_demo(client, admin):
    bad = client.post("/admin/geo/import", json={"kind": "pincodes", "csv": "pin,state_code,district\n636701,TN,Dharmapuri\n12,TN,X\n"}, headers=admin)
    assert bad.status_code == 400 and bad.json()["detail"]["errors"][0]["row"] == 2
    assert client.get("/geo/pin/636701").json()["demo"] is True  # all-or-nothing
    look = client.post("/admin/geo/import", json={"kind": "pincodes", "csv": "636701,TN,Dharmapuri,Dharmapuri H.O\n636705,TN,Dharmapuri,Pennagaram\n", "check": True}, headers=admin).json()
    assert (look["added"], look["updated"]) == (1, 1) and client.get("/geo/pin/636701").json()["demo"] is True and client.get("/geo/pin/636705").status_code == 404      # only a look
    look = client.post("/admin/geo/import", json={"kind": "pincodes", "csv": "636705,TN,Dharmapuri\n12,TN,X\n", "check": True}, headers=admin); assert look.status_code == 200 and [e["row"] for e in look.json()["errors"]] == [2] and client.get("/geo/pin/636705").status_code == 404
    ok = client.post("/admin/geo/import", json={"kind": "pincodes", "csv": "636701,TN,Dharmapuri,Dharmapuri H.O\n636705,TN,Dharmapuri,Pennagaram\n"}, headers=admin).json()
    assert ok == {"kind": "pincodes", "added": 1, "updated": 1}
    assert client.post("/admin/geo/import", json={"kind": "districts", "csv": "state_code,name\nTN,Krishnagiri\n"}, headers=admin).json()["added"] == 1
    assert "Krishnagiri" in [d["name"] for d in client.get("/geo/states/TN/districts").json()]
    cl = client.post("/admin/geo/demo/clear", headers=admin).json(); assert cl["pincodes"] == 5
    assert client.get("/geo/pin/636701").json()["demo"] is False and client.get("/geo/pin/600001").status_code == 404
    sm = client.get("/admin/geo/summary", headers=admin).json(); assert sm["totals"]["demoRows"] == 0
    db = SessionLocal(); acts = {a.action for a in db.query(M.Audit).filter(M.Audit.action.like("geo.%"))}; db.close()
    assert acts == {"geo.import", "geo.demo.clear"}

def test_rbac(client, riya):
    db = SessionLocal(); u = db.get(M.User, "u5"); u.role = "support"; db.commit(); email = u.email; db.close()
    h = login(client, email)
    for hd in (h, riya):
        assert client.get("/admin/geo/summary", headers=hd).status_code == 403
        assert client.post("/admin/geo/import", json={"kind": "districts", "csv": "TN,Salem"}, headers=hd).status_code == 403
        assert client.post("/admin/geo/demo/clear", headers=hd).status_code == 403
