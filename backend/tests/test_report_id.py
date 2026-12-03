"""POST /speakup with an id: the same report sent again (the answer was lost) is one report."""
from concurrent.futures import ThreadPoolExecutor
import pytest
from app import models as M, ratelimit as RL, routes_speakup as SU
from app.db import SessionLocal
from tests.conftest import login

ID = "su_abc123def456"
BODY = {"id": ID, "category": "complaint", "targetType": "none", "details": "App crashed on upload"}
def send(c, h, **kw): return c.post("/speakup", headers=h, json={**BODY, **kw})
def rows(**kw):
    with SessionLocal() as db: return db.query(M.Ticket).filter_by(**kw).count()
def logged():
    with SessionLocal() as db: return db.query(M.Audit).filter_by(action="speakup.create").count()
@pytest.fixture()
def other(client): return login(client, "u5@demo.vibeloop.app")

def test_sent_again_it_is_the_same_report(client, riya):
    n, a = rows(), logged(); r1 = send(client, riya).json(); r2 = send(client, riya, details="  App crashed on upload ")
    assert r2.status_code == 200 and {k: v for k, v in r2.json().items() if k != "sla"} == {k: v for k, v in r1.items() if k != "sla"}
    assert r1["id"] == ID and rows() == n + 1 and logged() == a + 1
    with SessionLocal() as db: assert len(db.get(M.Ticket, ID).history) == 1

def test_the_repeat_shows_where_the_report_stands_now(client, riya, admin):
    send(client, riya); client.patch(f"/admin/speakup/{ID}", headers=admin, json={"status": "reviewing"}); assert send(client, riya).json()["status"] == "reviewing"

@pytest.mark.parametrize("change", [{"details": "something else"}, {"category": "violation"}, {"targetType": "user", "targetId": "u4"}, {"urgent": True}, {"evidence": ["https://example.com/shot.png"]}])
def test_the_same_id_with_another_report_is_refused(client, riya, change):
    send(client, riya); n = rows(); r = send(client, riya, **change)
    assert (r.status_code, r.json()["detail"], rows()) == (409, SU.ID_USED, n)

@pytest.mark.parametrize("change", [{}, {"details": "something else"}])
def test_somebody_elses_id_gets_the_same_words(client, riya, other, change):
    send(client, riya); n = rows(); r = send(client, other, **change)
    assert (r.status_code, r.json(), rows()) == (409, {"detail": SU.ID_USED}, n) and "ticket" not in r.text

def test_another_id_is_another_report(client, riya):
    send(client, riya); n = rows(); assert send(client, riya, id="su_zzz123def456").status_code == 200 and rows() == n + 1

def test_without_an_id_every_one_counts_as_today(client, riya):
    n = rows(); b = {k: v for k, v in BODY.items() if k != "id"}
    assert [client.post("/speakup", headers=riya, json=b).status_code for _ in range(2)] == [200, 200] and rows() == n + 2

@pytest.mark.parametrize("bad", ["su_short", "su_" + "a" * 33, "su_ABC123DEF456", "x_abc123def456", "su_abc123def45;", "su_abc123def456\n", ""])
def test_an_id_that_does_not_fit_is_refused(client, riya, bad):
    n = rows(); assert send(client, riya, id=bad).status_code == 422 and rows() == n
def test_the_longest_id_fits_its_column(client, riya):
    long = "su_" + "a" * 32; assert len(long) <= M.Ticket.__table__.c.id.type.length and send(client, riya, id=long).json()["id"] == long

@pytest.mark.parametrize("round", range(5))
def test_two_at_once_make_one_report(client, riya, round):
    n, a, i = rows(), logged(), f"su_{round:012d}"
    with ThreadPoolExecutor(6) as ex: rs = list(ex.map(lambda _: send(client, riya, id=i), range(6)))
    assert {r.status_code for r in rs} == {200} and len({r.json()["ticket"] for r in rs}) == 1 and rows() == n + 1 and logged() == a + 1

def test_two_people_at_once_with_one_id(client, riya, other):
    with ThreadPoolExecutor(2) as ex: rs = list(ex.map(lambda h: send(client, h), [riya, other]))
    assert sorted(r.status_code for r in rs) == [200, 409] and rows(id=ID) == 1

def test_the_loser_of_two_keeps_its_transaction(client, riya, monkeypatch):
    """The row appears between the look and the insert; the request still answers with it, not with an error."""
    real, done = SU.new_code, []
    def late(db):
        if not done:
            done.append(1)
            with SessionLocal() as o: o.add(M.Ticket(id=ID, code="SU-FIRST", reporter_id="usr_riya", category="complaint", target_type="none", details="App crashed on upload", evidence=[], history=[{"at": 1, "sent": {"urgent": False, "evidence": []}}], at=M.now_ms(), updated_at=M.now_ms())); o.commit()
        return real(db)
    monkeypatch.setattr(SU, "new_code", late); a = logged(); r = send(client, riya)
    assert r.status_code == 200 and r.json()["ticket"] == "SU-FIRST" and logged() == a and rows(id=ID) == 1

@pytest.mark.parametrize("taken,code", [(1, 200), (2, 200)])
def test_a_ticket_code_that_is_taken_is_drawn_again(client, riya, monkeypatch, taken, code):
    first = send(client, riya, id="su_first0000000").json()["ticket"]; real, n = SU.new_code, []
    monkeypatch.setattr(SU, "new_code", lambda db: first if len(n) < taken and not n.append(1) else real(db))
    assert send(client, riya).status_code == code and rows(id=ID) == 1

