"""Somebody who is leaving, was stopped or blocked isn't named by Lift, the tips page or Help in danger. While an order runs, and while somebody asks for help, both sides still see each other."""
import pytest
from app import lift as F, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_help_now import AT, call, trust, x as help_x      # noqa: F401
from tests.test_lift import do, lift, ok, pick, see, want, yes      # noqa: F401
from tests.test_lift_money import rule, x as money_x      # noqa: F401
from tests.test_shop_drivers import driver, people      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
HOW = ["leaving", "stopped"]

def out(uid, how, on=True):
    """As the app writes it: a deletion that waits for its date, or an account that staff stopped."""
    with SessionLocal() as db:
        u = db.get(M.User, uid)
        if how == "stopped": u.suspended = on
        else: s = {k: v for k, v in (u.settings or {}).items() if k != "deleteAt"}; u.settings = {**s, "deleteAt": M.now_ms() + 86_400_000} if on else s
        db.commit()
@pytest.fixture(autouse=True)
def back(people):      # noqa: F811
    yield
    for p in people[:4]: [out(p[1], h, False) for h in HOW]

@pytest.mark.parametrize("how", HOW)
def test_an_old_lift_names_nobody_who_left(lift, how):
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; o = want(x); yes(x, o); code = pick(x, o)["code"]; out(x.did, how); d = see(x, o)["driver"]; assert d["id"] == x.did and d["vehicle"]["plate"]; out(x.did, how, False)      # it runs: who comes must be known
    do(x, o, "here"); do(x, o, "riding", code=code); do(x, o, "done"); assert see(x, o)["driver"]["id"] == x.did; mine = lambda: ok(x.c.get("/lift/orders?side=driver&over=true", headers=x.d))["items"][0]["person"]; assert mine()["id"] == x.uid      # noqa: E731
    out(x.uid, how); assert mine() == {"name": "Somebody who left"}; out(x.uid, how, False)
    out(x.did, how); d = see(x, o)["driver"]; assert d["name"] == "Somebody who left" and d["avatar"] is None and "id" not in d and "plate" not in d["vehicle"]

@pytest.mark.parametrize("how", HOW)
def test_search_and_requests_leave_them_out(lift, how):
    x = lift; n = lambda: next(s["freeNow"] for s in ok(x.c.post("/lift/search", headers=x.u, json={"from": A, "to": B}))["services"] if s["service"] == "bike"); from tests.test_lift import A, B; assert n() == 2; out(x.did, how); assert n() == 1; out(x.did, how, False)      # noqa: E731
    o = want(x); yes(x, o); assert len(see(x, o)["answers"]) == 1; out(x.did, how); assert see(x, o)["answers"] == []; out(x.did, how, False)
    asked = lambda: [i["id"] for i in ok(x.c.get("/lift/work", headers=x.d))["asked"]]; assert asked() == [o["id"]]; out(x.uid, how); assert asked() == []; out(x.uid, how, False); assert asked() == [o["id"]]      # noqa: E731

@pytest.mark.parametrize("how", HOW)
def test_no_tip_page_for_a_driver_who_left(money_x, how):      # noqa: F811
    from sqlalchemy import select
    from app import lift_money as LM
    x = money_x; rule("lift_person", 0); o = want(x); yes(x, o); pick(x, o); do(x, o, "here"); do(x, o, "riding", code=see(x, o)["code"]); do(x, o, "done"); url = f"/lift-tips/lift/{o['id']}"
    with SessionLocal() as db: LM.set_tips(db, db.scalar(select(M.User).where(M.User.role == "owner")), "IN", {"amounts": [1000], "most": 5000}); db.commit()
    assert x.c.get(url, headers=x.u).status_code == 200; out(x.did, how); assert x.c.get(url, headers=x.u).status_code == 404 and x.c.post(url, headers=x.u, json={"amount": 1000, "way": "cash"}).status_code == 404

@pytest.mark.parametrize("how", HOW)
def test_help_in_danger(help_x, how):      # noqa: F811
    c, h, uid, t, tid = trust(help_x); names = lambda k, who: [i["id"] for i in call(c, "get", "/me/help-now", who)[k]]; assert names("asks", t) == [uid] and names("trusted", h) == [tid]      # noqa: E731
    out(uid, how); assert names("asks", t) == []; out(uid, how, False); call(c, "post", f"/help-now/asks/{uid}", t, yes=True)
    out(tid, how); assert names("trusted", h) == [] and call(c, "post", "/me/help-now/start", h, **AT)["running"]["told"] == 0; call(c, "post", "/me/help-now/stop", h); out(tid, how, False)
    p = f"/help-now/{call(c, 'post', '/me/help-now/start', h, **AT)['running']['id']}"; out(uid, how); assert call(c, "get", p, t)["live"]; out(uid, how, False)      # in danger is in danger
    call(c, "post", "/me/help-now/stop", h); assert call(c, "get", p, t)["live"] is False; out(uid, how); call(c, "get", p, t, 404)
