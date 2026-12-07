"""R90 Admin Academy: lessons the admin writes, a check per lesson, progress, mandatory per role, a changed lesson needs redoing."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login

LESSON = {"title": "Reviewing reports", "body": "Read the report, look at the post, decide; write a reason every time.", "page": "reports",
          "roles": ["moderator"], "questions": [{"q": "Must you write a reason?", "options": ["Yes", "No"], "answer": 0},
                                                {"q": "Where do reports live?", "options": ["Reports", "Money", "Themes"], "answer": 0}]}


def mod(client):
    db = SessionLocal(); u = db.get(M.User, "u5"); u.role = "moderator"; db.commit(); email = u.email; db.close()
    return login(client, email)


def test_write_publish_take_and_redo(client, admin, riya):
    m = mod(client)
    assert client.put("/admin/academy/lessons/reports-101", json=LESSON, headers=m).status_code == 403            # moderators don't write lessons
    assert client.put("/admin/academy/lessons/Bad Id", json=LESSON, headers=admin).status_code in (400, 404)
    assert client.put("/admin/academy/lessons/reports-101", json={**LESSON, "roles": ["king"]}, headers=admin).status_code == 400
    bad = {**LESSON, "questions": [{"q": "Pick", "options": ["a", "b"], "answer": 3}]}
    assert client.put("/admin/academy/lessons/reports-101", json=bad, headers=admin).status_code == 400
    d = client.put("/admin/academy/lessons/reports-101", json=LESSON, headers=admin).json(); assert d["version"] == 1 and not d["published"]
    assert client.get("/admin/academy/lessons/reports-101", headers=m).status_code == 404                        # a draft is the editors' only
    assert client.get("/admin/academy/lessons", headers=riya).status_code == 403                                 # members never
    client.put("/admin/academy/lessons/reports-101", json={**LESSON, "published": True}, headers=admin)
    one = client.get("/admin/academy/lessons/reports-101", headers=m).json()
    assert one["status"] == "todo" and all("answer" not in q for q in one["questions"])                          # answers never shown to the learner
    ls = client.get("/admin/academy/lessons", headers=m).json(); assert ls["mandatoryLeft"] == 1 and ls["items"][0]["mandatory"]
    assert client.post("/admin/academy/lessons/reports-101/check", json={"answers": [0]}, headers=m).status_code == 400
    r = client.post("/admin/academy/lessons/reports-101/check", json={"answers": [1, 0]}, headers=m).json(); assert not r["passed"] and r["score"] == 1 and "wrong" not in r
    assert client.post("/admin/academy/lessons/reports-101/check", json={"answers": [0, 0]}, headers=m).json()["passed"]
    assert client.get("/admin/academy/lessons", headers=m).json()["mandatoryLeft"] == 0
    p = {x["handle"]: x for x in client.get("/admin/academy/progress", headers=admin).json()["staff"]}
    me = next(x for x in p.values() if x["role"] == "moderator"); assert me["done"] == 1 and me["left"] == []
    client.put("/admin/academy/lessons/reports-101", json={**LESSON, "published": True, "title": "Renamed"}, headers=admin)   # title only: no new version
    assert client.get("/admin/academy/lessons/reports-101", headers=m).json()["status"] == "done"
    client.put("/admin/academy/lessons/reports-101", json={**LESSON, "published": True, "body": LESSON["body"] + " Changed."}, headers=admin)
    assert client.get("/admin/academy/lessons/reports-101", headers=m).json()["status"] == "redo"                # changed: do it again
    assert client.get("/admin/academy/lessons", headers=m).json()["mandatoryLeft"] == 1


def test_progress_is_not_for_every_staff_member(client, admin):
    m = mod(client)
    assert client.get("/admin/academy/progress", headers=m).status_code == 403
    assert client.get("/admin/academy/lessons", headers=m).json()["seesProgress"] is False     # the page hides the button (vibeloop3 LOW)
    assert client.get("/admin/academy/lessons", headers=admin).json()["seesProgress"] is True
    from app.perms import STAFF_ROLES
    assert client.get("/admin/academy/lessons", headers=admin).json()["staffRoles"] == list(STAFF_ROLES)    # the editor's role boxes
    assert "staffRoles" not in client.get("/admin/academy/lessons", headers=m).json()


def test_tries_are_limited(client, admin):
    m = mod(client)
    client.put("/admin/academy/lessons/tries-1", json={**LESSON, "published": True}, headers=admin)
    codes = [client.post("/admin/academy/lessons/tries-1/check", json={"answers": [1, 1]}, headers=m).status_code for _ in range(6)]
    assert codes[:5] == [200] * 5 and codes[5] == 429
