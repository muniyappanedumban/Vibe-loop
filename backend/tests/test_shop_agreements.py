"""Agreements (shopAgreements): a draft, a second person, the other side's own yes to exactly that text, versions, the end, the file, and somebody who leaves."""
import hashlib, os, threading, time
import pytest
from sqlalchemy import delete, select
from app import models as M, models_shop as S, shop_agreements as G, trust as TR
from app.config_resolver import BASE
from app.db import SessionLocal
from app.models_food import Agreement as A


D = "/admin/shop/desks/agreements"; R = "checked for the test"
def _second(client):
    """Another person of the staff, for all of India."""
    from tests.test_shop_cases import staff
    from app.security import make_access
    uid = staff(1)[0]
    with SessionLocal() as db: return {"Authorization": f"Bearer {make_access(db.get(M.User, uid), auth=int(time.time()))}"}

from tests.test_shop_cases import dev      # noqa: E402,F401
@pytest.fixture
def store(client, riya, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "shop", True); monkeypatch.setitem(BASE["features"], G.PART, True)
    me = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db: s = S.ShopStore(owner_id=me, name="Agreement corner", state="open", kind="home", state_code="TN"); db.add(s); db.commit(); sid = s.id
    yield sid, me
    with SessionLocal() as db: db.execute(delete(A).where(A.party_id.in_((sid, me)) | (A.person_id == me))); db.execute(delete(M.Notice).where(M.Notice.route == "ShopAgreement")); db.execute(delete(S.ShopStore).where(S.ShopStore.id == sid)); db.execute(delete(M.KV).where(M.KV.ns == "shop", M.KV.key == "agreements")); db.commit()

def act(client, h, rid, action, code=200, **values):
    r = client.post(f"{D}/{rid}", json={"action": action, "reason": R, "values": values}, headers=h); assert r.status_code == code, r.text; return r.json()
def can(client, h, rid): return {x["key"]: x for x in client.get(f"{D}/{rid}", headers=h).json()["actions"]}
def write(client, admin, sid, **more): return act(client, admin, "new", "add", **{"party": "store", "who": sid, "kind": "vendor", "title": "Selling on LoopVib", "words": "The first words.\nThe second line.", **more})["id"]
def sent(client, admin, two, sid, **more):
    rid = write(client, admin, sid, **more); act(client, admin, rid, "ready", seen=can(client, admin, rid)["ready"]["seen"]); act(client, two, rid, "send", seen=can(client, two, rid)["send"]["seen"]); return rid

def test_nothing_counts_before_two_people_and_their_own_yes(client, admin, riya, dev, store):      # noqa: F811
    sid, me = store; two = _second(client); rid = write(client, admin, sid); mine = f"/shop/agreements/{rid}"
    assert client.get(mine, headers=riya).status_code == 404 and client.get("/shop/agreements", headers=riya).json()["items"] == []      # a draft is not shown
    seen = can(client, admin, rid)["ready"]["seen"]; act(client, admin, rid, "change", kind="vendor", title="Selling on LoopVib", words="Other words"); act(client, admin, rid, "ready", 409, seen=seen)
    act(client, admin, rid, "ready", seen=can(client, admin, rid)["ready"]["seen"]); assert "send" not in can(client, admin, rid) and "change" not in can(client, admin, rid); act(client, admin, rid, "send", 409, seen="x")
    act(client, two, rid, "send", 409, seen="0" * 64); act(client, two, rid, "send", seen=can(client, two, rid)["send"]["seen"])
    r = client.get(mine, headers=riya).json(); assert r["words"] == "Other words" and r["canAnswer"] and r["acceptedAt"] is None and client.get(mine, headers=dev).status_code == 404
    assert client.post(mine + "/yes", json={"seen": "0" * 64}, headers=riya).status_code == 409 and client.post(mine + "/yes", json={"seen": r["seen"]}, headers=dev).status_code == 404
    got = []; ts = [threading.Thread(target=lambda: got.append(client.post(mine + "/yes", json={"seen": r["seen"]}, headers=riya).status_code)) for _ in range(2)]; [t.start() for t in ts]; [t.join() for t in ts]; assert got == [200, 200]
    with SessionLocal() as db: x = db.get(A, rid); assert x.state == "accepted" and x.accepted_by == me and x.print_hash == G.print_of(x) and [s["what"] for s in x.steps].count("accepted") == 1
    assert client.post(mine + "/no", json={"why": "too late now"}, headers=riya).status_code == 409 and "change" not in can(client, admin, rid)

def test_a_no_and_the_switch(client, admin, riya, store, monkeypatch):
    sid, _ = store; two = _second(client); a = sent(client, admin, two, sid); b = sent(client, admin, two, sid)
    assert client.post(f"/shop/agreements/{a}/no", json={"why": "The fee is not clear"}, headers=riya).json()["state"] == "refused" and "The fee is not clear" in client.get(f"{D}/{a}", headers=admin).text
    monkeypatch.setitem(BASE["features"], G.PART, False); x = client.get(f"/shop/agreements/{b}", headers=riya).json(); assert client.post(f"/shop/agreements/{b}/yes", json={"seen": x["seen"]}, headers=riya).status_code == 200      # asked before: still answered
    page = client.get(D, headers=admin); assert page.status_code == 200 and all(r["id"] != "new" for r in page.json()["rows"]) and client.get(f"{D}/new", headers=admin).status_code == 404 and set(can(client, admin, b)) == {"end_asked"}
    with SessionLocal() as db: db.execute(delete(A)); db.commit()
    assert client.get(D, headers=admin).status_code == 404

