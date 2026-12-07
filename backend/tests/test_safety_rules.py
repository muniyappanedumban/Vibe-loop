"""R132 safety rules (screens 59-63): locked rules, stricter-only admin, the person told + warning n of 3, alerts with a reason to open, actions."""
import pytest
from app import models as M, safety_rules as SR
from app.config_resolver import BASE
from app.db import SessionLocal


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    monkeypatch.setattr(SR, "DETECTORS", [lambda text, media: "terrorism" if "BANNED-X" in text else ("adult_sexual" if "ADULT-X" in text else None)])


def on(monkeypatch):
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "safetyRules", True); cache.clear()


def post(client, h, text): return client.post("/posts", headers=h, json={"kind": "thought", "text": text})


def test_off_by_default_nothing_is_checked(client, riya):
    assert BASE["features"]["safetyRules"] is False
    r = post(client, riya, "BANNED-X"); assert r.status_code in (200, 201), r.text


def test_a_match_is_refused_told_and_alerted(client, riya, admin, monkeypatch):
    on(monkeypatch)
    r = post(client, riya, "hello ADULT-X")
    assert r.status_code == 403 and r.json()["detail"]["message"] == "This can't be posted" and r.json()["detail"]["warning"] == 1 and r.json()["detail"]["of"] == 3
    assert "BANNED" not in r.text and "detector" not in r.text.lower()          # how the checks work is never said
    assert post(client, riya, "a normal post").status_code in (200, 201)
    al = client.get("/admin/safety/alerts", headers=admin).json()["items"]; assert al and al[0]["type"] == "adult_sexual" and al[0]["preview"] == "blurred"
    assert client.post(f"/admin/safety/alerts/{al[0]['id']}/view", headers=admin, json={"reason": "short"}).status_code == 422
    v = client.post(f"/admin/safety/alerts/{al[0]['id']}/view", headers=admin, json={"reason": "checking the match for action"}); assert v.status_code == 200
    with SessionLocal() as db: assert db.query(M.Audit).filter_by(action="safety.alert_view").count() == 1


def test_the_warning_limit_asks_a_person_and_only_csam_type_rules_suspend_at_once(client, riya, admin, monkeypatch):
    on(monkeypatch)
    for i in (1, 2): assert post(client, riya, "ADULT-X").json()["detail"]["warning"] == i
    r = post(client, riya, "ADULT-X"); assert r.json()["detail"]["suspended"] is False                 # vibeloop5 LOW-2: a person decides
    assert any(a["urgent"] for a in client.get("/admin/safety/alerts", headers=admin).json()["items"])
    with SessionLocal() as db: assert not db.get(M.User, "usr_riya").suspended
    monkeypatch.setattr(SR, "DETECTORS", [lambda t, m: "csam" if "C-X" in t else None])
    r = post(client, riya, "C-X"); assert r.json()["detail"]["suspended"] is True
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); assert u.suspended and (u.settings or {}).get("suspendedAt")


def test_a_refused_post_leaves_no_row(client, riya, monkeypatch):
    on(monkeypatch)
    with SessionLocal() as db: n = db.query(M.Post).count()
    assert post(client, riya, "ADULT-X").status_code == 403
    with SessionLocal() as db: assert db.query(M.Post).count() == n


def test_terrorism_is_urgent(client, riya, admin, monkeypatch):
    on(monkeypatch)
    assert post(client, riya, "BANNED-X").status_code == 403
    assert client.get("/admin/safety/alerts", headers=admin).json()["items"][0]["urgent"] is True
    t = client.get("/admin/safety/summary", headers=admin).json(); assert t["urgent"] >= 1 and t["open"] >= t["urgent"] and t["blockedToday"] >= 1 and client.get("/admin/safety/summary", headers=riya).status_code == 403


@pytest.mark.parametrize("bad", [{"rules": {"csam": {"glow": "block"}}}, {"rules": {"adult_sexual": {"glow": "off"}}}, {"rules": {"nope": {}}},
                                 {"warningsBeforeSuspend": 5}, {"newAccountDays": 31}, {"newAccountDays": True}, {"rules": {"gambling": {"moon": "block_urgent"}}}])
def test_rules_only_ever_stricter(client, admin, bad):
    cur = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    assert client.put("/admin/config/base", headers=admin, json={**cur, "contentRules": bad}).status_code == 400


def test_stricter_is_allowed(client, admin):
    cur = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    r = client.put("/admin/config/base", headers=admin, json={**cur, "contentRules": {"rules": {"gambling": {"glow": "block_suspend"}}, "warningsBeforeSuspend": 2}}); assert r.status_code == 200, r.text
    r = client.get("/admin/safety/rules", headers=admin).json(); assert r["rules"]["gambling"]["glow"] == "block_suspend" and r["warningsBeforeSuspend"] == 2


