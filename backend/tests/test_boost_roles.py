"""A boost is for one's own post, so from the wallet of a business only its owner buys one; whoever may act for the business sees and ends what it pays."""
import pytest
from sqlalchemy import select
from app import biz_access as B, models as M, models_ads as A
from app import spark_boost as SB
from app.db import SessionLocal
from tests.conftest import login
from tests.test_spark_boost import creator_wallet, fake_provider, on, post  # noqa: F401

def seat(adv, uid, role):
    with SessionLocal() as db: db.merge(M.KV(ns="org_seat", key=uid, value={"orgId": adv})); db.merge(M.KV(ns="org", key=adv, value={"members": {uid: {"role": role}}})); db.commit()
def boosts():
    with SessionLocal() as db: return db.query(SB.SparkBoost).count(), db.query(A.AdWalletEntry).count()
def buy(c, h, pid): return c.post("/boosts", json={"targetKind": "post", "targetId": pid, "budget": 10000}, headers=h)
@pytest.fixture()
def shop(client, admin, dated):   # u5 opens a business account: a known adult
    on(client, admin); _, adv = creator_wallet(client, admin)
    with SessionLocal() as db: assert db.scalar(select(A.Advertiser.owner_id).where(A.Advertiser.id == adv["id"])) == "u5" and not db.scalar(select(A.Advertiser.id).where(A.Advertiser.owner_id == "u4"))
    return adv["id"], login(client, "u4@demo.vibeloop.app"), post("u4", "mine")

@pytest.mark.parametrize("role", sorted(set(B.GRANTS) - {"owner"}) + ["nobody_knows", ""])
def test_by_role(client, shop, role):
    adv, h, pid = shop; seat(adv, "u4", role); before = boosts(); r = buy(client, h, pid)
    assert r.status_code == 403 and "owner" in r.text and boosts() == before
def test_the_owner_may(client, shop):
    assert buy(client, login(client, "u5@demo.vibeloop.app"), post("u5")).status_code == 200
def test_who_has_no_seat_has_no_wallet(client, shop): assert buy(client, shop[1], shop[2]).status_code == 404
def old(adv, pid, author="u4", status="active"):
    """One that a member bought before it was refused."""
    with SessionLocal() as db: x = SB.SparkBoost(target_kind="post", target_id=pid, author_id=author, kind="paid", advertiser_id=adv, budget=10000, by="t", starts_at=1, ends_at=2**45, status=status); db.add(x); db.commit(); return x.id
def st(bid):
    with SessionLocal() as db: return db.get(SB.SparkBoost, bid).status
@pytest.mark.parametrize("author,adv_,want", [("u5", True, True), ("u4", True, False), ("u5", "gone", False), ("u5", None, False)])
def test_a_members_old_one_spends_nothing_more(client, shop, author, adv_, want):
    adv, _, pid = shop; bid = old(adv if adv_ is True else adv_, pid, author)
    with SessionLocal() as db: assert (pid in SB.live(db, "post", [pid])) is want
def test_whoever_pays_sees_it_and_ends_it(client, shop):
    adv, h, pid = shop; bid = old(adv, pid); o = login(client, "u5@demo.vibeloop.app"); ids = lambda x: [b["id"] for b in client.get("/boosts", headers=x).json()["boosts"]]
    assert bid in ids(o) and bid in ids(h) and client.get(f"/boosts/{bid}", headers=o).status_code == 200 and client.post(f"/boosts/{bid}/stop", headers=o).json()["status"] == "stopped" and st(bid) == "stopped"
@pytest.mark.parametrize("role", sorted(set(B.GRANTS) - {"owner"}) + ["", None])
def test_the_members_by_role(client, shop, role):
    adv, _, pid = shop; bid = old(adv, pid); h = login(client, "u3@demo.vibeloop.app")
    if role is not None: seat(adv, "u3", role)
    g = B.GRANTS.get(role, set()); see = "campaigns.read" in g; end = "campaigns.write" in g
    assert (client.get(f"/boosts/{bid}", headers=h).status_code == 200) is see and (bid in [b["id"] for b in client.get("/boosts", headers=h).json()["boosts"]]) is see
    r = client.post(f"/boosts/{bid}/stop", headers=h); assert r.status_code == (200 if end else 404) and st(bid) == ("stopped" if end else "active")
def test_a_finished_one_stays_finished(client, shop):
    bid = old(shop[0], shop[2], status="completed"); assert client.post(f"/boosts/{bid}/stop", headers=shop[1]).status_code == 200 and st(bid) == "completed"
def test_a_role_in_another_business_is_none_here(client, admin, shop):
    bid = old(shop[0], shop[2]); h, _ = creator_wallet(client, admin, "u2@demo.vibeloop.app"); assert client.get(f"/boosts/{bid}", headers=h).status_code == client.post(f"/boosts/{bid}/stop", headers=h).status_code == 404 and st(bid) == "active"
