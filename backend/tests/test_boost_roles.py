"""A boost is paid from the wallet of the business: only a role that may start campaigns there, and not for an owner who is leaving."""
import pytest
from sqlalchemy import select
from app import biz_access as B, models as M, models_ads as A
from app import spark_boost as SB
from app.db import SessionLocal
from tests.conftest import login
from tests.test_spark_boost import creator_wallet, fake_provider, on, post  # noqa: F401

MAY = {"owner", "admin", "campaign_manager", "manager"}
def seat(adv, uid, role):
    with SessionLocal() as db: db.merge(M.KV(ns="org_seat", key=uid, value={"orgId": adv})); db.merge(M.KV(ns="org", key=adv, value={"members": {uid: {"role": role}}})); db.commit()
def boosts():
    with SessionLocal() as db: return db.query(SB.SparkBoost).count(), db.query(A.AdWalletEntry).count()
def buy(c, h, pid): return c.post("/boosts", json={"targetKind": "post", "targetId": pid, "budget": 10000}, headers=h)
@pytest.fixture()
def shop(client, admin):
    on(client, admin); _, adv = creator_wallet(client, admin)
    with SessionLocal() as db: assert db.scalar(select(A.Advertiser.owner_id).where(A.Advertiser.id == adv["id"])) == "u5" and not db.scalar(select(A.Advertiser.id).where(A.Advertiser.owner_id == "u4"))
    return adv["id"], login(client, "u4@demo.vibeloop.app"), post("u4", "mine")

@pytest.mark.parametrize("role", sorted(set(B.GRANTS) - {"owner"}) + ["nobody_knows", ""])
def test_by_role(client, shop, role):
    adv, h, pid = shop; seat(adv, "u4", role); before = boosts(); r = buy(client, h, pid)
    if role in MAY: assert r.status_code == 200 and boosts()[0] == before[0] + 1, r.text
    else: assert r.status_code == 403 and "role" in r.text and boosts() == before
def test_the_owner_may(client, shop):
    assert buy(client, login(client, "u5@demo.vibeloop.app"), post("u5")).status_code == 200
def test_who_has_no_seat_has_no_wallet(client, shop): assert buy(client, shop[1], shop[2]).status_code == 404
@pytest.mark.parametrize("st", [{"deleteAt": 2**45}, {"deletedAt": 5}])
def test_not_from_the_wallet_of_an_owner_who_leaves(client, shop, st):
    adv, h, pid = shop; seat(adv, "u4", "admin"); before = boosts()
    with SessionLocal() as db: u = db.get(M.User, "u5"); u.settings = {**(u.settings or {}), **st}; db.commit()
    r = buy(client, h, pid); assert r.status_code == 403 and "closing" in r.text and boosts() == before
def test_every_other_door_to_a_business_is_under_business():
    """The middleware asks the role only under /business/: whoever calls my_adv elsewhere must ask biz_can in the same function."""
    import ast, pathlib
    out = set()
    for p in pathlib.Path(B.__file__).parent.rglob("*.py"):
        for f in ast.walk(ast.parse(p.read_text())):
            if not isinstance(f, ast.FunctionDef): continue
            paths = [d.args[0].value for d in f.decorator_list if isinstance(d, ast.Call) and d.args and isinstance(d.args[0], ast.Constant)]
            names = {n.func.id for n in ast.walk(f) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
            if "my_adv" in names and paths and not all(str(x).startswith("/business/") for x in paths): out.add((f.name, "biz_can" in names))
    assert out == {("buy", True)}, out
