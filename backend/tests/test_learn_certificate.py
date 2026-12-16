"""A certificate for a finished Learn Route course (learnRouteCertificate, OFF): proof, a person's check, a number anybody can check."""
import base64
from app import models as M
from app.db import SessionLocal
from tests.test_app_family import second_staff
from tests.test_learn_route import ALL, APP, WHY, _setup
from tests.test_learn_route_more import _verified
from tests.test_trust_safety import cfg


def _file(uid, name, public=False):
    with SessionLocal() as db: db.merge(M.MediaFile(id=name, owner_id=uid, mime="image/png", kind="image", size=10, public=public)); db.commit()
    return f"/media/{name}.png"


def test_proof_check_number_and_taking_back(client, admin, riya):
    cats = _setup(client, admin); h = {**riya, **APP}; lid = _verified(client, admin, cats["Coaching Centres"]); me = client.get("/me", headers=riya).json()["id"]; p = f"/learn-route/listings/{lid}/certificate"
    mine, pub, other = _file(me, "a" * 32), _file(me, "b" * 32, True), _file("usr_admin", "c" * 32)
    cfg(client, admin, {"features": ALL}); assert client.post(p, headers=h, json={"evidence": [mine]}).status_code == 404
    cfg(client, admin, {"features": {**ALL, "learnRouteCertificate": True}})
    for bad in (pub, other, "https://example.com/x.png"): assert client.post(p, headers=h, json={"evidence": [bad]}).status_code == 400
    assert client.post(p, headers=h, json={"evidence": []}).status_code == 422
    r = client.post(p, headers=h, json={"evidence": [mine]}); assert r.status_code == 200 and r.json()["status"] == "waiting", r.text
    assert client.post(p, headers=h, json={"evidence": [mine]}).status_code == 409
    assert client.get(f"/learn-route/certificates/{lid}/pdf", headers=h).status_code == 404
    assert client.get("/admin/learn-route/certificates", headers=riya).status_code in (401, 403)
    w = client.get("/admin/learn-route/certificates", headers=admin).json()["items"]; assert [x["id"] for x in w] == [lid] and w[0]["evidence"] == [mine]
    d = f"/admin/learn-route/certificates/{me}/{lid}"
    assert client.post(d, headers=admin, json={"decision": "back", **WHY}).status_code == 409
    g = client.post(d, headers=admin, json={"decision": "yes", **WHY}); assert g.status_code == 200, g.text
    no = g.json()["certificate"]; assert no.startswith("VL-LRN-") and client.post(d, headers=admin, json={"decision": "yes", **WHY}).status_code == 409
    c = client.get(f"/certificates/{no}"); assert c.json()["valid"] and "not by LoopVib" in c.json()["about"] and "riya" not in c.text.lower()
    pdf = client.get(f"/learn-route/certificates/{lid}/pdf", headers=h); assert base64.b64decode(pdf.json()["pdf"]).startswith(b"%PDF")
    assert client.post(d, headers=admin, json={"decision": "back", **WHY}).status_code == 200 and client.get(f"/certificates/{no}").status_code == 404
    assert client.get("/learn-route/certificates", headers=h).json()["items"][0]["status"] == "back"
    assert client.post(p, headers=h, json={"evidence": [mine]}).status_code == 200 and client.delete(p, headers=h).status_code == 200 and client.get("/learn-route/certificates", headers=h).json()["items"] == []


def test_the_proof_stays_private_and_nobody_decides_about_themselves(client, admin, riya):
    from app.media_publish import is_proof
    cats = _setup(client, admin); lid = _verified(client, admin, cats["Coaching Centres"]); cfg(client, admin, {"features": {**ALL, "learnRouteCertificate": True}})
    staff = second_staff(client); sid = client.get("/me", headers=staff).json()["id"]; f = _file(sid, "d" * 32)
    assert client.post(f"/learn-route/listings/{lid}/certificate", headers={**staff, **APP}, json={"evidence": [f]}).status_code == 200
    with SessionLocal() as db: assert is_proof(db, db.get(M.MediaFile, "d" * 32))
    assert client.post(f"/admin/learn-route/certificates/{sid}/{lid}", headers=admin, json={"decision": "no", **WHY}).status_code == 200
    assert client.get(f"/admin/case-files/course/{sid}/{lid}/{'d' * 32}.png", headers=staff).status_code == 403      # one's own proof: somebody else looks
    assert client.get(f"/admin/case-files/course/{sid}/nothing/{'d' * 32}.png", headers=admin).status_code == 404
