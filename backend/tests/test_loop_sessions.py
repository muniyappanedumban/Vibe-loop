"""R155 shared sessions (SkillSwap first): OFF by default, Hush and Glow apart, the whole way from asking to feedback, and who sees what."""
import pytest
from app import loop_sessions as L, models as M
from app.db import SessionLocal
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")
MIN = 60_000

def base(client, admin, body): r = client.put("/admin/config/base", json=body, headers=admin); assert r.status_code == 200, r.text
def put_rule(client, admin, key, rule):
    was = next(i["rule"] for i in client.get("/admin/features/center", headers=admin).json()["items"] if i["id"] == key)
    return client.put(f"/admin/features/center/{key}", headers=admin, json={"rule": rule, "was": was, "reason": "test rule"})
def on(client, admin, *functions, rule=None, **more):
    base(client, admin, {"features": {"skillSwap": True}, **({"addons": {"glow": {f"skillSwapSession{k}": v for k, v in more.items()}}} if more else {})})
    r = put_rule(client, admin, "skillSwap", {"functions": {k: True for k in ("video", *functions)}, **(rule or {})}); assert r.status_code == 200, r.text
def handle(c, h): return c.get("/me", headers=h).json()["handle"]
def body(**kw): return {"module": "skillSwap", "side": "glow", "title": "Guitar for beginners", "how": "video", "startsAt": M.now_ms() + 10 * MIN, "minutes": 60, "seats": 1, **kw}
@pytest.fixture()
def u1(client): return login(client, "u1@demo.vibeloop.app")
@pytest.fixture()
def u3(client): return login(client, "u3@demo.vibeloop.app")

def test_off_by_default_and_each_side_has_its_own_switch(client, riya, admin, u1):
    assert client.post("/loop-sessions", headers=riya, json=body()).status_code == 404
    assert client.get("/loop-sessions/options?module=skillSwap", headers=riya).status_code == 404
    on(client, admin, "anyHost", "noReview"); base(client, admin, {"features": {"skillSwap": True, "skillSwap": True, "hush.skillSwap": False}})      # a PUT replaces the base layer: the module switch is named again      # the base layer is replaced whole: say skillSwap again
    assert client.get("/loop-sessions/options?module=skillSwap", headers=riya).json()["sides"] == ["glow"]
    assert client.post("/loop-sessions", headers=riya, json=body(side="hush", invite=[handle(client, u1)])).status_code == 404
    s = client.post("/loop-sessions", headers=riya, json=body()).json(); assert s["status"] == "open"
    client.post(f"/loop-sessions/{s['id']}/ask", headers=u1, json={})
    base(client, admin, {"features": {"skillSwap": False}})      # switched off: nothing works any more, except getting out
    assert client.get(f"/loop-sessions/{s['id']}", headers=riya).status_code == 404
    assert client.post(f"/loop-sessions/{s['id']}/leave", headers=u1).status_code == 200
    assert client.post(f"/loop-sessions/{s['id']}/cancel", headers=riya).json()["status"] == "cancelled"

def test_a_module_without_screens_stays_closed(client, riya, admin):
    base(client, admin, {"features": {"safeCircle": True}})
    assert client.post("/loop-sessions", headers=riya, json=body(module="safeCircle")).status_code == 404