# ---- limits ----
def test_repeats_do_not_use_up_the_limit_for_reports(client, riya, monkeypatch):
    monkeypatch.setitem(RL.WRITE_LIMITS, "report", (2, 200, 3600)); RL.limiter.reset()
    assert [send(client, riya).status_code for _ in range(6)] == [200] * 6
    assert send(client, riya, id="su_second000000").status_code == 200      # the second NEW one is still free
    assert send(client, riya, id="su_third0000000").status_code == 429
def test_repeats_have_their_own_limit(client, riya, monkeypatch):
    monkeypatch.setitem(RL.WRITE_LIMITS, "report_repeat", (3, 200, 3600)); RL.limiter.reset()
    assert [send(client, riya).status_code for _ in range(5)] == [200, 200, 200, 429, 429]
def test_guessing_ids_is_limited_too(client, riya, other, monkeypatch):
    monkeypatch.setitem(RL.WRITE_LIMITS, "report_repeat", (3, 200, 3600)); RL.limiter.reset(); send(client, riya)
    assert [send(client, other).status_code for _ in range(4)] == [409, 409, 409, 429]
def test_without_an_id_the_limit_counts_as_today(client, riya, monkeypatch):
    monkeypatch.setitem(RL.WRITE_LIMITS, "report", (2, 200, 3600)); RL.limiter.reset(); b = {k: v for k, v in BODY.items() if k != "id"}
    assert [client.post("/speakup", headers=riya, json=b).status_code for _ in range(3)] == [200, 200, 429]
def test_at_the_daily_cap_the_same_report_still_gets_its_answer(client, riya, monkeypatch):
    send(client, riya); from app import user_app as UA; real = UA.setting      # R96: the cap is the setting limits.speakupPerDay now (was SU.DAILY_CAP)
    monkeypatch.setattr(UA, "setting", lambda db, k, u=None, mode=None: 1 if k == "limits.speakupPerDay" else real(db, k, u, mode))
    assert send(client, riya).status_code == 200 and send(client, riya, id="su_second000000").status_code == 429
def test_signed_out_nothing(client): assert client.post("/speakup", json=BODY).status_code == 401

def test_an_urgent_report_sent_again_shows_the_help_lines_again(client, riya):
    b = {"category": "self_harm", "details": "A friend posted something worrying"}
    assert "112" in str(send(client, riya, **b).json()["sos"]) and "112" in str(send(client, riya, **b).json()["sos"])

@pytest.mark.parametrize("kw", [{"urgent": True}, {"evidence": ["https://example.com/a.png", "https://example.com/b.png"]}, {"urgent": True, "category": "self_harm"}])
def test_the_same_urgency_and_pictures_are_the_same_report(client, riya, kw):
    a = send(client, riya, **kw); b = send(client, riya, **kw); assert (a.status_code, b.status_code) == (200, 200) and a.json()["ticket"] == b.json()["ticket"]
    if kw.get("urgent"): assert send(client, riya, **{**kw, "urgent": False}).status_code == 409
def test_a_priority_staff_changed_is_still_the_same_report(client, riya):
    send(client, riya)
    with SessionLocal() as db: db.get(M.Ticket, ID).priority = "urgent"; db.commit()
    r = send(client, riya); assert r.status_code == 200 and r.json()["priority"] == "urgent"
def test_the_reporter_is_not_shown_the_bookkeeping(client, riya):
    send(client, riya); assert "sent" not in str(client.get("/speakup/mine", headers=riya).json()[0].get("updates"))

# ---- everything the route asked before is still asked, on the first send and on the repeat ----
def state(**kw):
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya")
        for k, v in kw.items(): setattr(u, k, {**(getattr(u, k) or {}), **v} if isinstance(v, dict) else v)
        db.commit()
@pytest.mark.parametrize("first", [True, False])
@pytest.mark.parametrize("kw,codes", [({"suspended": True}, (401, 403)), ({"settings": {"deletedAt": 1}}, (401, 403)), ({"token_version": 99}, (401,))], ids=["suspended", "deleted", "signed out everywhere"])
def test_an_account_that_may_not_write(client, riya, first, kw, codes):
    if not first: send(client, riya)
    n = rows(); state(**kw); r = send(client, riya); assert r.status_code in codes and rows() == n and "ticket" not in r.text
    b = client.post("/posts", headers=riya, json={"kind": "thought", "text": "x"}); assert b.status_code == r.status_code      # like a route that still has write_limit

@pytest.mark.parametrize("first", [True, False])
def test_the_feature_switch(client, admin, riya, first):
    from tests.test_v5 import set_features
    if not first: send(client, riya)
    set_features(client, admin, speakUp=False); assert send(client, riya).status_code == 403

@pytest.mark.parametrize("bucket,first", [("report", True), ("report_repeat", False)])
def test_the_limit_says_when_to_try_again(client, riya, monkeypatch, bucket, first):
    if not first: send(client, riya)
    monkeypatch.setitem(RL.WRITE_LIMITS, bucket, (1, 200, 3600)); RL.limiter.reset()
    send(client, riya, **({"id": "su_second000000"} if first else {})); r = send(client, riya, **({"id": "su_third0000000"} if first else {}))
    assert r.status_code == 429 and int(r.headers["retry-after"]) > 0

@pytest.mark.parametrize("first", [True, False])
def test_a_teen_waiting_for_consent_can_always_report(client, admin, riya, first):
    from tests.test_dpdp import make_teen
    make_teen()
    if not first: send(client, riya)
    assert send(client, riya).status_code == 200
