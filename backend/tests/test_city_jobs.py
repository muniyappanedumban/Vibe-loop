"""Giving deliveries (jobAuto, jobRounds, jobPriority, jobEarly, jobGotIt, orderSteps; all OFF) and the staff exception with a reason."""
import threading
import pytest
from sqlalchemy import delete, select
from app import city_jobs as CJ, models as M, models_shop as S, shop_drivers as D
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from app.models_shop_drivers import ShopDriver, ShopJob
from app.shop_times import TIMES
from tests.test_city_zones import act
from tests.test_shop_drivers import driver, go, job, people      # noqa: F401
from tests.test_shop_orders import buy, do, ok, photo, put, shop      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated"); MIN = 60_000

def test_every_switch_of_these_modules_is_known():
    """city_base.on passes the name on, so the names are checked here."""
    import ast, glob
    from app import feature_registry as FR
    names = {a.value for p in glob.glob("app/city_*.py") if "city_live" not in p for c in ast.walk(ast.parse(open(p).read())) if isinstance(c, ast.Call) and getattr(c.func, "id", "") in ("on", "busy", "need") for a in c.args if isinstance(a, ast.Constant) and isinstance(a.value, str)}; assert len(names) > 12 and names <= FR._known()

@pytest.fixture()
def giving(client, people, monkeypatch):      # noqa: F811
    """[0] and [1] are on duty near the store, [2] buys."""
    for k in ("jobAuto", "jobRounds", "jobPriority", "jobGotIt"): monkeypatch.setitem(BASE["features"], k, True)
    with SessionLocal() as db: db.execute(delete(M.KV).where(M.KV.ns == CJ.NS)); db.commit()
    driver(people[0][1], on_since=M.now_ms()); driver(people[1][1], on_since=M.now_ms(), lat=12.02); return people
def get(j):
    with SessionLocal() as db: x = db.get(ShopJob, j); db.expunge(x); return x
def older(j, m):
    with SessionLocal() as db: x = db.get(ShopJob, j); x.at -= m * MIN; x.steps = [{**s, "at": s["at"] - m * MIN} for s in x.steps]; db.commit()
def tick():
    with SessionLocal() as db: return CJ.sweep(db)
def back(j, m=5):
    with SessionLocal() as db: a = CJ.asks(db, j); kv_put(db, CJ.NS, j, {**a, "round": {**a["round"], "at": a["round"]["at"] - m * MIN}}); db.commit()

def test_off_gives_nothing(client, people, admin):      # noqa: F811
    assert not any(BASE["features"][k] for k in ("jobAuto", "jobRounds", "jobPriority", "jobEarly", "jobGotIt", "orderSteps", "doorQr")); driver(people[0][1], on_since=1); j = job(buyer_id=people[2][1]); older(j, 60); assert tick() == {"early": 0, "given": 0, "rounds": 0, "staff": 0} and get(j).state == "open"
    assert client.post("/shop-jobs/of/sop_1/got", headers=people[2][0]).status_code == 404 and client.get("/shop-jobs/steps/sop_1", headers=people[2][0]).status_code == 404

def test_given_to_the_nearest_once(client, giving):
    j = job(); tick(); assert get(j).state == "open"; older(j, 2); assert tick()["given"] == 1 and get(j).driver_id == giving[0][1] and tick()["given"] == 0
    ok(client.post(f"/shop-jobs/{j}/release", headers=giving[0][0])); older(j, 2); assert tick()["given"] == 1 and get(j).driver_id == giving[1][1]      # who gave it back doesn't get it again
    ok(client.post(f"/shop-jobs/{j}/release", headers=giving[1][0])); older(j, 2); assert tick()["given"] == 0 and get(j).state == "open"
def test_two_clocks_and_a_tap_at_once(client, giving):
    j = job("sop_race"); older(j, 2); out = []
    def tap(): out.append(client.post(f"/shop-jobs/{j}/take", headers=giving[1][0]).status_code)
    ts = [threading.Thread(target=tick), threading.Thread(target=tick), threading.Thread(target=tap)]; [t.start() for t in ts]; [t.join() for t in ts]; x = get(j); assert x.state == "taken" and [s["to"] for s in x.steps].count("taken") == 1 and (out == [200]) == (x.driver_id == giving[1][1])

def test_rounds_then_our_people(client, giving, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "jobAuto", False); monkeypatch.setitem(TIMES, "jobRounds", (2, *TIMES["jobRounds"][1:])); j = job("sop_r", sender_id=giving[3][1]); assert tick()["rounds"] == 0; older(j, 11); assert tick()["rounds"] == 1; back(j); assert tick()["staff"] == 1; back(j); assert tick() == {"early": 0, "given": 0, "rounds": 0, "staff": 0}
    r = ok(client.get("/admin/shop/desks/jobs-stuck", headers=admin))["rows"]; assert [x["id"] for x in r] == [j] and "blue gate" not in str(r); act(client, admin, "jobs-stuck", j, "again")