def test_public_session_from_asking_to_feedback(client, riya, admin, u1, u3):
    on(client, admin, "anyHost")
    s = client.post("/loop-sessions", headers=riya, json=body()).json(); sid = s["id"]
    get = lambda h: client.get(f"/loop-sessions/{sid}", headers=h)      # noqa: E731
    listed = lambda h: [x["id"] for x in client.get("/loop-sessions?module=skillSwap&side=glow", headers=h).json()["items"]]      # noqa: E731
    assert s["status"] == "review" and get(u1).status_code == 404 and listed(u1) == []
    assert client.post(f"/admin/loop-sessions/{sid}", headers=riya, json={"action": "approve", "reason": "looks fine"}).status_code == 403
    assert client.get("/admin/loop-sessions", headers=admin).json()["items"][0]["id"] == sid
    assert client.post(f"/admin/loop-sessions/{sid}", headers=admin, json={"action": "approve", "reason": "looks fine"}).json()["status"] == "open"
    assert listed(u1) == [sid] and client.post(f"/loop-sessions/{sid}/ask", headers=u1, json={"note": "I play a little"}).json()["my"] == "asked"
    assert client.post(f"/loop-sessions/{sid}/ask", headers=u1, json={}).status_code == 409
    client.post(f"/loop-sessions/{sid}/ask", headers=u3, json={})
    assert client.post(f"/loop-sessions/{sid}/people/u1", headers=u3, json={"action": "accept"}).status_code == 403
    assert client.post(f"/loop-sessions/{sid}/people/u1", headers=riya, json={"action": "accept"}).json()["taken"] == 1
    assert client.post(f"/loop-sessions/{sid}/people/u3", headers=riya, json={"action": "accept"}).status_code == 409      # one place only
    assert "people" not in get(u3).json() and "people" in get(u1).json()
    assert client.post(f"/loop-sessions/{sid}/feedback", headers=u1, json={"rating": 5}).status_code == 409
    v = client.post(f"/loop-sessions/{sid}/start", headers=riya).json(); assert v["status"] == "live"
    with SessionLocal() as db: assert sorted(db.get(M.Conv, v["convId"]).members) == ["u1", "usr_riya"]
    assert get(u3).json().get("convId") is None
    assert client.post(f"/loop-sessions/{sid}/finish", headers=riya).json()["status"] == "done"
    assert client.post(f"/loop-sessions/{sid}/feedback", headers=u3, json={"rating": 1}).status_code == 409
    assert client.post(f"/loop-sessions/{sid}/feedback", headers=u1, json={"rating": 4, "text": "Very clear"}).json()["myRating"] == 4
    assert get(riya).json()["feedback"] == {"average": 4.0, "count": 1, "texts": ["Very clear"]}
    with SessionLocal() as db:
        got = {(n.user_id, n.title) for n in db.query(M.Notice).filter(M.Notice.route == "LoopSession")}
        assert ("u1", "Session finished. How was it?") in got and ("u3", "Session finished. How was it?") not in got
    n = fresh_stats(client, admin).json()["skillSwap"]["glow"]; assert n["made"] == n["done"] == 1 and n["active"] == 0 and n["people"] == n["today"] >= 2

def test_private_session_is_only_for_who_is_invited(client, riya, admin, u1, u3):
    on(client, admin)
    assert client.post("/loop-sessions", headers=riya, json=body(side="hush")).status_code == 400      # nobody invited
    s = client.post("/loop-sessions", headers=riya, json=body(side="hush", invite=[handle(client, u1)])).json(); sid = s["id"]
    assert s["status"] == "open"      # staff don't read private sessions first
    assert client.get(f"/loop-sessions/{sid}", headers=u3).status_code == 404 and client.post(f"/loop-sessions/{sid}/ask", headers=u3, json={}).status_code == 404
    assert client.get("/admin/loop-sessions?status=open", headers=admin).json()["items"] == []
    assert client.post(f"/loop-sessions/{sid}/answer", headers=u1, json={"accept": True}).json()["my"] == "accepted"
    client.post(f"/loop-sessions/{sid}/start", headers=riya)
    cid = client.get(f"/loop-sessions/{sid}", headers=u1).json()["convId"]
    assert client.post(f"/loop-sessions/{sid}/people/u1", headers=riya, json={"action": "remove"}).status_code == 200
    with SessionLocal() as db: assert db.get(M.Conv, cid).members == ["usr_riya"]
    assert client.get(f"/loop-sessions/{sid}", headers=u1).status_code == 404

def test_in_person_is_off_until_allowed_and_the_place_is_for_accepted_people(client, riya, admin, u1):
    on(client, admin, "anyHost", "noReview"); b = body(how="in_person", area="Indiranagar", place="Library, second floor")
    assert client.post("/loop-sessions", headers=riya, json=b).status_code == 403
    on(client, admin, "anyHost", "noReview", "inPerson")
    sid = client.post("/loop-sessions", headers=riya, json=b).json()["id"]
    client.post(f"/loop-sessions/{sid}/ask", headers=u1, json={})
    v = client.get(f"/loop-sessions/{sid}", headers=u1).json(); assert v["area"] == "Indiranagar" and "place" not in v
    client.post(f"/loop-sessions/{sid}/people/u1", headers=riya, json={"action": "accept"})
    assert client.get(f"/loop-sessions/{sid}", headers=u1).json()["place"] == "Library, second floor"

def test_adults_only_blocks_and_admin_limits(client, riya, admin, u1):
    on(client, admin, "noReview", Minutes=30, People=2)
    with SessionLocal() as db: db.get(M.User, "usr_riya").verified = False; db.commit()
    assert client.post("/loop-sessions", headers=riya, json=body()).status_code == 400
    assert client.post("/loop-sessions", headers=riya, json=body(minutes=30, seats=3)).status_code == 400
    assert client.post("/loop-sessions", headers=riya, json=body(minutes=30)).status_code == 403
    on(client, admin, "anyHost", "noReview")
    assert client.post("/loop-sessions", headers=riya, json=body(minutes=30, about="Pay me on www.example.com")).status_code == 422
    sid = client.post("/loop-sessions", headers=riya, json=body(minutes=30)).json()["id"]
    with SessionLocal() as db:
        x = db.get(M.User, "u1"); x.profile = {**(x.profile or {}), "birthDate": "2012-01-01"}; db.commit()
    assert client.post(f"/loop-sessions/{sid}/ask", headers=u1, json={}).status_code == 403
    with SessionLocal() as db: db.add(M.Edge(user_id="usr_riya", target="u1", kind="block")); db.commit()
    assert client.get(f"/loop-sessions/{sid}", headers=u1).status_code == 404
    assert client.get("/loop-sessions?module=skillSwap&side=glow", headers=u1).json()["items"] == []

