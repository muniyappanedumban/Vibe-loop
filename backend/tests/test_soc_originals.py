from app.config_resolver import BASE
from tests.conftest import login


def test_switch_off_by_default(client, riya):
    assert BASE["features"]["socOriginals"] is False
    assert client.get("/fame", headers=riya).status_code == 404


def test_soc_originals(client, riya, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "socOriginals", True)
    fan = login(client, "fan2@demo.vibeloop.app")
    rid = client.get("/me", headers=riya).json()["id"]
    # Secret Cheer: recipient never sees the sender
    assert client.post(f"/users/{rid}/cheer", headers=fan, json={"text": "x"}).status_code == 400
    assert client.post(f"/users/{rid}/cheer", headers=fan, json={"text": "Your chai videos make my mornings"}).json()["ok"] is True
    box = client.get("/me/cheers", headers=riya).json()
    assert box["items"][0]["text"].startswith("Your chai") and "from" not in box["items"][0]
    cid = box["items"][0]["id"]
    assert client.post(f"/me/cheers/{cid}/report", headers=riya).json() == {"ok": True}
    assert client.get("/me/cheers", headers=riya).json()["items"] == []
    assert client.get("/admin/cheers/reports", headers=admin).json()["items"][-1]["cheer"] == cid
    assert client.get("/admin/cheers/reports", headers=fan).status_code == 403
    # Staff: who sent it, and what happens
    go = lambda act, who=admin: client.post(f"/admin/cheers/reports/{cid}", headers=who, json={"action": act, "reason": "read it"}).status_code  # noqa: E731
    row = lambda: next((i for i in client.get("/admin/cheers/reports", headers=admin).json()["items"] if i["cheer"] == cid), None)  # noqa: E731
    assert row()["sender"] == client.get("/me", headers=fan).json()["handle"]
    assert go("close", fan) == 403 and row() and go("stop") == 200 and row() is None and go("close") == 404
    assert client.post(f"/users/{rid}/cheer", headers=fan, json={"text": "and one more"}).status_code == 403
    fid = client.get("/me", headers=fan).json()["id"]; assert [x["texts"] for x in client.get("/admin/cheers/reports", headers=admin).json()["stopped"] if x["id"] == fid] == [["Your chai videos make my mornings"]]
    again = lambda: client.delete(f"/admin/cheers/stopped/{fid}?reason=promised", headers=admin).status_code  # noqa: E731
    assert again() == 200 and again() == 404
    # Staff who got a cheer themselves don't learn from the list who wrote it
    aid = client.get("/me", headers=admin).json()["id"]
    assert client.post(f"/users/{aid}/cheer", headers=riya, json={"text": "for a staff member"}).status_code == 200
    mine = client.get("/me/cheers", headers=admin).json()["items"][0]["id"]; client.post(f"/me/cheers/{mine}/report", headers=admin)
    assert mine not in client.get("/admin/cheers/reports", headers=admin).text and client.post(f"/admin/cheers/reports/{mine}", headers=admin, json={"action": "close", "reason": "mine"}).status_code == 403
    client.put("/me/cheers", headers=riya, json={"on": False})
    assert client.post(f"/users/{rid}/cheer", headers=fan, json={"text": "again, thanks!"}).status_code == 403
    client.put("/me/cheers", headers=riya, json={"on": True})
    for i in range(4): client.post(f"/users/{rid}/cheer", headers=fan, json={"text": f"cheer number {i}"})
    assert client.post(f"/users/{rid}/cheer", headers=fan, json={"text": "one too many"}).status_code == 429
    # First 100 Club
    client.post(f"/edges/follow/{rid}", headers=fan)
    f = client.get(f"/users/{rid}/first100", headers=fan).json()
    assert f["youreIn"] is True and f["count"] >= 1
    # Color Day
    import time
    today = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 19800))
    assert client.put("/admin/colorday", headers=admin, json={"days": {today: {"name": "Teal", "hex": "zz"}}}).status_code == 400
    client.put("/admin/colorday", headers=admin, json={"days": {today: {"name": "Teal", "hex": "#008080"}}})
    one = lambda **b: client.patch("/admin/colorday", headers=admin, json=b)  # noqa: E731
    later = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 19800 + 3 * 86_400))
    assert one(day=later, name="Rust").status_code == 400 and one(day="2020-01-01", name="Rust", hex="#B7410E").status_code == 400
    assert one(day=later, name="Rust", hex="#B7410E").json()["own"] is True
    ds = client.get("/admin/colorday", headers=admin).json(); assert len(ds) == 14 and [d["name"] for d in ds if d["own"]] == ["Teal", "Rust"]
    assert one(day=later).json()["own"] is False and client.patch("/admin/colorday", headers=fan, json={"day": later}).status_code == 403
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "my teal day #colorday", "tags": ["colorday"]}).json()["id"]
    cd = client.get("/colorday", headers=fan).json()
    assert cd["color"] == {"name": "Teal", "hex": "#008080"} and pid in cd["posts"]
    # 60-Second Fame: someone with a recent public Drop and < 1000 followers
    fm = client.get("/fame", headers=fan).json()
    assert fm["creator"] is not None and fm["endsAt"] > 0


def test_local_talent(client, dated, riya, monkeypatch):
    """150 list #80: only who asked, only in their own state, and gone again when they say so."""
    from app import models as M
    from app.cache import cache
    from app.db import SessionLocal
    fan = login(client, "fan2@demo.vibeloop.app"); assert client.get("/fame/local", headers=riya).status_code == 404
    monkeypatch.setitem(BASE["features"], "socOriginals", True); cache.clear()      # the settings are kept for some seconds
    rid, fid = (client.get("/me", headers=h).json()["id"] for h in (riya, fan))
    def live(i, st):
        with SessionLocal() as db: db.get(M.User, i).state = st; db.commit()
    live(rid, ""); assert client.put("/fame/local", headers=riya, json={"on": True}).status_code == 409
    live(rid, "TN"); live(fid, "TN"); client.post("/posts", headers=riya, json={"kind": "thought", "text": "kolam of the day"})
    seen = lambda: rid in [c["id"] for c in client.get("/fame/local", headers=fan).json()["creators"]]  # noqa: E731
    assert not seen()                                             # never without asking
    assert client.put("/fame/local", headers=riya, json={"on": "yes"}).status_code == 422
    assert client.put("/fame/local", headers=riya, json={"on": True}).json() == {"on": True} and seen()
    def born(d):
        with SessionLocal() as db: x = db.get(M.User, rid); old = (x.profile or {}).get("birthDate"); x.profile = {**(x.profile or {}), "birthDate": d}; db.commit(); return old
    date = born(None); assert not seen() and client.put("/fame/local", headers=riya, json={"on": True}).status_code == 403; born(date); assert seen()      # an unknown age is never shown
    live(fid, "KA"); assert not seen()
    live(rid, "KA"); assert not seen()                            # moved: the old state's list no longer shows them, the new one not until they ask
    live(fid, "TN"); assert not seen()
    client.put("/fame/local", headers=riya, json={"on": False}); live(rid, "TN"); assert not seen()      # off takes every state's entry away
    monkeypatch.setitem(BASE["features"], "socOriginals", False); cache.clear()
    assert [client.put("/fame/local", headers=riya, json={"on": x}).status_code for x in (False, True)] == [200, 404]
