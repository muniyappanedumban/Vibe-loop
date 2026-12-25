"""26 Dec UX gaps, lane 2 (owner: build all, smoother everywhere): the server parts. Each is behind its own switch, OFF: closed = 404 "Not available"."""
from app import models as M
from app.db import SessionLocal


def on(client, admin, *keys):
    r = client.put("/admin/config/base", headers=admin, json={"features": {k: True for k in keys}}); assert r.status_code == 200, r.text


def test_switches_are_off_and_close_their_routes(client, riya):
    from app.config_resolver import BASE
    for k in ("pastAnnouncements", "maintenanceHeadsUp", "standingWhatWorks", "ticketPhotos", "feedbackAnytime", "consentHistory", "activityChanges",
              "actingAsChip", "avatarFallback", "formResume", "publishFinalCheck", "postDidntGo"):
        assert BASE["features"][k] is False, k
    assert client.get("/announcements/past", headers=riya).status_code == 404
    assert client.post("/feedback/anytime", headers=riya, json={"score": 4}).status_code == 404
    assert client.get("/me/consents/history", headers=riya).status_code == 404
    assert client.get("/me/posts/didnt-go", headers=riya).status_code == 404
    assert client.post("/me/posts/p_x/try-again", headers=riya).status_code == 404
    assert "limits" not in client.get("/me/standing", headers=riya).json()


def test_past_announcements_list_what_i_saw(client, riya, admin):
    on(client, admin, "pastAnnouncements")
    r = client.post("/admin/announcements/gated", headers=admin, json={"title": "Safer sign-in", "body": "Turn on two-step.", "priority": "security", "triggers": ["launch"]})
    assert r.status_code == 200, r.text; aid = r.json()["id"]
    items = client.get("/announcements/past", headers=riya).json()["items"]
    mine = [x for x in items if x["id"] == aid]; assert mine and mine[0]["seen"] is None      # meant for me now, not answered yet
    assert client.post(f"/announcements/{aid}/ack", headers=riya, json={"version": 1, "deviceId": "dev-12345678", "action": "dismiss"}).json()["counted"]
    x = next(x for x in client.get("/announcements/past", headers=riya).json()["items"] if x["id"] == aid)
    assert x["seen"]["action"] == "dismiss" and x["seen"]["version"] == 1 and not x["seen"]["older"] and x["title"] == "Safer sign-in"


def test_planned_work_changes_nothing_before_it_starts(client, admin):
    from app import service_status
    soon = M.now_ms() + 3_600_000
    bad = client.put("/admin/status/notices", headers=admin, json=[{"title": "Planned work", "level": "outage", "startsAt": soon, "until": soon - 1}])
    assert bad.status_code == 400
    ok = client.put("/admin/status/notices", headers=admin, json=[{"title": "Planned work", "body": "Calls pause for 20 minutes.", "level": "outage", "part": "calls", "startsAt": soon, "until": soon + 1_200_000}])
    assert ok.status_code == 200, ok.text
    service_status._cache.update(at=0.0, v=None)
    r = client.get("/status/public").json()
    assert r["overall"] == "operational" and r["parts"]["calls"] == "operational" and r["notices"][0]["startsAt"] == soon
    client.put("/admin/status/notices", headers=admin, json=[{"title": "Now", "level": "degraded", "part": "calls", "startsAt": M.now_ms() - 1000}])
    service_status._cache.update(at=0.0, v=None)
    assert client.get("/status/public").json()["parts"]["calls"] == "degraded"
    client.put("/admin/status/notices", headers=admin, json=[]); service_status._cache.update(at=0.0, v=None)


def test_standing_says_what_still_works(client, riya, admin):
    on(client, admin, "standingWhatWorks")
    assert client.get("/me/standing", headers=riya).json()["limits"] is None
    until = M.now_ms() + 3_600_000
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.settings = {**(u.settings or {}), "restrictedUntil": until}; db.commit()
    lim = client.get("/me/standing", headers=riya).json()["limits"]
    assert lim["kind"] == "limited" and lim["until"] == until and "posts" in lim["paused"] and "messages" in lim["paused"] and "browse" in lim["works"]


def test_feedback_any_time_lands_with_the_others(client, riya, admin):
    from app import routes_app_feedback as F
    on(client, admin, "feedbackAnytime")
    give = lambda **k: client.post("/feedback/anytime", headers=riya, json=k)  # noqa: E731
    assert give(score=6).status_code == 422 and give(note="no score").status_code == 422
    r = give(app="hush", score=5, note=" the new chat list "); assert r.status_code == 200 and r.json()["left"] == F.ANY_MAX - 1
    for _ in range(F.ANY_MAX - 1): assert give(score=3).status_code == 200
    assert give(score=3).status_code == 429
    s = client.get("/admin/feedback", headers=admin).json(); assert s["count"] == F.ANY_MAX and any(n["note"] == "the new chat list" for n in s["notes"])
    with SessionLocal() as db:
        assert db.get(M.KV, (F.LAST, "usr_riya:hush")) is None      # the survey still asks at its own time
    assert client.post("/feedback", headers=riya, json={"app": "hush", "score": 4}).status_code in (200, 403, 404)