def test_versions_the_end_and_the_reminder(client, admin, riya, store):
    sid, me = store; two = _second(client); now = M.now_ms(); a = sent(client, admin, two, sid, until=G._day(now + 10 * G.DAY)); yes = lambda i: client.post(f"/shop/agreements/{i}/yes", json={"seen": client.get(f"/shop/agreements/{i}", headers=riya).json()["seen"]}, headers=riya).json()      # noqa: E731
    assert yes(a)["soon"] is True and any(r["id"] == a for r in client.get(D, params={"tab": "soon"}, headers=admin).json()["rows"])
    told = lambda: client.app and SessionLocal().query(M.Notice).filter(M.Notice.user_id == me, M.Notice.title == "An agreement ends soon").count()      # noqa: E731
    with SessionLocal() as db: G.sweep(db)
    with SessionLocal() as db: G.sweep(db)
    assert told() == 1
    n = act(client, admin, a, "next")["id"]; assert "next" not in can(client, admin, a); act(client, admin, n, "change", kind="vendor", title="Selling on LoopVib", words="New words", **{"from": G._day(now + 5 * G.DAY)})
    act(client, admin, n, "ready", seen=can(client, admin, n)["ready"]["seen"]); act(client, two, n, "send", seen=can(client, two, n)["send"]["seen"]); yes(n)
    state = lambda i: SessionLocal().get(A, i).state      # noqa: E731
    assert state(a) == "accepted" and state(n) == "accepted"      # the old one counts until the new one begins
    with SessionLocal() as db: db.get(A, n).from_at = now - 1; db.commit(); G.sweep(db)
    assert state(a) == "replaced"
    act(client, admin, n, "end_asked"); assert "end" not in can(client, admin, n); act(client, two, n, "end"); assert state(n) == "over" and client.get(f"/shop/agreements/{n}", headers=riya).json()["state"] == "over"
    b = sent(client, admin, two, sid); yes(b)
    with SessionLocal() as db: db.get(A, b).until_at = now - 1; db.commit(); G.sweep(db)
    assert state(b) == "over"
    assert client.put(D, json={"values": {"remindDays": 0}, "reason": R}, headers=admin).status_code == 400 and client.put(D, json={"values": {"remindDays": 5}, "reason": R}, headers=admin).status_code == 200

def test_the_file_is_sealed_and_opened_with_a_reason(client, admin, riya, dev, store):      # noqa: F811
    sid, _ = store; two = _second(client); pdf = b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n"
    def up(data):
        s = client.post("/uploads", json={"filename": "a.pdf", "size": len(data), "mime": "application/pdf"}, headers=admin).json(); r = client.put(f"/uploads/{s['uploadId']}/chunk?offset=0", content=data, headers={**admin, "Content-Type": "application/octet-stream"}); assert r.status_code == 200, r.text
        r = client.post(f"/uploads/{s['uploadId']}/complete", headers=admin); assert r.status_code == 200, r.text; return r.json()["url"]
    rid = write(client, admin, sid, words="", file=up(pdf)); act(client, admin, "new", "add", 400, party="store", who=sid, kind="vendor", title="Not mine", file="/media/000000000000000000000000.pdf")
    with SessionLocal() as db: blob, mime, sha = db.get(A, rid).file_id.split("|"); assert mime == "application/pdf" and b"%PDF" not in open(TR._blob_path(blob), "rb").read()
    act(client, admin, rid, "ready", seen=can(client, admin, rid)["ready"]["seen"]); act(client, two, rid, "send", seen=can(client, two, rid)["send"]["seen"])
    f = client.get(f"/shop/agreements/{rid}/file", headers=riya); assert f.status_code == 200 and hashlib.sha256(f.content).hexdigest() == sha and client.get(f"/shop/agreements/{rid}/file", headers=dev).status_code == 404
    s = f"/admin/shop/agreements/{rid}/file"; assert client.post(s, json={"reason": R}, headers=riya).status_code == 403 and client.post(s, json={}, headers=admin).status_code == 422 and client.post(s, json={"reason": R}, headers=admin).content == f.content
    with SessionLocal() as db: G.erase(db, store[1]); db.commit(); x = db.get(A, rid); assert (x.state, x.words, x.file_id) == ("dropped", "", None)
    assert not os.path.exists(TR._blob_path(blob))

def test_who_leaves(client, admin, riya, store):
    sid, me = store; two = _second(client); a = sent(client, admin, two, sid)
    client.post(f"/shop/agreements/{a}/yes", json={"seen": client.get(f"/shop/agreements/{a}", headers=riya).json()["seen"]}, headers=riya)
    with SessionLocal() as db: G.erase(db, me); db.commit(); x = db.get(A, a); assert x.state == "over" and x.words and x.accepted_at and me not in str(x.steps)

def test_staff_of_one_state(client, admin, store):
    from app.staff_security import scope      # noqa: F401
    sid, _ = store; rid = write(client, admin, sid)
    from app import shop_admin as SA
    with SessionLocal() as db:
        a = db.scalar(select(M.User).where(M.User.role == "owner").limit(1)); ids = lambda w: [r["id"] for r in G._desk(db, a, SA.Ask(w))["rows"]]      # noqa: E731
        assert rid in ids(SA.Where(("TN",))) and rid not in ids(SA.Where(("KL",)))
