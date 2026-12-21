"""teacherCheck (OFF): a tutor asks, staff say yes or no on the check desk, people see it only where somebody teaches."""
import pytest
from sqlalchemy import select
from app import models as M, teacher_check as TC, trust as T
from app.config_resolver import BASE
from app.db import SessionLocal
from app.trust_models import TrustCheck, TrustDoc, TrustSeal
from tests.conftest import login
from tests.test_loop_sessions import body, put_rule
from tests.test_trust import accept, blob_dir, notice, on as trust_on, staff, upload  # noqa: F401

pytestmark = pytest.mark.usefixtures("dated", "blob_dir")

@pytest.fixture
def u1(client): return login(client, "u1@demo.vibeloop.app")

def test_off_and_nothing_to_see(client, admin, riya):
    assert BASE["features"]["teacherCheck"] is False
    trust_on(client, admin)
    assert client.get("/me/teacher-check", headers=riya).status_code == 404
    assert "teacher" not in [s["type"] for s in client.get("/trust/seals/catalogue").json()["seals"]]
    with SessionLocal() as db: db.add(d := TrustDoc(user_id="usr_riya", kind="teaching_paper", at=M.now_ms())); db.commit(); did = d.id
    assert client.post("/me/trust/checks", headers=riya, json={"kind": "teacher", "docs": [did], "consent": True, "noticeVersion": notice(client)}).status_code == 404

def test_ask_yes_shown_where_they_teach_and_taken_back(client, admin, riya, u1, staff):  # noqa: F811
    trust_on(client, admin, teacherCheck=True, skillSwap=True)
    assert put_rule(client, admin, "skillSwap", {"functions": {"video": True, "anyHost": True}}).status_code == 200
    sid = client.post("/loop-sessions", headers=riya, json=body()).json()["id"]
    client.post(f"/admin/loop-sessions/{sid}", headers=admin, json={"action": "approve", "reason": "looks fine"})
    host = lambda: client.get(f"/loop-sessions/{sid}", headers=u1).json()["host"]      # noqa: E731
    row = lambda: client.get("/loop-sessions?module=skillSwap&side=glow", headers=u1).json()["items"][0]["host"]      # noqa: E731
    assert "teacherChecked" not in host() and client.get("/me/teacher-check", headers=riya).json()["state"] == "none"
    paper = {"kind": "teaching_paper", "fields": {"name": "Riya", "school": "City College"}}
    assert client.post("/me/trust/docs", headers=riya, json=paper).status_code == 400                                   # a photo is a must
    pan = client.post("/me/trust/docs", headers=riya, json={"kind": "voter_id", "number": "ABC1234567", "fields": {"name": "Riya"}}).json()["id"]
    did = client.post("/me/trust/docs", headers=riya, json={**paper, "files": [upload(client, riya).json()["fileId"]]}).json()["id"]
    ask = lambda d: client.post("/me/trust/checks", headers=riya, json={"kind": "teacher", "docs": [d], "consent": True, "noticeVersion": notice(client)})      # noqa: E731
    assert ask(pan).status_code == 400
    k = ask(did); assert k.status_code == 200, k.text
    assert client.get("/me/teacher-check", headers=riya).json()["state"] == "in_review" and "teacherChecked" not in host()
    q = next(x for x in client.get("/admin/trust/queue", headers=staff).json()["items"] if x["id"] == k.json()["id"])
    assert client.post(f"/admin/trust/checks/{q['id']}/decide", headers=riya, json={"action": "approve", "seen": q["seen"]}).status_code == 403
    accept(client, staff, "usr_riya", did)
    assert client.post(f"/admin/trust/checks/{q['id']}/decide", headers=staff, json={"action": "approve", "seen": q["seen"]}).status_code == 200
    assert host()["teacherChecked"] is True and row()["teacherChecked"] is True and client.get("/me/teacher-check", headers=riya).json()["state"] == "checked"
    assert "school" not in str(host()) and "City College" not in client.get(f"/loop-sessions/{sid}", headers=u1).text
    with SessionLocal() as db: assert T.seals_for(db, ["usr_riya"], "glow") == {}                                         # never a seal beside the name elsewhere
    client.put("/me/trust/seals/teacher", headers=riya, json={"showGlow": False}); assert "teacherChecked" not in host()   # the tutor's own choice
    client.put("/me/trust/seals/teacher", headers=riya, json={"showGlow": True}); assert host()["teacherChecked"] is True
    trust_on(client, admin, teacherCheck=False, skillSwap=True); assert "teacherChecked" not in host()
    trust_on(client, admin, teacherCheck=True, skillSwap=True)
    assert client.post("/admin/trust/seals/usr_riya/teacher/revoke", headers=staff, json={"reason": "The paper was not theirs"}).status_code == 200
    assert "teacherChecked" not in host() and client.get("/me/teacher-check", headers=riya).json() == {"state": "refused", "reason": "The paper was not theirs"}

def test_it_never_costs_anything(client, admin, riya, monkeypatch):
    trust_on(client, admin, teacherCheck=True)
    monkeypatch.setattr(T, "_paid_order", lambda *a: pytest.fail("the teacher check asked for money"))
    with SessionLocal() as db:
        for m in (TrustCheck, TrustSeal, TrustDoc):
            for x in db.scalars(select(m).where(m.user_id == "usr_riya")): db.delete(x)
        db.add(d := TrustDoc(user_id="usr_riya", kind=TC.PAPER, at=M.now_ms())); db.commit(); did = d.id
    assert client.post("/me/trust/checks", headers=riya, json={"kind": "teacher", "docs": [did], "consent": True, "noticeVersion": notice(client)}).status_code == 200
