"""R78 Assessment Centre (vibeloop8): OFF, adults only, server-scored, answers never sent, one open attempt, results private unless shown."""
from tests.conftest import login
from app.db import SessionLocal
from app import models as M


def u(c, i): return login(c, f"{i}@demo.vibeloop.app")


def on(c, admin, limits=None):
    body = {"features": {"assessments": True}, "defaults": {"glow": {"r78": {"assessments": True}}}}
    if limits: body["limits"] = limits
    r = c.put("/admin/config/base", headers=admin, json=body); assert r.status_code == 200, r.text


def bank(c, admin, n=4, area="logic", level=1):
    ids = []
    for i in range(n):
        x = c.post("/admin/assessments/items", headers=admin, json={"area": area, "level": level, "question": f"What is {i} + 1 ?", "options": [str(i), str(i + 1), str(i + 2)], "answer": 1})
        assert x.status_code == 200, x.text; assert "answer" not in x.json() and "enc:" not in x.text
        assert c.patch(f"/admin/assessments/items/{x.json()['id']}", headers=admin, json={"active": True}).json()["active"]; ids.append(x.json()["id"])
    return ids


def test_off_by_default_404_before_the_body(client, admin, dated):
    h = u(client, "u1")
    assert client.get("/assessments", headers=h).status_code == 404
    assert client.post("/assessments/start", headers=h, json={}).status_code == 404          # not a 422 showing the shape
    assert client.get("/me/assessments", headers=h).status_code == 404


def test_adults_only(client, admin):
    on(client, admin, {"assessmentQuestions": 3}); bank(client, admin, 3)
    h = u(client, "u1")                                    # no date of birth (no 'dated' fixture): not known to be an adult
    assert client.post("/assessments/start", headers=h, json={"area": "logic", "level": 1}).status_code == 403


def test_take_a_test_scored_by_the_server(client, admin, dated):
    on(client, admin, {"assessmentQuestions": 3}); bank(client, admin, 4)
    h = u(client, "u1")
    s = client.post("/assessments/start", headers=h, json={"area": "logic", "level": 1}); assert s.status_code == 200, s.text
    t = s.json(); assert 0 < t["leftMs"] <= 30 * 60_000 and len(t["items"]) == 3 and all("answer" not in x for x in t["items"]) and t["score"] is None
    assert client.post("/assessments/start", headers=h, json={"area": "logic", "level": 1}).status_code == 409      # one open at a time
    client.post(f"/assessments/{t['id']}/answer", headers=h, json={"itemId": t["items"][0]["id"], "pick": 0})
    c = client.get("/assessments", headers=h).json()["current"]; assert [x["id"] for x in c["items"]] == [x["id"] for x in t["items"]] and c["items"][0]["pick"] == 0 and "answer" not in str(c)      # the app was closed: it goes on
    for k, x in enumerate(t["items"]): client.post(f"/assessments/{t['id']}/answer", headers=h, json={"itemId": x["id"], "pick": 1 if k < 2 else 0})
    assert client.post(f"/assessments/{t['id']}/answer", headers=h, json={"itemId": "aq_nope", "pick": 1}).status_code == 404
    r = client.post(f"/assessments/{t['id']}/finish", headers=h).json(); assert r["score"] == 67 and r["shown"] is False
    assert "not a verification" in r["label"]
    assert client.post(f"/assessments/{t['id']}/answer", headers=h, json={"itemId": t["items"][2]["id"], "pick": 1}).status_code == 409   # no changing after
    assert client.post("/assessments/start", headers=h, json={"area": "logic", "level": 1}).status_code == 429      # retake later
    other = u(client, "u3")
    assert client.post(f"/assessments/{t['id']}/finish", headers=other).status_code in (403, 404)                      # someone else's test


def test_private_until_shown(client, admin, dated):
    on(client, admin, {"assessmentQuestions": 3}); bank(client, admin, 3)
    h = u(client, "u1"); t = client.post("/assessments/start", headers=h, json={"area": "logic", "level": 1}).json()
    from app.assessments import shown_results
    assert client.put(f"/me/assessments/{t['id']}/shown", headers=h, json={"shown": True}).status_code == 409        # not finished
    client.post(f"/assessments/{t['id']}/finish", headers=h)
    with SessionLocal() as db: uid = db.scalar(__import__("sqlalchemy").select(M.User.id).where(M.User.email == "u1@demo.vibeloop.app"))
    with SessionLocal() as db: assert shown_results(db, uid) == {}
    assert client.put(f"/me/assessments/{t['id']}/shown", headers=h, json={"shown": True}).json()["shown"]
    with SessionLocal() as db: assert len(shown_results(db, uid)[uid]) == 1


def test_not_ready_and_expired(client, admin, dated):
    on(client, admin, {"assessmentQuestions": 3}); bank(client, admin, 2, area="job", level=2)
    h = u(client, "u1")
    assert client.post("/assessments/start", headers=h, json={"area": "job", "level": 2}).status_code == 409          # only 2 published
    bank(client, admin, 3, area="language", level=1)
    t = client.post("/assessments/start", headers=h, json={"area": "language", "level": 1}).json()
    from app.assessments import AssessmentAttempt
    with SessionLocal() as db: a = db.get(AssessmentAttempt, t["id"]); a.expires_at = M.now_ms() - 1; db.commit()
    assert client.post(f"/assessments/{t['id']}/answer", headers=h, json={"itemId": t["items"][0]["id"], "pick": 1}).status_code == 409
    assert client.get("/me/assessments", headers=h).json()["items"][0]["score"] == 0


