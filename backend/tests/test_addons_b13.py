"""Add-ons batch 13 (Glow): Curious Corner, Wander Lists, Tongue Swap, Lend-a-Hand — plus switches."""
import time
import pytest
from tests.conftest import login
from app.db import SessionLocal
from app import models as M
pytestmark = pytest.mark.usefixtures("dated")   # meeting in person is for known adults; the seed's people have no date of birth

def u(c, id): return login(c, f"{id}@demo.vibeloop.app")
def cfg(client, admin, body): r = client.put("/admin/config/base", json=body, headers=admin); assert r.status_code == 200, r.text
def off(client, admin, key): cfg(client, admin, {"addons": {"glow": {key: False}}})
def now(): return int(time.time() * 1000)
def block(a, b):
    db = SessionLocal()
    try: db.add(M.Edge(user_id=a, kind="block", target=b)); db.commit()
    finally: db.close()

def test_curious_corner(client, riya, admin):
    o, p = u(client, "u1"), u(client, "u2")
    assert client.post("/addons/b13/questions", headers=riya, json={"title": "Short?", "tags": ["x"]}).status_code == 422
    assert client.post("/addons/b13/questions", headers=riya, json={"title": "Best filter coffee in Bengaluru?", "tags": ["bad tag!"]}).status_code == 422
    q = client.post("/addons/b13/questions", headers=riya, json={"title": "Best filter coffee in Bengaluru?", "body": "Near MG Road", "tags": ["#Coffee", "bengaluru", "coffee"]})
    assert q.status_code == 200, q.text; q = q.json(); assert q["tags"] == ["coffee", "bengaluru"]
    assert client.post(f"/addons/b13/questions/{q['id']}/answer", headers=riya, json={"text": "My own"}).status_code == 400
    a1 = client.post(f"/addons/b13/questions/{q['id']}/answer", headers=o, json={"text": "Brahmin's Coffee Bar"}).json()["myAnswer"]
    again = client.post(f"/addons/b13/questions/{q['id']}/answer", headers=o, json={"text": "Brahmin's, Shankarapuram"}).json()
    assert again["answers"] == 1 and again["myAnswer"]["id"] == a1["id"]
    a2 = client.post(f"/addons/b13/questions/{q['id']}/answer", headers=p, json={"text": "Rameshwaram Cafe"}).json()["myAnswer"]
    assert client.post(f"/addons/b13/answers/{a1['id']}/upvote", headers=o).status_code == 400
    assert client.post(f"/addons/b13/answers/{a1['id']}/upvote", headers=p).json()["upvotes"] == 1
    assert client.post(f"/addons/b13/answers/{a1['id']}/best", headers=p).status_code == 403  # only the asker
    r = client.post(f"/addons/b13/answers/{a2['id']}/best", headers=riya).json(); assert r["solved"] and r["list"][0]["id"] == a2["id"] and r["list"][0]["best"]
    lead = client.get("/addons/b13/questions/leaders", headers=o).json()
    assert lead["leaders"][0]["user"]["id"] == "u2" and lead["leaders"][0]["points"] == 10
    assert client.get("/addons/b13/questions", headers=p).json()["myPoints"] == 10
    assert len(client.get("/addons/b13/questions?tag=coffee&filter=solved", headers=o).json()["questions"]) == 1
    assert client.get("/addons/b13/questions?filter=open", headers=o).json()["questions"] == []
    assert client.delete(f"/addons/b13/questions/{q['id']}", headers=o).status_code == 404  # not the owner
    block("usr_riya", "u3"); assert client.get(f"/addons/b13/questions/{q['id']}", headers=u(client, "u3")).status_code == 404
    cfg(client, admin, {"addons": {"glow": {"curiousQuestionsPerDay": 1}}})
    assert client.post("/addons/b13/questions", headers=riya, json={"title": "Second question today?", "tags": ["misc"]}).status_code == 429
    assert client.delete(f"/admin/addons/b13/answers/{a2['id']}", headers=riya).status_code == 403
    assert client.delete(f"/admin/addons/b13/answers/{a2['id']}", headers=admin).status_code == 200
    assert not client.get(f"/addons/b13/questions/{q['id']}", headers=riya).json()["solved"]
    off(client, admin, "curiousCorner"); assert client.get("/addons/b13/questions", headers=riya).status_code == 403
    assert client.delete(f"/addons/b13/questions/{q['id']}", headers=riya).status_code == 403  # switch enforced on DELETE too
    assert client.post(f"/addons/b13/answers/{a1['id']}/upvote", headers=p).status_code == 403