def funds(adv):
    from app.routes_advertisers import wallet
    with SessionLocal() as db: return wallet(db, adv)
def charge(bid, viewer="u3"):
    with SessionLocal() as db: out = SB.charge(db, db.get(SB.SparkBoost, bid), db.get(M.User, viewer)); db.commit(); return out
OWNER = {"suspended": lambda u: setattr(u, "suspended", True), "leaving": lambda u: setattr(u, "settings", {"deleteAt": 2**45}), "erased": lambda u: setattr(u, "settings", {"deletedAt": 5})}
@pytest.mark.parametrize("what", sorted(OWNER))
def test_for_an_owner_who_is_gone_nothing_is_shown_or_charged(client, shop, what):
    adv, _, _ = shop; pid = post("u5"); bid = old(adv, pid, "u5"); assert charge(bid, "u2") is True; n = funds(adv)
    with SessionLocal() as db: OWNER[what](db.get(M.User, "u5")); db.commit()
    assert charge(bid) is False and funds(adv) == n
    with SessionLocal() as db: assert SB.live(db, "post", [pid]) == {}
@pytest.mark.parametrize("change", [{"status": "stopped"}, {"status": "completed"}, {"ends_at": 2}, {"starts_at": 2**45}, {"spent": 10000}, {"advertiser_id": None}, {"author_id": "u4"}])
def test_at_charging_everything_is_asked_again(client, shop, change):
    """The page read it as live; by the time it is charged it isn't."""
    adv, _, _ = shop; bid = old(adv, post("u5"), "u5"); n = funds(adv)
    with SessionLocal() as db:
        b = db.get(SB.SparkBoost, bid)
        with SessionLocal() as other: x = other.get(SB.SparkBoost, bid); [setattr(x, k, v) for k, v in change.items()]; other.commit()
        assert SB.charge(db, b, db.get(M.User, "u3")) is False; db.commit()
    assert funds(adv) == n
def test_the_wallet_never_goes_below_zero(client, shop):
    """The price of one impression is left, eight people look at two boosts at the same moment."""
    import threading
    adv, _, _ = shop; a, b = old(adv, post("u5"), "u5"), old(adv, post("u5"), "u5")
    with SessionLocal() as db: cost = SB.price(SB.settings(db)); db.add(A.AdWalletEntry(advertiser_id=adv, kind="spend", amount=cost - funds(adv), idem="t_all")); db.commit()
    with SessionLocal() as db: people = [u.id for u in db.query(M.User).filter(M.User.id != "u5").limit(8)]
    assert funds(adv) == cost and len(people) >= 4; gate, out = threading.Barrier(len(people)), []
    def go(i, u): gate.wait(10); out.append(charge((a, b)[i % 2], u))
    ts = [threading.Thread(target=go, args=x) for x in enumerate(people)]; [t.start() for t in ts]; [t.join(30) for t in ts]
    assert len(out) == len(people) and out.count(True) == 1 and funds(adv) == 0
@pytest.mark.parametrize("row", ["boost", "advertiser"])
def test_charging_waits_for_nobody(client, shop, row):
    """A page has several boosts, another page has them the other way round: no circle, because nothing is waited for."""
    import threading
    adv, _, _ = shop; bid = old(adv, post("u5"), "u5"); out, n = [], funds(adv)
    with SessionLocal() as a:
        a.get(SB.SparkBoost, bid, with_for_update=True) if row == "boost" else a.get(A.Advertiser, adv, with_for_update=True)
        t = threading.Thread(target=lambda: out.append(charge(bid))); t.start(); t.join(5); late = t.is_alive(); a.rollback()
    t.join(10); assert not late and out == [False] and funds(adv) == n and charge(bid) is True
def test_an_awarded_one_ends_at_its_number(client, shop):
    with SessionLocal() as db: x = SB.SparkBoost(target_kind="post", target_id=shop[2], author_id="u4", kind="awarded", max_impressions=1, by="t", starts_at=1, ends_at=2**45); db.add(x); db.commit(); bid = x.id
    assert [charge(bid, "u3"), charge(bid, "u2")] == [True, False] and st(bid) == "completed"
