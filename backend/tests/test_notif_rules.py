from app import push, notif_rules as NR, models as M
from app.db import SessionLocal

def _hour_now() -> int:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).hour

class R:
    status_code = 200
    def __init__(self, n): self._n = n
    def json(self): return {"data": [{"status": "ok", "id": f"t{i}"} for i in range(self._n)]}

def test_notif_rules(client, riya, admin, monkeypatch):
    sent = []
    monkeypatch.setattr(push.httpx, "post", lambda url, json, **k: (sent.extend(json), R(len(json)))[1])
    db = SessionLocal()
    try:
        db.add(M.PushToken(user_id="usr_riya", token="ExponentPushToken[x]", provider="expo", platform="ios"))
        db.add(M.Conv(id="cv_nr1", group=False, members=["usr_riya", "u1"])); db.add(M.Conv(id="cv_nr2", group=True, members=["usr_riya", "u1", "u2"]))
        u = db.get(M.User, "usr_riya"); u.settings = {**(u.settings or {}), "quietHours": {"on": True, "from": _hour_now(), "to": (_hour_now() + 2) % 24, "tzOffsetMin": 0}}   # the window covers this hour and the next, so a test that starts at xx:59 stays inside it (a fixed 0-23 misses 23:00-23:59)
        db.commit()
    finally: db.close()
    push._send("usr_riya", "message", "Hi", "x", {"params": {"id": "cv_nr1"}}); assert not sent  # quiet hours
    assert client.put("/me/notif-rules", json={"priority": ["u1"], "mentionOnly": ["cv_nr2"],
                                               "sound": {"scope": "contact", "id": "u1", "sound": "chime", "vibration": "pulse"}}, headers=riya).status_code == 200
    push._send("usr_riya", "message", "Hi", "x", {"params": {"id": "cv_nr1"}})
    assert len(sent) == 1 and sent[0]["data"]["sound"] == "chime" and sent[0]["data"]["vibration"] == "pulse"  # VIP broke through
    db = SessionLocal(); u = db.get(M.User, "usr_riya"); u.settings = {**u.settings, "quietHours": {"on": False}}; db.commit(); db.close()
    push._send("usr_riya", "message", "grp", "x", {"params": {"id": "cv_nr2"}}); assert len(sent) == 1  # mention-only group
    push._send("usr_riya", "mention", "@you", "x", {"params": {"id": "cv_nr2"}}); assert len(sent) == 2
    client.put("/me/notif-rules", json={"digest": {"on": True, "everyMin": 30}}, headers=riya)
    push._send("usr_riya", "like", "Asha liked your Drop", "", {}, module="social"); assert len(sent) == 2  # held for digest
    db = SessionLocal()
    try:
        r = db.get(M.KV, ("notif_digest", "usr_riya")); db.merge(M.KV(ns="notif_digest", key="usr_riya", value={**r.value, "since": 0})); db.commit()
        monkeypatch.setattr(push, "SYNC", True); assert NR.digest_due(db) == 1
    finally: db.close()
    assert sent[-1]["title"] == "1 updates on Glow"
    client.put("/admin/catalog10k/switch", json={"changes": [{"key": "M024.A03", "app": "global", "on": False}]}, headers=admin)
    assert client.put("/me/notif-rules", json={"priority": []}, headers=riya).status_code == 403


def test_held_pushes_are_read_in_pages_and_everybody_has_a_turn(client):
    from app import models as M, notif_rules as NR
    from app.db import SessionLocal
    ns = "pages_test"; seen = []
    with SessionLocal() as db: db.add_all([M.KV(ns=ns, key=f"k{i}", value={"items": ["a"] * (i != 2)}) for i in range(5)]); db.commit()
    try:
        with SessionLocal() as db:
            for rows, _ in NR._pages(db, ns, NR.func.json_array_length(M.KV.value["items"]) > 0, size=2, seconds=-1): seen += [r.key for r in rows]
            assert seen == ["k0", "k1"]                                            # no time left: stops after a page
            for rows, _ in NR._pages(db, ns, size=2): seen += [r.key for r in rows]
            assert seen == ["k0", "k1", "k2", "k3", "k4"]                         # and goes on from there
            assert [r.key for rows, _ in NR._pages(db, ns, size=2) for r in rows] == ["k0", "k1", "k2", "k3", "k4"]; db.rollback()
    finally:
        with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns == ns).delete(); db.commit()


def test_one_broken_row_does_not_stop_the_digest(client, monkeypatch):
    from app import models as M, notif_rules as NR, push
    from app.db import SessionLocal
    from app.models import now_ms
    got = []; monkeypatch.setattr(push, "queue", lambda uid, *a, **k: got.append(uid)); ids = [f"usr_dg_{i}" for i in range(3)]
    with SessionLocal() as db:
        for i, uid in enumerate(ids): db.merge(M.User(id=uid, email=f"{uid}@example.com", handle=f"@dg{i}", name=f"D{i}", password_hash="x"))
        db.flush(); old = now_ms() - 3 * 86_400_000
        db.add_all([M.KV(ns="notif_digest", key=ids[0], value={"items": "not a list", "since": old}),
                    M.KV(ns="notif_digest", key=ids[1], value={"items": ["a"], "since": "not a number"}),
                    M.KV(ns="notif_digest", key=ids[2], value={"items": ["a"], "since": old})]); db.commit()
    try:
        monkeypatch.setattr("app.routes_wellbeing.quiet_now", lambda db, u: False)
        with SessionLocal() as db: NR.digest_due(db)
        assert [x for x in got if x in ids] == [ids[2]]
    finally:
        with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns == "notif_digest", M.KV.key.in_(ids)).delete(); db.query(M.User).filter(M.User.id.in_(ids)).delete(); db.commit()