def test_wander_lists(client, riya, admin):
    o = u(client, "u1")
    gem = client.post("/addons/b4/gems", headers=o, json={"name": "Cubbon Park bandstand", "area": "central", "category": "outdoors", "why": "Quiet mornings under old trees"}).json()
    picks = client.get("/addons/b13/guides/gem-picks?q=cubbon", headers=riya).json(); assert picks["enabled"] and picks["gems"][0]["id"] == gem["id"]
    body = {"title": "Slow Sunday", "city": "bengaluru", "stops": [{"gemId": gem["id"], "note": "Start at 7"}, {"name": "CTR", "area": "Malleshwaram", "note": "Benne dosa"}]}
    g = client.post("/addons/b13/guides", headers=riya, json=body); assert g.status_code == 200, g.text; g = g.json()
    assert g["city"] == "Bengaluru" and [s["name"] for s in g["stops"]] == ["Cubbon Park bandstand", "CTR"] and g["stops"][0]["gem"]["id"] == gem["id"]
    assert client.post("/addons/b13/guides", headers=riya, json={**body, "stops": [{"name": "CTR"}, {"name": "ctr"}]}).status_code == 400
    assert client.post("/addons/b13/guides", headers=riya, json={**body, "stops": [{"gemId": "nope"}]}).status_code == 400
    assert client.post("/addons/b13/guides", headers=riya, json={**body, "stops": []}).status_code == 422
    cfg(client, admin, {"addons": {"glow": {"wanderListMaxStops": 2}}})
    assert client.post("/addons/b13/guides", headers=riya, json={**body, "stops": [{"name": "A1"}, {"name": "B1"}, {"name": "C1"}]}).status_code == 400
    assert client.post(f"/addons/b13/guides/{g['id']}/follow", headers=riya).status_code == 400
    assert client.post(f"/addons/b13/guides/{g['id']}/follow", headers=o).json()["following"]
    assert [x["id"] for x in client.get("/addons/b13/guides?view=following", headers=o).json()["guides"]] == [g["id"]]
    assert client.put(f"/addons/b13/guides/{g['id']}", headers=o, json=body).status_code == 403
    r = client.put(f"/addons/b13/guides/{g['id']}", headers=riya, json={**body, "stops": list(reversed(body["stops"]))}).json()
    assert r["stops"][0]["name"] == "CTR" and r["followers"] == 1
    assert client.get("/addons/b13/guides?city=Bengaluru", headers=o).json()["cities"] == ["Bengaluru"]
    assert client.delete(f"/addons/b13/guides/{g['id']}", headers=o).status_code == 404
    off(client, admin, "wanderLists"); assert client.get("/addons/b13/guides", headers=riya).status_code == 403
    assert client.delete(f"/addons/b13/guides/{g['id']}", headers=riya).status_code == 403

def test_tongue_swap(client, riya, admin):
    o, p = u(client, "u1"), u(client, "u2")
    assert client.get("/addons/b13/lang/matches", headers=riya).status_code == 409  # no profile yet
    assert client.put("/addons/b13/lang/profile", headers=riya, json={"speaks": ["xx"], "learning": ["fr"]}).status_code == 422
    assert client.put("/addons/b13/lang/profile", headers=riya, json={"speaks": ["hi"], "learning": ["hi"]}).status_code == 400
    assert client.put("/addons/b13/lang/profile", headers=riya, json={"speaks": ["hi", "en"], "learning": ["fr"], "note": "Evenings"}).status_code == 200
    client.put("/addons/b13/lang/profile", headers=o, json={"speaks": ["fr"], "learning": ["hi"]})
    client.put("/addons/b13/lang/profile", headers=p, json={"speaks": ["de"], "learning": ["en"]})  # not complementary
    m = client.get("/addons/b13/lang/matches", headers=riya).json()
    assert [x["user"]["id"] for x in m] == ["u1"] and m[0]["teachesYou"] == ["fr"] and m[0]["learnsFromYou"] == ["hi"]
    assert client.post("/addons/b13/lang/requests", headers=riya, json={"to": "u2"}).status_code == 400
    assert client.post("/addons/b13/lang/requests", headers=riya, json={"to": "usr_riya"}).status_code == 400
    r = client.post("/addons/b13/lang/requests", headers=riya, json={"to": "u1", "message": "Salut!"}); assert r.status_code == 200, r.text; r = r.json()
    assert client.post("/addons/b13/lang/requests", headers=riya, json={"to": "u1"}).status_code == 409
    assert client.post("/addons/b13/lang/requests", headers=o, json={"to": "usr_riya"}).status_code == 409
    assert client.post(f"/addons/b13/lang/requests/{r['id']}/respond", headers=riya, json={"accept": True}).status_code == 404  # sender can't accept
    assert client.get("/addons/b13/lang", headers=o).json()["incoming"][0]["id"] == r["id"]
    assert client.post(f"/addons/b13/lang/requests/{r['id']}/respond", headers=o, json={"accept": True}).json()["status"] == "accepted"
    assert client.get("/addons/b13/lang", headers=riya).json()["buddies"][0]["user"]["id"] == "u1"
    r5 = client.post("/addons/b13/lang/requests", headers=u(client, "u5"), json={"to": "usr_riya"})
    if r5.status_code == 409:  # u5 has no profile yet
        client.put("/addons/b13/lang/profile", headers=u(client, "u5"), json={"speaks": ["fr"], "learning": ["hi"]})
        r5 = client.post("/addons/b13/lang/requests", headers=u(client, "u5"), json={"to": "usr_riya"})
    assert r5.status_code == 200, r5.text; block("usr_riya", "u5")
    assert client.post(f"/addons/b13/lang/requests/{r5.json()['id']}/respond", headers=riya, json={"accept": True}).status_code == 404  # can't accept a blocked user
    block("u1", "u3"); client.put("/addons/b13/lang/profile", headers=u(client, "u3"), json={"speaks": ["hi"], "learning": ["fr"]})
    assert client.post("/addons/b13/lang/requests", headers=u(client, "u3"), json={"to": "u1"}).status_code == 404
    cfg(client, admin, {"addons": {"glow": {"tongueSwapRequestsPerDay": 1}}})
    client.put("/addons/b13/lang/profile", headers=u(client, "u4"), json={"speaks": ["fr"], "learning": ["en"]})
    assert client.post("/addons/b13/lang/requests", headers=riya, json={"to": "u4"}).status_code == 429
    off(client, admin, "tongueSwap"); assert client.get("/addons/b13/lang", headers=riya).status_code == 403
    assert client.delete(f"/addons/b13/lang/requests/{r['id']}", headers=riya).status_code == 403

