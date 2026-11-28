# CAT10K M054.A09: feedback prompt — not in the first 14 days, once per 90 days, "not now" resets, staff see no names.
from app import models as M
from app.db import SessionLocal

def age(uid, days):
    db = SessionLocal(); u = db.get(M.User, uid); u.created_at = M.now_ms() - days * 86_400_000; db.commit(); db.close()

def test_feedback_prompt_rules(client, riya, admin):
    uid = client.get("/me", headers=riya).json()["id"]
    age(uid, 3)
    assert client.get("/feedback/due?app=glow", headers=riya).json() == {"due": False}
    age(uid, 30)
    assert client.get("/feedback/due?app=glow", headers=riya).json() == {"due": True}
    assert client.post("/feedback", headers=riya, json={"app": "glow", "score": 4, "note": "love the Fresh tab"}).status_code == 200
    assert client.get("/feedback/due?app=glow", headers=riya).json() == {"due": False}
    assert client.get("/feedback/due?app=hush", headers=riya).json() == {"due": True}      # per app
    s = client.get("/admin/feedback", headers=admin).json()
    assert s["count"] >= 1 and s["notes"][0]["note"] == "love the Fresh tab" and "user" not in s["notes"][0]
    assert client.get("/admin/feedback", headers=riya).status_code == 403
