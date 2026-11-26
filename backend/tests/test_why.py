from app.db import SessionLocal
from app import models as M
from tests.conftest import login

H = 3_600_000


def _post(uid, interest="Cricket", age_h=0.5, audience="public"):
    db = SessionLocal(); p = M.Post(id=M.nid("p"), author_id=uid, kind="thought", text="hi", interest=interest, mood="Happy",
                                     at=M.now_ms() - int(age_h * H), audience=audience)
    db.add(p); db.commit(); i = p.id; db.close(); return i


def test_why_reasons_follow_dial_topic_fresh(client, riya):
    db = SessionLocal(); u = db.get(M.User, "usr_riya"); u.social = {**(u.social or {}), "interests": ["Cricket"]}; db.commit(); db.close()
    pid = _post("u1")                                  # riya follows u1 in the seed
    w = client.get(f"/posts/{pid}/why", headers=riya).json()
    codes = [d["code"] for d in w["details"]]
    assert {"relationship", "category", "recency"} <= set(codes) and w["boost"] is None
    assert "You picked Cricket as an interest" in w["reasons"] and any("posted" in r for r in w["reasons"])
    assert w["feedDial"]["text"].startswith("Your Feed Dial is balanced")
    client.put("/me/feed-dial", json={"friends": 0.9, "hype": 0.1}, headers=riya)
    w2 = client.get(f"/posts/{pid}/why", headers=riya).json()
    assert w2["feedDial"]["text"] == "Your Feed Dial favours people you know, kept calm" and w2["details"][0]["code"] == "relationship"


def test_why_never_exposes_integrity_signals(client, riya):
    pid = _post("u5", interest="Food")
    db = SessionLocal()
    for i in range(2): db.add(M.Report(reporter_id=f"u{i + 2}", target=pid, reason="spam", status="open"))
    db.commit(); db.close()
    w = client.get(f"/posts/{pid}/why", headers=riya).json()
    blob = str(w).lower()
    assert not any(x in blob for x in ("report", "spam", "safety", "integrity", "abuse", "weight"))


def test_why_discloses_boost(client, admin, riya):
    client.put("/admin/boosts/settings", json={"enabled": True}, headers=admin)
    pid = _post("u5", interest="Food")
    client.post("/admin/boosts/award", json={"targetKind": "post", "targetId": pid, "impressions": 10, "reason": "featured"}, headers=admin)
    w = client.get(f"/posts/{pid}/why", headers=riya).json()
    assert w["details"][0]["code"] == "boost" and w["boost"]["kind"] == "awarded" and "1.5×" in w["boost"]["note"]
    client.put("/me/feed-dial", json={"friends": 0.5, "hype": 0.5, "boosts": False}, headers=riya)
    assert client.get(f"/posts/{pid}/why", headers=riya).json()["boost"] is None   # boosts off for this viewer: none applied