def _doors(root):
    """Routes outside /business/ whose handler reaches a business helper, as {function name: path}. Calls are followed through the
    module's own functions, `from .x import y` (also through re-exports), `from . import x` module aliases (x.fn()), and until nothing changes."""
    import ast, pathlib
    root = pathlib.Path(root).resolve(); BASE = {"my_adv", "role_in", "resolve_business"}
    defs, imp, mods = {}, {}, {}
    for p in root.rglob("*.py"):
        t = ast.parse(p.read_text()); im, mm = {}, {}
        for f in ast.walk(t):
            if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)): defs.setdefault((p, f.name), f)
        for n in ast.walk(t):
            if not isinstance(n, ast.ImportFrom): continue
            for a in n.names:
                if n.level and n.module: im[a.asname or a.name] = (root / f"{n.module}.py", a.name)
                elif n.level and n.module is None and (root / f"{a.name}.py").exists(): mm[a.asname or a.name] = root / f"{a.name}.py"
                elif n.level and n.module is None: im[a.asname or a.name] = (root / "__init__.py", a.name)
                elif n.module and n.module.startswith("app."): im[a.asname or a.name] = (root / (n.module[4:].replace(".", "/") + ".py"), a.name)
        imp[p], mods[p] = im, mm
    def resolve(p, name, seen=()):
        if (p, name) in defs: return (p, name)
        tgt = imp.get(p, {}).get(name)
        return resolve(tgt[0], tgt[1], (*seen, (p, name))) if tgt and (tgt[0], tgt[1]) not in seen else None
    def callees(p, f):
        out = set()
        for n in ast.walk(f):
            if not isinstance(n, ast.Call): continue
            if isinstance(n.func, ast.Name): out.add(resolve(p, n.func.id) or (None, n.func.id))
            elif isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) and n.func.value.id in mods.get(p, {}):
                out.add(resolve(mods[p][n.func.value.id], n.func.attr) or (None, n.func.attr))
            elif isinstance(n.func, ast.Attribute): out.add((None, n.func.attr))
        return out
    hits = lambda c, biz: c[1] in BASE or c in biz
    biz, changed = set(), True
    while changed:
        changed = False
        for k, f in defs.items():
            if k not in biz and any(hits(c, biz) for c in callees(k[0], f)): biz.add(k); changed = True
    seen = {}
    for (p, n), f in defs.items():
        for d in f.decorator_list:
            if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr in ("get", "post", "put", "patch", "delete") and d.args and isinstance(d.args[0], ast.Constant):
                if any(hits(c, biz) for c in callees(p, f)) and not str(d.args[0].value).startswith("/business/"): seen[n] = str(d.args[0].value)
    return seen


def test_every_other_door_to_a_business_is_under_business():
    """The middleware asks the role only under /business/. Whoever reaches a business elsewhere is listed here with who asks."""
    seen = _doors(pathlib.Path(B.__file__).parent)
    assert seen == {"mine": "/boosts", "one": "/boosts/{bid}", "stop_mine": "/boosts/{bid}/stop", "buy": "/boosts",      # mine, one, stop: the role (_business, _theirs); buy: the owner only
                    "export_csv": "/lead-forms/{fid}/export.csv", "export_file": "/lead-forms/{fid}/export.{fmt}",
                    "create": "/briefs",      # marketplace brief (develop #180): the owner only, like buy
                    "bridge": "/bridge"}, seen      # Vibe Bridge: the leads part only for a business role with leads.read (biz_access.GRANTS); the rest is the person's own


def test_doors_are_found_through_reexports_aliases_and_long_chains(tmp_path):
    pkg = tmp_path
    (pkg / "helper.py").write_text("def my_adv(u):\n    return u\n\ndef do_thing(u):\n    return my_adv(u)\n")
    (pkg / "mid.py").write_text("from .helper import my_adv\n")                       # (a) re-export through a third module
    (pkg / "chain.py").write_text("from .mid import my_adv\n\ndef deep(u):\n    return my_adv(u)\n")
    (pkg / "alias.py").write_text("from . import helper as H\n\ndef via_alias(u):\n    return H.do_thing(u)\n")   # (b) H.fn(), fn not in the base set
    for i in range(11):                                                                 # (c) twelve hops, more than the old six rounds
        (pkg / f"c{i}.py").write_text(f"from .c{i + 1} import hop as nxt\n\ndef hop(u):\n    return nxt(u)\n")
    (pkg / "c11.py").write_text("from .chain import deep\n\ndef hop(u):\n    return deep(u)\n")
    (pkg / "routes_a.py").write_text(
        "from fastapi import APIRouter\nfrom .chain import deep\nfrom .alias import via_alias\nfrom .c0 import hop\nrouter = APIRouter()\n\n"
        "@router.get('/a/deep')\ndef a_deep(u):\n    return deep(u)\n\n"
        "@router.get('/a/alias')\ndef a_alias(u):\n    return via_alias(u)\n\n"
        "@router.get('/a/long')\ndef a_long(u):\n    return hop(u)\n\n"
        "@router.get('/a/none')\ndef a_none(u):\n    return u\n")
    got = _doors(pkg)
    assert got == {"a_deep": "/a/deep", "a_alias": "/a/alias", "a_long": "/a/long"}, got
