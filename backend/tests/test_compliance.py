"""EM-02-029: compliance overview — counts only, RBAC, attention flags."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login


def test_overview_counts_and_flags(client, admin, riya):
    assert client.get("/admin/compliance/overview", headers=riya).status_code == 403
    with SessionLocal() as db:
        db.add(M.PrivacyRequest(user_id="u4", kind="access", status="pending", at=M.now_ms() - 40 * 86_400_000)); db.commit()
    client.post("/speakup", headers=riya, json={"category": "grievance", "details": "Grievance about a post"})
    r = client.get("/admin/compliance/overview", headers=admin).json()
    assert r["privacy"]["pending"] >= 1 and r["privacy"]["overdue"] >= 1
    assert r["grievance"]["open"] >= 1 and set(r["consent"]["documents"]) == set(__import__("app.consents", fromlist=["DOCS"]).DOCS)  # from the registry: new consents (e.g. voice, #401) don't break it
    assert "staffWithout2fa" in r["security"] and set(r["legal"]) >= {"terms", "privacy", "act"}
    assert any("older than 30 days" in f for f in r["attention"])
    assert "riya" not in str(r)