def test_actions_are_staff_only_and_told(client, riya, admin):
    assert client.post("/admin/safety/accounts/u1/action", headers=riya, json={"action": "warn", "reason": "test reason"}).status_code in (401, 403)
    assert client.post("/admin/safety/accounts/usr_admin/action", headers=admin, json={"action": "block", "reason": "own account"}).status_code == 403
    assert client.post("/admin/safety/accounts/u1/action", headers=admin, json={"action": "block", "reason": "Posting terrorist content (rule 4.2)"}).json()["ok"]
    with SessionLocal() as db:
        u = db.get(M.User, "u1"); assert u.suspended and db.get(M.KV, ("safety_blocked", "u1"))
        assert db.query(M.Notice).filter_by(user_id="u1", title="Your account is blocked").count() == 1


def test_an_urgent_alert_is_never_cut_off_by_the_limit(client, admin):
    """vibeloop5: rows were cut by random key before sorting."""
    row = lambda i, at, urgent, st="open": M.KV(ns=SR.NS_ALERT, key=i, value={"id": i, "at": at, "app": "glow", "type": "gambling", "uid": "u1", "ref": "", "status": st, "urgent": urgent})
    now = M.now_ms()
    with SessionLocal() as db:
        db.add_all([row(f"sa_z{i:04d}", now + i, False) for i in range(600)] + [row("sa_0000", now - 5, True), row("sa_0001", now + 9999, True, "dismissed")]); db.commit()
    it = client.get("/admin/safety/alerts", headers=admin).json()["items"]
    assert it[0]["id"] == "sa_0000" and it[1]["id"] == "sa_z0599" and len(it) == 200 and all(x["status"] == "open" for x in it)


def test_times_in_kv_are_64_bit_in_sql():
    """as_integer() is 32 bits on Postgres: a millisecond time fails there (Studio jobs, the location clean-up)."""
    import pathlib, re
    from sqlalchemy.dialects import postgresql
    from app.kvutil import kv_ms
    assert "BIGINT" in str(kv_ms("at").compile(dialect=postgresql.dialect()))
    bad = [p.name for p in pathlib.Path(SR.__file__).parent.rglob("*.py") if re.search(r'\["at"\]\.as_integer\(\)', p.read_text())]
    assert not bad, bad


def test_closed_alerts_go_by_the_retention_policy(client, admin):
    """Kept until a period is set; then closed ones past it go, an erased person's too. Open ones wait for staff."""
    day = 86_400_000; now = M.now_ms(); P = "/admin/retention/policy"; RUN = "/admin/retention/run?dryRun=false"
    def row(i, status, at, **kv): return M.KV(ns=SR.NS_ALERT, key=i, value={"id": i, "at": at, "app": "glow", "type": "gambling", "uid": "u1", "ref": "", "status": status, "urgent": False, **kv})
    with SessionLocal() as db:
        db.add_all([row("sa_old", "dismissed", now - 300 * day, closedAt=now - 200 * day), row("sw_old", "actioned", now - 200 * day), row("sa_new", "actioned", now - 300 * day, closedAt=now - 10 * day),
                    row("sa_open", "open", now - 900 * day)]); SR.erase(db, "u1"); db.commit()
    def left():
        with SessionLocal() as db: return {k.key for k in db.query(M.KV).filter_by(ns=SR.NS_ALERT)}
    assert client.post(RUN, headers=admin).status_code == 200 and left() == {"sa_old", "sw_old", "sa_new", "sa_open"}      # 0 = keep
    assert client.put(P, headers=admin, json={"safetyAlertsDays": 180}).status_code == 200
    try: assert client.post(RUN, headers=admin).json()["deleted"]["safetyAlerts"] == 2 and left() == {"sa_new", "sa_open"}
    finally: client.put(P, headers=admin, json={"safetyAlertsDays": 0})


def test_a_new_accounts_first_match_is_urgent_for_as_long_as_staff_say(client, riya, admin, monkeypatch):
    """R132 screen 63."""
    on(monkeypatch)
    def born(days):
        with SessionLocal() as db: db.get(M.User, "usr_riya").created_at = M.now_ms() - days * 86_400_000; db.commit()
    def first():
        assert post(client, riya, "ADULT-X").status_code == 403
        with SessionLocal() as db:
            a = db.query(M.KV).filter_by(ns=SR.NS_ALERT).one().value["urgent"]
            db.query(M.KV).filter(M.KV.ns.in_((SR.NS_ALERT, SR.NS_WARN))).delete(); db.commit(); return a
    born(1); assert first() is False                      # off until staff choose a number of days
    cur = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    assert client.put("/admin/config/base", headers=admin, json={**cur, "contentRules": {"newAccountDays": 7}}).status_code == 200
    assert first() is True
    born(8); assert first() is False


def test_the_apps_never_see_how_strict_the_checks_are(client, riya, admin):
    for h in ({}, riya, admin):
        c = client.get("/app-config", headers=h); assert c.status_code == 200 and not {"contentRules", "spam"} & set(c.json()) and "features" in c.json()
