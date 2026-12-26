"""Is this person in the group: one place, asked of the owner's own table, a no for what isn't there, out at once, and no query while nobody uses it (17 Dec, module 52)."""
import pytest
from sqlalchemy import delete, event
from app import access as AC, feature_center as FC, models as M, people_groups as PG
from app.config_resolver import BASE
from app.db import SessionLocal, engine
from app.kvutil import kv_put

IN: dict[str, list[str]] = {}; ASKED: list[str] = []

@pytest.fixture(autouse=True)
def club(client, monkeypatch):
    from app.cache import cache
    IN.clear(); ASKED.clear()
    def of(db, uid): ASKED.append(uid); return IN.get(uid, [])
    monkeypatch.setitem(PG.KINDS, "club", ("Clubs", of, lambda db, q: [{"id": "red", "name": "Red club"}])); monkeypatch.setitem(BASE["features"], "access_v2", True)
    with SessionLocal() as db: db.execute(delete(AC.AccessGrant)); db.execute(delete(M.KV).where(M.KV.ns == "access_groups")); db.commit()
    cache.clear()

def grant(client, admin, key, feature="moodTimeline", model="free", **k): return client.post("/admin/access/grants", headers=admin, json={"subject": "group", "subjectId": key, "feature": feature, "model": model, "reason": "for the test", **k})
def has(feature="moodTimeline"):
    from app.realtime import feature as f
    with SessionLocal() as db: return f(db, db.get(M.User, "usr_riya"), feature) is True
def rule(feature="moodTimeline"):
    with SessionLocal() as db: return AC.ruling(db, db.get(M.User, "usr_riya"), feature)


def test_yes_no_and_everybody_of_a_kind(client):
    IN["usr_riya"] = ["red"]
    with SessionLocal() as db:
        assert PG.in_group(db, "usr_riya", "club:red") and PG.in_group(db, "usr_riya", "club:*") and not PG.in_group(db, "usr_riya", "club:blue") and not PG.in_group(db, "usr_dev", "club:*")
        for bad in ("", "red", "club", "club:", "nokind:red", "club:a b", "club:" + "x" * 41, "CLUB:red", "club:red\n"): assert not PG.in_group(db, "usr_riya", bad) and not PG.valid(bad), bad
        assert not PG.in_group(db, None, "club:red")

def test_each_kind_is_read_once(client):
    IN["usr_riya"] = ["red"]
    with SessionLocal() as db: assert PG.any_of(db, "usr_riya", ["club:red", "club:blue", "club:*", "nokind:1"]) == {"club:red", "club:*"} and ASKED == ["usr_riya"]

def test_the_kinds_that_are_there(client):
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); role = u.role; u.role = "creator"; kv_put(db, "access_groups", "usr_riya", {"groups": ["doctors"]}); now = M.now_ms()
        for p, st, end in (("plan_a", "active", now + 9_999_999), ("plan_b", "active", now - 1), ("plan_c", "cancelled", now + 9_999_999)): db.add(M.Subscription(user_id="usr_riya", plan_id=p, status=st, renews_at=end, order_id="o"))
        db.flush(); assert PG.any_of(db, "usr_riya", ["creator:*", "plan:plan_a", "plan:plan_b", "plan:plan_c", "list:doctors", "list:nurses"]) == {"creator:*", "plan:plan_a", "list:doctors"}
        assert {"creator:*", "plan:plan_a", "list:doctors"} <= set(PG.mine(db, "usr_riya")); u.role = role; db.rollback()

def test_two_owners_cannot_take_one_kind():
    with pytest.raises(ValueError): PG.register("creator", "Other", lambda db, uid: [])
    with pytest.raises(ValueError): PG.register("Bad kind", "x", lambda db, uid: [])

def test_a_switch_for_a_group_and_out_at_once(client, admin, monkeypatch):
    """Half a minute of cache stays ON here: the rule may be cached, who is in the group not."""
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 30); monkeypatch.setitem(BASE["features"], "moodTimeline", False)
    assert not has(); assert grant(client, admin, "club:red").status_code == 200; assert not has()
    IN["usr_riya"] = ["red"]; assert has() and rule(); IN["usr_riya"] = []; assert not has() and rule() is None

def test_a_rule_about_the_person_counts_before_the_group(client, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "moodTimeline", True); IN["usr_riya"] = ["red", "blue"]
    assert has(); grant(client, admin, "club:red"); grant(client, admin, "club:blue", model="denied"); assert not has()      # between groups a refusal counts
    r = client.post("/admin/access/grants", headers=admin, json={"subject": "user", "subjectId": "usr_riya", "feature": "moodTimeline", "model": "free", "reason": "for the test"}); assert r.status_code == 200 and has() and rule().subject == "user"

def test_start_and_end(client, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "moodTimeline", False); IN["usr_riya"] = ["red"]; now = M.now_ms()
    assert grant(client, admin, "club:red", startAt=now + 60_000).status_code == 200 and not has()
    with SessionLocal() as db: db.add(AC.AccessGrant(subject="group", subject_id="club:red", feature="moodTimeline", model="free", start_at=now - 9, end_at=now - 1, reason="over", by_admin="x")); db.commit(); FC.forget("x")
    assert not has()

def test_nobody_gives_to_a_group_they_are_in_or_that_is_not_there(client, admin):
    assert grant(client, admin, "nokind:red").status_code == 400 and grant(client, admin, "club:a b").status_code == 400
    IN[client.get("/me", headers=admin).json()["id"]] = ["red"]; assert grant(client, admin, "club:red").status_code == 403

def test_no_question_while_no_rule_names_a_group(client, admin, riya):
    n = []; hit = lambda *a: n.append(a[2])      # noqa: E731
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.id; event.listen(engine, "before_cursor_execute", hit)
        try: AC.ruling(db, u, "moodTimeline")
        finally: event.remove(engine, "before_cursor_execute", hit)
    assert not ASKED and not [q for q in n if "subscriptions" in q]; client.get("/app-config", headers=riya); assert not ASKED

def test_the_pickers_are_for_staff(client, admin, riya):
    assert client.get("/admin/people-groups", headers=riya).status_code == 403 and "club" in [x["kind"] for x in client.get("/admin/people-groups", headers=admin).json()["items"]]
    assert client.get("/admin/people-groups/club?q=r", headers=admin).json()["items"] == [{"id": "red", "name": "Red club"}] and client.get("/admin/people-groups/nokind", headers=admin).status_code == 404
    assert client.get("/admin/people-groups/list", headers=admin).json()["items"] == []
    assert client.get("/admin/people-groups?keys=club:red,club:gone,club:*,x", headers=admin).json()["names"] == {"club:red": "Red club"}
    with SessionLocal() as db:
        db.add_all([M.KV(ns="access_groups", key="pg_a", value={"groups": ["doctors", "testers"]}), M.KV(ns="access_groups", key="pg_b", value={"groups": ["doctors"]}), M.KV(ns="access_groups", key="pg_c", value={})]); db.commit()
    try: assert [[x["id"] for x in client.get(f"/admin/people-groups/list?q={q}", headers=admin).json()["items"]] for q in ("", "doc")] == [["doctors", "testers"], ["doctors"]]
    finally:
        with SessionLocal() as db:
            for k in ("pg_a", "pg_b", "pg_c"): db.delete(db.get(M.KV, ("access_groups", k)))
            db.commit()