def test_staff_only_and_checked(client, admin, dated):
    h = u(client, "u1")
    assert client.post("/admin/assessments/items", headers=h, json={"area": "logic", "level": 1, "question": "Is this staff?", "options": ["a", "b"], "answer": 0}).status_code in (401, 403)
    assert client.post("/admin/assessments/items", headers=admin, json={"area": "logic", "level": 1, "question": "Two same", "options": ["a", "A"], "answer": 0}).status_code == 422
    assert client.post("/admin/assessments/items", headers=admin, json={"area": "logic", "level": 1, "question": "Out of range", "options": ["a", "b"], "answer": 3}).status_code == 422


def test_own_settings_never_raise_a_rate_limit(client, admin):
    """vibeloop2: limits come from the admin layers only; a person's own settings can't lift them."""
    from app.ratelimit import admin_limits
    with SessionLocal() as db:
        me = db.get(M.User, "usr_riya"); me.settings = {**(me.settings or {}), "limits": {"edgeRatePerUser10m": 100000, "reactRatePerUser10m": 100000}}; db.commit()
        assert admin_limits(db, "edge", me)[0] == 300 and admin_limits(db, "react", me)[0] == 300


def test_answers_are_encrypted_and_survive_a_jwt_secret_change(client, admin, dated, monkeypatch):
    """vibeloop2 M1: the key is MASTER_KEY (rotated with re-encryption by the R97 job), not JWT_SECRET (rotated after a token leak)."""
    on(client, admin, {"assessmentQuestions": 3}); ids = bank(client, admin, 3, area="knowledge", level=3)
    from app.assessments import AssessmentItem
    from app.crypto_store import PREFIX
    with SessionLocal() as db: assert all(db.get(AssessmentItem, i).answer_enc.startswith(PREFIX) for i in ids)
    import app.config as C; monkeypatch.setattr(C, "JWT_SECRET", "rotated-after-a-leak-" + "x" * 40)
    h = u(client, "u1"); t = client.post("/assessments/start", headers=h, json={"area": "knowledge", "level": 3}).json()
    assert client.post(f"/assessments/{t['id']}/answer", headers=h, json={"itemId": t["items"][0]["id"], "pick": 5}).status_code == 422   # 3 options
    for x in t["items"]: client.post(f"/assessments/{t['id']}/answer", headers=h, json={"itemId": x["id"], "pick": 1})
    assert client.post(f"/assessments/{t['id']}/finish", headers=h).json()["score"] == 100


def test_attempts_go_with_the_account():
    from app import erase_extra as E
    from app.routes_trust import _user_fk_columns
    assert ("assessment_attempts", "user_id") in _user_fk_columns() and ("assessment_attempts", "user_id") not in E.TABLES   # the users-FK sweep deletes them; listed twice it ran twice (FULL r213)


def test_an_employer_sees_only_what_the_person_shows(client, admin, dated):
    on(client, admin, {"assessmentQuestions": 3}); bank(client, admin, 3); client.put("/admin/config/base", headers=admin, json={"features": {"assessments": True, "jobs": True}, "defaults": {"glow": {"r78": {"assessments": True}}}, "limits": {"assessmentQuestions": 3}})
    h, boss = u(client, "u1"), u(client, "u3"); t = client.post("/assessments/start", headers=h, json={"area": "logic", "level": 1}).json(); client.post(f"/assessments/{t['id']}/finish", headers=h)
    j = client.post("/jobs", headers=boss, json={"title": "Shop helper", "open": True}).json()["id"]; client.post(f"/jobs/{j}/apply", headers=h, json={})
    tests = lambda: client.get(f"/jobs/{j}/applications", headers=boss).json()["items"][0]["tests"]  # noqa: E731
    assert tests() == []; client.put(f"/me/assessments/{t['id']}/shown", headers=h, json={"shown": True}); assert [x["area"] for x in tests()] == ["logic"]


def test_one_test_is_in_one_language(client, admin, dated):
    from app.assessments import AssessmentAttempt, AssessmentItem
    on(client, admin, {"assessmentQuestions": 3}); area = {"area": "job", "level": 5}
    ta = set(bank(client, admin, 2, **area)); h = u(client, "u2")
    with SessionLocal() as db:
        for i in ta: db.get(AssessmentItem, i).lang = "ta"
        db.commit()
    en = set(bank(client, admin, 2, **area))
    level = lambda: next(x for x in client.get("/assessments", headers=h).json()["areas"] if x["area"] == "job")["levels"][4]["open"]  # noqa: E731
    assert not level() and client.post("/assessments/start", headers=h, json=area).status_code == 409      # four questions, but only two in each language
    en |= set(bank(client, admin, 1, **area)); assert level()
    t = client.post("/assessments/start", headers=h, json={**area, "lang": "ta"}).json(); assert {i["id"] for i in t["items"]} == en      # not enough in Tamil: English
    client.post(f"/assessments/{t['id']}/finish", headers=h)
    with SessionLocal() as db: db.get(AssessmentAttempt, t["id"]).finished_at = 1; db.get(AssessmentItem, next(iter(en))).lang = "ta"; db.commit()
    t = client.post("/assessments/start", headers=h, json={**area, "lang": "ta-IN"}).json(); assert len(t["items"]) == 3 and not {i["id"] for i in t["items"]} <= en
