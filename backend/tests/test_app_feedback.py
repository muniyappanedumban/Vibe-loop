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

def test_post_media_alt_text(client, riya):
    """CAT10K M050.A09: a description per photo is stored with the post's media and returned to readers."""
    from tests.test_v6 import upload_png
    a, b = upload_png(client, riya), upload_png(client, riya)
    r = client.post("/posts", headers=riya, json={"kind": "photo", "text": "chai time", "media": [{"url": a, "alt": "  Two friends   sharing chai "}, {"url": b}]})
    assert r.status_code == 200, r.text
    m = client.get(f"/posts/{r.json()['id']}", headers=riya).json()["media"]
    assert m[0]["alt"] == "Two friends sharing chai" and "alt" not in m[1]

def test_public_retention_view(client, admin):
    client.put("/admin/retention/policy", headers=admin, json={"searchHistoryDays": 90, "scheduled": True})
    r = client.get("/retention/policy").json()
    hist = next(i for i in r["items"] if i["what"] == "Your search history")
    assert hist == {"what": "Your search history", "days": 90, "text": "Deleted after 90 days"} and r["dataRequestDays"] >= 1