def test_first_in_the_list(client, giving, admin):
    a, b = job("sop_a"), job("sop_b"); act(client, admin, "jobs-stuck", b, "first"); f = ok(client.post("/me/driver/jobs", headers=giving[0][0], json={}))["free"]; assert f[0]["id"] == b and f[0]["first"] and "first" not in f[1]; go(client, giving[0][0], a, "picked", 404)

def at_door(client, h, ref, **k): j = job(ref, **k); ok(client.post(f"/shop-jobs/{j}/take", headers=h)); go(client, h, j, "picked"); go(client, h, j, "at_door"); return j
def test_our_people_allow_it_with_a_reason(client, giving, admin):
    h = giving[0][0]; j = at_door(client, h, "sop_x", buyer_id=giving[2][1]); go(client, h, j, "delivered", 400, code="0000"); assert client.post(f"/admin/shop/desks/jobs-stuck/{j}", headers=admin, json={"action": "allow", "reason": ""}).status_code == 422
    act(client, admin, "jobs-stuck", j, "allow"); assert "asked by the team" not in str(ok(client.post("/me/driver/jobs", headers=h, json={}))); go(client, h, j, "delivered"); x = get(j); assert x.steps[-1]["proof"] == "staff" and x.home["allowed"]["reason"] == "asked by the team"
def test_the_buyer_has_it(client, giving):
    h, b = giving[0][0], giving[2][0]; j = job("sop_g", buyer_id=giving[2][1]); got = lambda ref="sop_g", h=b, code=200: ok(client.post(f"/shop-jobs/of/{ref}/got", headers=h), code)      # noqa: E731
    got(code=409); ok(client.post(f"/shop-jobs/{j}/take", headers=h)); go(client, h, j, "picked"); go(client, h, j, "at_door"); got(h=giving[3][0], code=404); got(); got(); go(client, h, j, "delivered"); assert get(j).steps[-1]["proof"] == "buyer"
    at_door(client, h, "sop_c", buyer_id=giving[2][1], cash_paise=5000); got("sop_c", code=409)

def test_called_early_but_the_packet_waits(shop, monkeypatch, admin):      # noqa: F811
    """The job is there before "packed"; it can't be picked up until the store packed it. The steps of the buyer have only real times."""
    x = shop
    for k in ("jobEarly", "orderSteps", "shopDrivers"): monkeypatch.setitem(BASE["features"], k, True)
    monkeypatch.setattr(D, "_places", lambda db, u: True); monkeypatch.setitem(TIMES, "packQuickMin", (5, *TIMES["packQuickMin"][1:]))
    put(x, x.rice, 1); o = buy(x); part = o["parts"][0]["id"]
    with SessionLocal() as db: db.get(S.ShopStore, x.sid).self_delivery = False; db.commit()
    do(x, part, "accept"); assert tick()["early"] == 1 and tick()["early"] == 0
    with SessionLocal() as db: j = db.scalar(select(ShopJob).where(ShopJob.order_ref == part)); u = db.scalar(select(M.User.id).where(M.User.email == "fan1@demo.vibeloop.app")); jid = j.id; db.commit()
    driver(u, on_since=M.now_ms(), pin="560001", lat=12.97, lng=77.59); from tests.conftest import login; h = login(x.c, "fan1@demo.vibeloop.app"); ok(x.c.post(f"/shop-jobs/{jid}/take", headers=h)); go(x.c, h, jid, "picked", 409)
    s = lambda: {q["key"]: q for q in ok(x.c.get(f"/shop-jobs/steps/{part}", headers=x.buyer))["steps"]}; q = s(); assert q["accepted"]["at"] and q["driver"]["at"] and q["ready"]["at"] is None      # noqa: E731
    do(x, part, "packed", media=[photo(x.c, x.seller)]); go(x.c, h, jid, "picked"); q = s(); assert q["ready"]["at"] and q["picked"]["now"] and not q["way"]["done"] and x.c.get(f"/shop-jobs/steps/{part}", headers=x.other).status_code == 404
    qr = lambda h=x.buyer: x.c.get(f"/shop-jobs/steps/{part}", headers=h); assert qr().json()["qr"] is False; monkeypatch.setitem(BASE["features"], "doorQr", True); assert qr().json()["qr"] is True and qr(x.other).status_code == 404      # noqa: E731  the door code as a picture: its own switch, and only for who bought it
