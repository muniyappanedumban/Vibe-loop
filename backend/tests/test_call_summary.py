"""A call's summary: who sees it, the files, the link, saying no, and going away (call_summary.py)."""
import base64, io, zipfile
from app import call_summary as CS
from app import models as M
from app.db import SessionLocal
from tests.test_calls_v2 import set_features
from tests.test_v6 import u

ALL = {"ways": ["chat", "pdf", "docx", "png", "link"], "keepDays": 90, "linkDays": 7}

def _keep(at=None, people=("usr_riya", "u1")):
    with SessionLocal() as db:
        names = {i: db.get(M.User, i).name for i in people}
        sid = CS.keep(db, "cv_x", "Trip <plan>", False, "video", at or M.now_ms() - 60_000, 750, list(people), [f"{names['u1']} books the train & the room", "சனிக்கிழமை காலை 6 மணி"], [{"who": "u1", "text": "Send the tickets"}, {"who": "zz", "text": "Bring \x07water"}])
        db.commit(); return sid, names

def test_off_then_only_people_who_said_yes(client, riya, admin):
    sid, names = _keep(); a1, a4 = u(client, "u1"), u(client, "u4")
    assert client.get(f"/me/call-summaries/{sid}", headers=riya).status_code == 404      # switch off
    set_features(client, admin, callSummaryShare=True)
    r = client.get(f"/me/call-summaries/{sid}", headers=riya).json()
    assert r["points"][0].startswith(names["u1"]) and r["todos"] == [{"who": names["u1"], "text": "Send the tickets"}, {"who": None, "text": "Bring water"}] and r["link"] is None and "u1" not in str(r["people"])
    assert client.get("/me/call-summaries", headers=riya).json()["items"][0]["id"] == sid
    assert client.get(f"/me/call-summaries/{sid}", headers=a4).status_code == 404 and not any(x["id"] == sid for x in client.get("/me/call-summaries", headers=a4).json()["items"])
    gone = client.delete(f"/me/call-summaries/{sid}", headers=riya)
    assert gone.status_code == 200
    assert client.get(f"/me/call-summaries/{sid}", headers=riya).status_code == 404 and client.get(f"/me/call-summaries/{sid}", headers=a1).status_code == 200      # the other keeps theirs
    client.delete(f"/me/call-summaries/{sid}", headers=a1)
    with SessionLocal() as db: assert db.get(M.KV, (CS.NS, sid)) is None

def test_files(client, riya, admin):
    set_features(client, admin, callSummaryShare=True); sid, _ = _keep()
    p = client.get(f"/me/call-summaries/{sid}/file/pdf", headers=riya).json(); assert base64.b64decode(p["file"])[:5] == b"%PDF-"
    d = client.get(f"/me/call-summaries/{sid}/file/docx", headers=riya).json()
    from xml.dom.minidom import parseString
    x = zipfile.ZipFile(io.BytesIO(base64.b64decode(d["file"]))).read("word/document.xml").decode(); parseString(x)
    assert "Trip &lt;plan&gt;" in x and "சனிக்கிழமை" in x and "Bring water" in x

def test_link_and_saying_no(client, riya, admin):
    set_features(client, admin, callSummaryShare=True); sid, names = _keep(); a1 = u(client, "u1"); base = f"/me/call-summaries/{sid}"
    old = client.post(base + "/link", headers=riya).json()["path"]; path = client.post(base + "/link", headers=riya).json()["path"]
    g = client.get("/_site" + path); assert g.status_code == 200 and "Trip &lt;plan&gt;" in g.text and "noindex" in g.headers["x-robots-tag"] and g.headers["cache-control"] == "no-store" and path not in g.text
    assert client.get("/_site" + old).status_code == 404      # a new link ends the older one
    with SessionLocal() as db: assert path.split("/")[-1] not in str([(k.key, k.value) for k in db.query(M.KV).filter(M.KV.ns.in_([CS.NS, CS.LINK]))])
    assert client.get(base, headers=a1).json()["link"]["mine"] is False
    client.patch("/me/hush-settings", headers=a1, json={"callSummaryShare": False})      # the other person says no
    try:
        assert client.get("/_site" + path).status_code == 404 and client.get(base + "/file/pdf", headers=riya).status_code == 403 and client.post(base + "/link", headers=riya).status_code == 403
        assert client.get(base, headers=riya).json()["ways"] == ["chat"]
    finally: client.patch("/me/hush-settings", headers=a1, json={"callSummaryShare": True})
    assert client.get("/_site" + path).status_code == 200
    ended = client.delete(base + "/link", headers=a1)      # anybody on the call ends it
    assert ended.status_code == 200 and client.get("/_site" + path).status_code == 404

def test_admin_rules(client, riya, admin):
    set_features(client, admin, callSummaryShare=True); sid, _ = _keep(); path = client.post(f"/me/call-summaries/{sid}/link", headers=riya).json()["path"]
    was = client.get("/admin/calls/summary", headers=admin).json()["rules"]; new = {"ways": ["chat", "docx"], "keepDays": 30, "linkDays": 2}
    assert client.put("/admin/calls/summary", headers=riya, json={"rules": new, "was": was, "reason": "a test"}).status_code == 403
    assert client.put("/admin/calls/summary", headers=admin, json={"rules": {**new, "keepDays": 0}, "was": was, "reason": "a test"}).status_code == 422
    assert client.put("/admin/calls/summary", headers=admin, json={"rules": new, "was": was, "reason": "a test"}).json()["rules"] == new
    try:
        assert client.put("/admin/calls/summary", headers=admin, json={"rules": new, "was": was, "reason": "a test"}).status_code == 409
        assert client.get("/_site" + path).status_code == 404 and client.get(f"/me/call-summaries/{sid}/file/pdf", headers=riya).status_code == 403 and client.get(f"/me/call-summaries/{sid}/file/docx", headers=riya).status_code == 200
    finally: client.put("/admin/calls/summary", headers=admin, json={"rules": ALL, "was": new, "reason": "back again"})

def test_going_away(client, riya, admin):
    set_features(client, admin, callSummaryShare=True); sid, names = _keep(); old, _ = _keep(at=M.now_ms() - 91 * CS.DAY)
    assert client.get(f"/me/call-summaries/{old}", headers=riya).status_code == 404      # past its days even before the clean-up
    with SessionLocal() as db: CS.purge(db); assert db.get(M.KV, (CS.NS, old)) is None and db.get(M.KV, (CS.OF, f"usr_riya:{old}")) is None and db.get(M.KV, (CS.NS, sid))
    with SessionLocal() as db: CS.erase(db, "u1"); db.commit()
    r = client.get(f"/me/call-summaries/{sid}", headers=riya).json(); assert names["u1"] not in str(r) and r["points"][0].startswith("Deleted account") and r["todos"][0]["who"] is None
    with SessionLocal() as db: CS.erase(db, "usr_riya"); db.commit(); assert db.get(M.KV, (CS.NS, sid)) is None