def test_the_clock_reminds_once_and_closes_old_ones(client, riya, admin):
    on(client, admin, "anyHost", "noReview"); sid = client.post("/loop-sessions", headers=riya, json=body()).json()["id"]
    with SessionLocal() as db:
        assert L.tidy(db) == 1 and L.tidy(db) == 0
        db.get(L.LoopSession, sid).starts_at = M.now_ms() - 2 * L.DAY; db.commit()
        assert L.tidy(db) == 1 and db.get(L.LoopSession, sid).status == "cancelled"

def test_it_can_be_reported_and_staff_remove_it(client, riya, admin, u1):
    from app.routes_speakup import REPORT_TARGETS
    on(client, admin, "anyHost", "noReview"); sid = client.post("/loop-sessions", headers=riya, json=body()).json()["id"]
    r = client.post("/speakup", headers=u1, json={"category": "scam", "details": "Asks for money first", "targetType": "session", "targetId": sid}); assert r.status_code == 200, r.text
    with SessionLocal() as db: assert REPORT_TARGETS["session"]["remove"](db, sid) and db.get(L.LoopSession, sid).status == "cancelled"

def test_location_account_plan_and_user_switches_are_enforced_by_the_server(client, riya, admin, u1):
    """What the owner asked for: ON and OFF by place, account, plan and by the person."""
    get = lambda: client.get("/loop-sessions/options?module=skillSwap", headers=riya).status_code      # noqa: E731
    with SessionLocal() as db: x = db.get(M.User, "usr_riya"); x.city, x.verified = "Salem", False; db.commit()
    for rule, code in (({}, 200), ({"cities": ["chennai"]}, 404), ({"notCities": ["salem"]}, 404), ({"cities": ["salem"]}, 200), ({"audience": {"verifiedOnly": True}}, 404),
                       ({"audience": {"general": False, "creators": False, "businesses": False}}, 404), ({"plans": {"free": False}}, 404), ({"minAge": 40}, 404), ({"enabled": False}, 404)):
        on(client, admin, rule=rule); assert get() == code, rule
    on(client, admin, "anyHost", "noReview", rule={"limits": {"free": 1}})
    assert client.post("/loop-sessions", headers=riya, json=body()).status_code == 200 and client.post("/loop-sessions", headers=riya, json=body()).status_code == 429
    item = next(i for i in client.get("/admin/features/center", headers=admin).json()["items"] if i["id"] == "skillSwap")
    assert item["name"] == "SkillSwap" and item["built"] and "video" in item["functions"]

def fresh_stats(client, admin):
    from app.cache import cache
    cache.delete("loop_stats"); return client.get("/admin/loop-modules/stats", headers=admin)
def rule(client, admin, module, *functions):
    base(client, admin, {"features": {module: True}})
    assert put_rule(client, admin, module, {"functions": {k: True for k in functions}}).status_code == 200

def test_kinds_are_opened_one_by_one_and_tasks_attendance_and_news_work(client, riya, admin, u1, u3):
    rule(client, admin, "companionMatch", "inPerson", "anyHost", "noReview", "tasks", "kind_trek")
    b = body(module="companionMatch", how="in_person", area="Nandi Hills", place="Main gate, ticket counter", seats=3)
    assert client.post("/loop-sessions", headers=riya, json=b).status_code == 400 and client.post("/loop-sessions", headers=riya, json={**b, "kind": "food"}).status_code == 400
    sid = client.post("/loop-sessions", headers=riya, json={**b, "kind": "trek"}).json()["id"]
    assert [x["kind"] for x in client.get("/loop-sessions?module=companionMatch&side=glow&kind=trek", headers=u1).json()["items"]] == ["Trekking"]
    client.post(f"/loop-sessions/{sid}/ask", headers=u1, json={}); client.post(f"/loop-sessions/{sid}/people/u1", headers=riya, json={"action": "accept"})
    it = client.post(f"/loop-sessions/{sid}/items", headers=riya, json={"text": "Bring water", "who": "u1"}).json()["items"][0]
    assert client.post(f"/loop-sessions/{sid}/items", headers=u1, json={"text": "Not mine"}).status_code == 403
    assert client.post(f"/loop-sessions/{sid}/items/{it['id']}", headers=u3, json={"done": True}).status_code == 403
    assert client.post(f"/loop-sessions/{sid}/items/{it['id']}", headers=u1, json={"done": True}).json()["items"][0]["done"] is True
    assert "items" not in client.get(f"/loop-sessions/{sid}", headers=u3).json()
    assert client.post(f"/loop-sessions/{sid}/update", headers=riya, json={"text": "We start at the second gate"}).status_code == 200
    with SessionLocal() as db: assert db.query(M.Notice).filter(M.Notice.user_id == "u1", M.Notice.body == "We start at the second gate").count() == 1
    assert client.post(f"/loop-sessions/{sid}/people/u1/attended", headers=riya, json={"attended": True}).status_code == 409
    client.post(f"/loop-sessions/{sid}/start", headers=riya)
    assert client.post(f"/loop-sessions/{sid}/people/u1/attended", headers=riya, json={"attended": True}).json()["people"][0]["attended"] is True