def test_consent_history_has_every_version(client, riya, admin):
    on(client, admin, "consentHistory")
    v = client.get("/legal/versions").json()["marketing"]
    for yes in (True, False, True): assert client.post("/me/consents", headers=riya, json={"document": "marketing", "version": v, "accepted": yes}).status_code == 200
    items = [x for x in client.get("/me/consents/history", headers=riya).json()["items"] if x["document"] == "marketing"]
    assert [x["accepted"] for x in items[:3]] == [True, False, True] and all(x["version"] == v and x["at"] for x in items)


def test_activity_lists_profile_and_settings_changes(client, riya, admin):
    on(client, admin, "activityChanges")
    ev = lambda: [e for e in client.get("/me/security-events", headers=riya).json()["items"] if e["kind"] in ("profile_change", "settings_change")]  # noqa: E731
    assert client.patch("/me/profile", headers=riya, json={"name": "Riya S"}).status_code == 200
    assert [e["detail"] for e in ev()] == ["name"]
    assert client.patch("/me/profile", headers=riya, json={"social_bio": "chai and code"}).status_code == 200
    assert [e["detail"] for e in ev()] == ["bio,name"]                      # one line for saves close together
    assert client.patch("/me/profile", headers=riya, json={"name": "Riya S"}).status_code == 200
    assert [e["detail"] for e in ev()] == ["bio,name"]                      # nothing changed: nothing new
    st = client.get("/me/security-events", headers=riya).json()["items"]; assert "Riya S" not in str(st) and "chai" not in str(st)      # never the values
    assert client.put("/settings", headers=riya, json={"lang": "ta"}).status_code == 200
    assert ev()[0]["kind"] == "settings_change" and ev()[0]["detail"] == "language"


def test_a_planned_post_that_failed_shows_and_can_go_now(client, riya, admin):
    from app import routes_schedule as RS
    on(client, admin, "postDidntGo")
    with SessionLocal() as db:
        p = M.Post(id="p_stuck1", author_id="usr_riya", kind="thought", text="Diwali sale opens", hue=200, publish_at=M.now_ms() + 600_000, at=M.now_ms())
        db.add(p); db.add(M.KV(ns=RS.FAILED_NS, key="p_stuck1", value={"at": M.now_ms(), "n": 2})); db.commit()
    items = client.get("/me/posts/didnt-go", headers=riya).json()["items"]
    assert [(x["id"], x["why"], x["tries"]) for x in items] == [("p_stuck1", "publish", 2)]
    assert client.get("/me/posts/didnt-go", headers=admin).json()["items"] == []          # only the author's own
    assert client.post("/me/posts/p_stuck1/try-again", headers=admin).status_code == 404
    r = client.post("/me/posts/p_stuck1/try-again", headers=riya); assert r.status_code == 200, r.text
    assert r.json()["state"] == "live" and client.get("/me/posts/didnt-go", headers=riya).json()["items"] == []
    with SessionLocal() as db:
        assert db.get(M.Post, "p_stuck1").publish_at is None and db.get(M.KV, (RS.FAILED_NS, "p_stuck1")) is None


def test_a_failed_post_given_a_new_time_is_only_planned_again(client, riya, admin):
    from app import routes_schedule as RS
    on(client, admin, "postDidntGo")
    with SessionLocal() as db:
        db.add(M.Post(id="p_stuck2", author_id="usr_riya", kind="thought", text="Pongal hours", hue=200, publish_at=M.now_ms() + 600_000, at=M.now_ms()))
        db.add(M.KV(ns=RS.FAILED_NS, key="p_stuck2", value={"at": M.now_ms(), "n": 1})); db.commit()
    assert [x["id"] for x in client.get("/me/posts/didnt-go", headers=riya).json()["items"]] == ["p_stuck2"]
    r = client.patch("/posts/p_stuck2/schedule", headers=riya, json={"publishAt": M.now_ms() + 3 * 86_400_000}); assert r.status_code == 200, r.text
    assert client.get("/me/posts/didnt-go", headers=riya).json()["items"] == []
    with SessionLocal() as db: assert db.get(M.Post, "p_stuck2").publish_at > M.now_ms() + 2 * 86_400_000


def test_publish_loop_records_a_failure(client, riya, monkeypatch):
    from app import routes_schedule as RS
    with SessionLocal() as db:
        db.add(M.Post(id="p_stuck2", author_id="usr_riya", kind="thought", text="later", hue=10, publish_at=M.now_ms() - 1000, at=M.now_ms())); db.commit()
    def boom(db, p): raise RuntimeError("disk")
    monkeypatch.setattr(RS, "_opened", boom)
    with SessionLocal() as db: RS.publish_due(db)
    with SessionLocal() as db:
        assert db.get(M.KV, (RS.FAILED_NS, "p_stuck2")).value["n"] == 1 and db.get(M.Post, "p_stuck2").publish_at > M.now_ms()
