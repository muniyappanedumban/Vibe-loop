from app import push, notif_rules as NR, models as M
from app.db import SessionLocal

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
        u = db.get(M.User, "usr_riya"); u.settings = {**(u.settings or {}), "quietHours": {"on": True, "from": 0, "to": 23, "tzOffsetMin": 0}}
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