def test_public_volunteering_is_for_verified_organisations(client, riya, admin):
    rule(client, admin, "volunteerNow", "video", "anyHost", "noReview", "kind_teach")
    r = client.post("/loop-sessions", headers=riya, json=body(module="volunteerNow", kind="teach")); assert r.status_code == 403 and "organisations" in r.text

def test_livecart_shows_only_the_sellers_real_products(client, riya):
    me = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db:
        db.add_all([M.Product(id="prd_lc1", creator_id=me, title="Lamp", price=50000, stock=3), M.Product(id="prd_lc2", creator_id=me, title="Old", active=False), M.Product(id="prd_lc3", creator_id=me, title="Demo", demo=True)]); db.commit()
        got = {p["id"]: p["stock"] for p in L.goods(db, me, db.get(M.User, me))}; from app.realtime import feature
        assert (got.get("prd_lc1") == 3 and not {"prd_lc2", "prd_lc3"} & set(got)) if feature(db, db.get(M.User, me), "store") else got == {}

def test_who_blocked_the_host_after_a_yes_is_not_put_in_the_chat(client, riya, admin, u1, u3):
    on(client, admin, "anyHost", "noReview"); s = client.post("/loop-sessions", headers=riya, json=body(seats=3)).json(); sid = s["id"]; me = client.get("/me", headers=riya).json()["id"]
    for h, i in ((u1, "u1"), (u3, "u3")): client.post(f"/loop-sessions/{sid}/ask", headers=h, json={}); client.post(f"/loop-sessions/{sid}/people/{i}", headers=riya, json={"action": "accept"})
    with SessionLocal() as db: db.add(M.Edge(kind="block", user_id="u1", target=me)); db.commit()
    cid = client.post(f"/loop-sessions/{sid}/start", headers=riya).json()["convId"]
    with SessionLocal() as db: assert set(db.get(M.Conv, cid).members) == {me, "u3"}

def test_a_shift_is_kept_until_the_host_accepts_somebody_else(client, riya, admin, u1, u3, monkeypatch):
    monkeypatch.setattr("app.routes_hiring.poster_org", lambda db, u: True); rule(client, admin, "shiftConnect", "video", "noReview", "kind_shop")
    sid = client.post("/loop-sessions", headers=riya, json=body(module="shiftConnect", kind="shop", startsAt=M.now_ms() + 60 * MIN)).json()["id"]
    go = lambda h, path, j=None: client.post(f"/loop-sessions/{sid}/{path}", headers=h, json=j or {})      # noqa: E731
    go(u1, "ask"); go(riya, "people/u1", {"action": "accept"}); go(u3, "ask")
    assert go(riya, "people/u3", {"action": "accept"}).status_code == 409 and go(u1, "swap", {"on": True}).status_code == 404      # full; swaps are off
    rule(client, admin, "shiftConnect", "video", "noReview", "kind_shop", "swaps")
    assert go(u3, "swap", {"on": True}).status_code == 409 and go(u1, "swap", {"on": True}).json()["mySwap"] is True
    seen = client.get(f"/loop-sessions/{sid}", headers=u3).json(); assert seen["swapOpen"] and seen["taken"] == 1 and "people" not in seen
    rule(client, admin, "shiftConnect", "video", "noReview", "kind_shop"); assert go(riya, "people/u3", {"action": "accept"}).status_code == 409      # switched off again
    rule(client, admin, "shiftConnect", "video", "noReview", "kind_shop", "swaps")
    def starts(t):
        with SessionLocal() as db: db.get(L.LoopSession, sid).starts_at = t; db.commit()
    starts(M.now_ms() - MIN); assert go(riya, "people/u3", {"action": "accept"}).status_code == 409      # the shift has begun
    starts(M.now_ms() + 60 * MIN)
    assert go(riya, "people/u3", {"action": "accept"}).json()["taken"] == 1
    assert client.get(f"/loop-sessions/{sid}", headers=u1).json()["my"] == "left" and client.get(f"/loop-sessions/{sid}", headers=u3).json()["my"] == "accepted"