def test_lend_a_hand(client, riya, admin):
    o, p = u(client, "u1"), u(client, "u2")
    base = {"cause": "environment", "title": "Lake clean-up drive", "place": "Ulsoor Lake", "startsAt": now() + 3 * 86_400_000, "slots": 1}
    assert client.post("/addons/b13/needs", headers=riya, json={**base, "cause": "parties"}).status_code == 422
    assert client.post("/addons/b13/needs", headers=riya, json={**base, "startsAt": now()}).status_code == 400
    cfg(client, admin, {"addons": {"glow": {"lendAHandMaxSlots": 5}}})
    assert client.post("/addons/b13/needs", headers=riya, json={**base, "slots": 6}).status_code == 400
    n = client.post("/addons/b13/needs", headers=riya, json=base); assert n.status_code == 200, n.text; n = n.json()
    assert client.post(f"/addons/b13/needs/{n['id']}/signup", headers=riya, json={}).status_code == 400
    assert client.post(f"/addons/b13/needs/{n['id']}/signup", headers=o, json={"note": "Bringing gloves"}).json()["mySignup"]["status"] == "pending"
    assert client.post(f"/addons/b13/needs/{n['id']}/signup", headers=o, json={}).status_code == 409
    client.post(f"/addons/b13/needs/{n['id']}/signup", headers=p, json={})
    assert "signups" not in client.get(f"/addons/b13/needs/{n['id']}", headers=o).json()  # only the organiser sees the roster
    full = client.get(f"/addons/b13/needs/{n['id']}", headers=riya).json(); sid = {s["user"]["id"]: s["id"] for s in full["signups"]}
    assert client.post(f"/addons/b13/signups/{sid['u1']}/decide", headers=o, json={"confirm": True}).status_code == 403
    r = client.post(f"/addons/b13/signups/{sid['u1']}/decide", headers=riya, json={"confirm": True}).json(); assert r["confirmed"] == 1 and r["full"]
    assert client.post(f"/addons/b13/signups/{sid['u2']}/decide", headers=riya, json={"confirm": True}).status_code == 409  # slots filled
    assert client.post(f"/addons/b13/needs/{n['id']}/signup", headers=u(client, "u3"), json={}).status_code == 409
    assert [x["id"] for x in client.get("/addons/b13/needs?view=joined", headers=o).json()["needs"]] == [n["id"]]
    assert client.delete(f"/addons/b13/needs/{n['id']}/signup", headers=o).json()["confirmed"] == 0
    client.post(f"/addons/b13/needs/{n['id']}/status", headers=riya, json={"status": "closed"})
    assert client.post(f"/addons/b13/needs/{n['id']}/signup", headers=o, json={}).status_code == 409
    assert client.delete(f"/addons/b13/needs/{n['id']}", headers=o).status_code == 404
    assert client.delete(f"/addons/b13/needs/{n['id']}", headers=riya).json()["ok"]
    off(client, admin, "lendAHand"); assert client.get("/addons/b13/needs", headers=riya).status_code == 403
    assert client.delete("/addons/b13/needs/anything", headers=riya).status_code == 403

def test_admin_overview_b13(client, admin, riya):
    r = client.get("/admin/addons/b13", headers=admin).json(); assert r["module"] == "glow" and len(r["items"]) == 4 and all(i["on"] for i in r["items"])
    assert {i["flag"] for i in r["items"]} == {"addons.glow.curiousCorner", "addons.glow.wanderLists", "addons.glow.tongueSwap", "addons.glow.lendAHand"}
    assert client.get("/admin/addons/b13", headers=riya).status_code == 403
    for path in ("questions", "guides", "lang", "needs"): assert client.get(f"/admin/addons/b13/{path}", headers=admin).status_code == 200
