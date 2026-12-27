"""A boost is for one's own post, so from the wallet of a business only its owner buys one; whoever may act for the business sees and ends what it pays."""
import pathlib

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
    module's own functions and imports (`from .x import y`, `from app.x import y`, `from app import x`, `import app.x as y`,
    `__import__("app.x", ...).fn()`), through re-exports, to a fixed point. A call that can't be resolved to a module still
    counts when its name is a business helper, so the check errs towards flagging."""
    import ast, pathlib
    root = pathlib.Path(root).resolve(); BASE = {"my_adv", "role_in", "resolve_business"}
    defs, imp, mods = {}, {}, {}
    def mod_of(name):   # "app.x.y" -> the file, or the package directory for "app"
        parts = name.split(".")
        if parts[0] != "app": return None
        q = root.joinpath(*parts[1:]) if len(parts) > 1 else root
        return q.with_suffix(".py") if len(parts) > 1 and q.with_suffix(".py").exists() else (q if q.is_dir() else None)
    for p in root.rglob("*.py"):
        t = ast.parse(p.read_text()); im, mm = {}, {}
        for f in ast.walk(t):
            if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)): defs.setdefault((p, f.name), f)
        for n in ast.walk(t):
            if isinstance(n, ast.Import):
                for a in n.names:
                    if a.asname and mod_of(a.name): mm[a.asname] = mod_of(a.name)
                    elif not a.asname and a.name == "app": mm["app"] = root
            elif isinstance(n, ast.ImportFrom):
                for a in n.names:
                    if n.level and n.module: im[a.asname or a.name] = (root / f"{n.module}.py", a.name)
                    elif n.level and n.module is None and (root / f"{a.name}.py").exists(): mm[a.asname or a.name] = root / f"{a.name}.py"
                    elif n.level and n.module is None: im[a.asname or a.name] = (root / "__init__.py", a.name)
                    elif n.module and n.module.startswith("app."): im[a.asname or a.name] = (root / (n.module[4:].replace(".", "/") + ".py"), a.name)
                    elif n.module == "app" and mod_of("app." + a.name): mm[a.asname or a.name] = mod_of("app." + a.name)
        imp[p], mods[p] = im, mm
    def modexpr(p, e):
        if isinstance(e, ast.Name): return mods.get(p, {}).get(e.id)
        if isinstance(e, ast.Attribute):
            base = modexpr(p, e.value)
            if base is not None and base.is_dir() and (base / f"{e.attr}.py").exists(): return base / f"{e.attr}.py"
            if base is not None and base.is_dir() and (base / e.attr).is_dir(): return base / e.attr
            return None
        if isinstance(e, ast.Call) and isinstance(e.func, ast.Name) and e.func.id == "__import__" and e.args and isinstance(e.args[0], ast.Constant):
            return mod_of(e.args[0].value)
        return None
    def resolve(p, name, seen=()):
        if (p, name) in defs: return (p, name)
        tgt = imp.get(p, {}).get(name)
        return resolve(tgt[0], tgt[1], (*seen, (p, name))) if tgt and (tgt[0], tgt[1]) not in seen else None
    def callees(p, f):
        out = set()
        for n in ast.walk(f):
            if not isinstance(n, ast.Call): continue
            fn = n.func
            if isinstance(fn, ast.Name): out.add(resolve(p, fn.id) or (None, fn.id))
            elif isinstance(fn, ast.Attribute):
                m = modexpr(p, fn.value)
                if m is not None and m.is_file(): out.add(resolve(m, fn.attr) or (None, fn.attr))
                else: out.add(("attr", fn.attr))
        return out
    def hits(c, biz, names): return c[1] in BASE or c in biz or (c[0] is None and c[1] in names)   # a bare name that resolves nowhere
    seeds = {n for (p, n) in defs if p.name in ("biz_access.py", "spark_boost.py", "business_brands.py", "routes_leadforms.py")}
    biz, changed = set(), True
    while changed:
        changed = False
        names = seeds
        for k, f in defs.items():
            if k not in biz and any(hits(c, biz, names) for c in callees(k[0], f)): biz.add(k); changed = True
    names = seeds
    seen = set()
    for (p, n), f in defs.items():
        for d in f.decorator_list:
            if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr in ("get", "post", "put", "patch", "delete") and d.args and isinstance(d.args[0], ast.Constant):
                if any(hits(c, biz, names) for c in callees(p, f)) and not str(d.args[0].value).startswith("/business/"): seen.add(f"{p.name}:{n} {d.args[0].value}")
    return sorted(seen)


# The shop and our own apps (16 Dec), read by vibeloop9: a store isn't a business account. Every route with a store asks shop_base.store_of (its owner or the role the owner gave, the same 404
# for everybody else), or shop_print.store_for / shop_base.store_open for a customer; a buyer's or a driver's own order, booking, parcel or job is found by their own id. Media files are opened by media_scope's rules.
SHOP_DOORS = [      # where a customer came from (vibeloop5, 27 Dec): growth and on_order ask shop_base.store_of first, with their roles; ask and said are the buyer's own order (_mine: anybody else gets 404); came and a comment only keep the person's own first door, and role_in there leaves the store's own people out
    "main.py:comment /posts/{pid}/comments", "shop_doors.py:ask /shop/orders/{oid}/door", "shop_doors.py:came /shop/stores/{sid}/door", "shop_doors.py:chat_came /conv/{cid}/door", "catering_money.py:join_fees /catering/join", "shop_chat_order.py:get_menu /shop/stores/{sid}/chat-menu", "shop_chat_order.py:put_menu /shop/stores/{sid}/chat-menu", "catering_money.py:join_pay /catering/join/{kind}/pay", "catering_routes.py:bookings /catering/bookings", "catering_routes.py:desk /catering/stores/{sid}/desk", "catering_routes.py:move /catering/bookings/{bid}/{step}", "catering_routes.py:my_setup /catering/stores/{sid}", "catering_routes.py:one /catering/bookings/{bid}", "catering_routes.py:paper_pdf /catering/bookings/{bid}/papers/{kind}.pdf", "catering_routes.py:papers /catering/bookings/{bid}/papers", "catering_routes.py:put_setup /catering/stores/{sid}", "shop_doors.py:growth /shop/stores/{sid}/growth", "shop_doors.py:on_order /shop/stores/{sid}/orders/{pid}/door", "shop_doors.py:said /shop/orders/{oid}/parts/{pid}/door",
    "home_more.py:requests /home/requests", "home_more.py:answer /home/requests/{bid}/{word}", 
    # money sent to a store (vl15, 27 Dec): shop_base.store_of with the "accounts" role first; one store's own payments and questions
    "money_sending.py:store_sent /shop/stores/{sid}/money/sent", "money_sending.py:store_statement /shop/stores/{sid}/money/statement", "money_sending.py:store_ask /shop/stores/{sid}/money/ask",
    # tables, the waiting list and booking days (vl15, 27 Dec): shop_base.store_of first, "orders" for the floor, "manager" for the drawing; pay is the customer's own booking (shop_book._mine), a store gets 404
    "shop_arrive.py:get_arrive /shop/stores/{sid}/arrive", "shop_arrive.py:put_arrive /shop/stores/{sid}/arrive", "shop_arrive.py:put_way /shop/bookings/{bid}/way", "shop_arrive.py:drop_way /shop/bookings/{bid}/way",      # shop_base.store_of first; a way is the customer's own booking (shop_book._mine), a store gets 404 (vibeloop2, 27 Dec)
    "shop_tables.py:get_tables /shop/stores/{sid}/tables", "shop_tables.py:put_tables /shop/stores/{sid}/tables", "shop_tables.py:put_state /shop/stores/{sid}/tables/{tid}/state", "shop_tables.py:get_seating /shop/stores/{sid}/seating", "shop_tables.py:sit /shop/stores/{sid}/seating/sit", "shop_tables.py:move /shop/stores/{sid}/seating/move", "shop_tables.py:left /shop/stores/{sid}/seating/{take}/left", "shop_wait.py:add /shop/stores/{sid}/wait/add", "shop_wait.py:store_list /shop/stores/{sid}/wait/list", "shop_wait.py:store_step /shop/stores/{sid}/wait/{wid}/{step}", "shop_book_more.py:days /shop/stores/{sid}/booking/days", "shop_book_more.py:pay /shop/booking/{bid}/pay",
    # home services (vibeloop8): _ours lets in only the two sides of that visit, the store side through store_of; the helper's own page asks store_of for "manager"
    "home_services.py:gate_pass /home/bookings/{bid}/pass", "home_services.py:move /home/bookings/{bid}/{step}", "home_services.py:one /home/bookings/{bid}", "home_services.py:page /home/stores/{sid}", "home_services.py:put_page /home/stores/{sid}", "home_services.py:receipt /home/bookings/{bid}/receipt",
    
    # read by vibeloop9, 16 Dec: shop_book._mine (the booking's own customer, or its store's people); a parcel is its sender's own (the key begins with their id), and a store's number in it goes through shop_base.store_of
    "shop_book.py:calendar /shop/bookings/{bid}/calendar.ics", "shop_parcels.py:book /shop/parcels", "shop_parcels.py:see /shop/parcels/ways", "shop_parcels.py:sent /shop/parcels/{pid}/sent",
    # read by vibeloop7, 16 Dec: ad pictures of the store's own products; _store asks shop_base.store_of with the "products" role, then the switches
    "shop_hygiene.py:appeal /shop/stores/{sid}/hygiene/{cid}/appeal", "shop_hygiene.py:mine /shop/stores/{sid}/hygiene", "shop_hygiene.py:photo /shop/stores/{sid}/hygiene/{cid}/photos/{slot}", "shop_hygiene.py:send /shop/stores/{sid}/hygiene/{cid}/send",
    "shop_many_pictures.py:make /shop/stores/{sid}/many-pictures", "shop_many_pictures.py:may /shop/stores/{sid}/many-pictures",
    # read by vibeloop1, 16 Dec: each asks shop_base.store_of first (the store's own people, the same 404 for everybody else)
    # read by vibeloop9, 16 Dec: both start with _store, which is shop_base.store_of with the "products" role; only products of that store are taken
    "own_raji.py:grow /shop/stores/{sid}/grow", "own_raji.py:one_list /shop/stores/{sid}/one-list", "shop_banners.py:pay /shop/stores/{sid}/banners/{bid}/pay", "shop_banners.py:report /shop/stores/{sid}/banners/report",
    "own_apps.py:jobs /own-jobs", "own_apps.py:join /own-apps/{aid}/join", "own_apps.py:step /own-jobs/{jid}/{step}", "photo_paper_extras.py:film /media/moving/{name}", "routes_media.py:serve /media/{name}",
    "routes_shop.py:add_repeat /shop/repeats", "routes_shop.py:patch_repeat /shop/repeats/{rid}", "routes_shop_store.py:add_many /shop/stores/{sid}/products/many", "routes_shop_store.py:add_product /shop/stores/{sid}/products",
    "routes_shop_store.py:answer /shop/stores/{sid}/orders/{pid}/problem/{rid}/answer", "routes_shop_store.py:close_store /shop/stores/{sid}/close", "routes_shop_store.py:drop_staff /shop/stores/{sid}/staff/{uid}",
    "routes_shop_store.py:one_order /shop/stores/{sid}/orders/{pid}", "routes_shop_store.py:open_store /shop/stores/{sid}/open", "routes_shop_store.py:orders /shop/stores/{sid}/orders",
    "routes_shop_store.py:papers /shop/stores/{sid}/papers", "routes_shop_store.py:patch_product /shop/stores/{sid}/products/{pid}", "routes_shop_store.py:patch_store /shop/stores/{sid}",
    "routes_shop_store.py:pause_store /shop/stores/{sid}/pause", "routes_shop_store.py:post_stock /shop/stores/{sid}/stock", "routes_shop_store.py:products /shop/stores/{sid}/products",
    "routes_shop_store.py:put_staff /shop/stores/{sid}/staff/{uid}", "routes_shop_store.py:put_variants /shop/stores/{sid}/products/{pid}/variants", "routes_shop_store.py:read_paper /shop/stores/{sid}/papers/{paper}/read",
    "routes_shop_store.py:send_store /shop/stores/{sid}/send", "routes_shop_store.py:staff /shop/stores/{sid}/staff", "routes_shop_store.py:step /shop/stores/{sid}/orders/{pid}/{step}",
    "routes_shop_store.py:stock /shop/stores/{sid}/stock", "routes_shop_store.py:stock_lines /shop/stores/{sid}/stock/{pid}", "shop_alerts.py:alerts /shop/stores/{sid}/alerts",
    "shop_alerts.py:set_alerts /shop/stores/{sid}/alerts", "shop_banner_money.py:level /shop/stores/{sid}/level", "shop_banners.py:book /shop/stores/{sid}/banners", "shop_banners.py:cancel /shop/stores/{sid}/banners/{bid}/cancel",
    "shop_banners.py:change /shop/stores/{sid}/banners/{bid}/creative", "shop_banners.py:mine /shop/stores/{sid}/banners", "shop_banners.py:places /shop/stores/{sid}/banners/places",
    "shop_banners.py:stop /shop/stores/{sid}/banners/{bid}/stop", "shop_book.py:bookings /shop/bookings", "shop_book.py:move /shop/bookings/{bid}/{step}", "shop_book.py:offered /shop/stores/{sid}/booking",
    "shop_book.py:one /shop/bookings/{bid}", "shop_book.py:put_offer /shop/stores/{sid}/booking", "shop_brands.py:mine /shop/stores/{sid}/brands", "shop_brands.py:send /shop/stores/{sid}/brands",
    "shop_guides.py:my_guides /shop/guides", "shop_help.py:ask /shop/help/ask", "shop_help.py:voice /shop/help/voice", "shop_keys.py:add_products /stores/{sid}/products", "shop_links.py:ask /shop/stores/{sid}/links/ask",
    "shop_links.py:check_now /shop/stores/{sid}/links/{pid}/check", "shop_links.py:look /shop/stores/{sid}/links/look", "shop_links.py:mine /shop/stores/{sid}/links", "shop_links.py:pictures /shop/stores/{sid}/links/pictures",
    "shop_live.py:interest /shop/live/interest", "shop_pay.py:add_cash /shop/stores/{sid}/cash", "shop_pay.py:add_offer /shop/stores/{sid}/offers", "shop_pay.py:cash /shop/stores/{sid}/cash",
    "shop_pay.py:offers /shop/stores/{sid}/offers", "shop_pay.py:plans /shop/plans", "shop_pay.py:share_offer /shop/stores/{sid}/offers/{oid}/share", "shop_pay.py:stop_offer /shop/stores/{sid}/offers/{oid}/stop", "shop_pay.py:store_bill /shop/stores/{sid}/orders/{pid}/bill",
    "shop_pay.py:store_money /shop/stores/{sid}/money", "shop_pay.py:store_report /shop/stores/{sid}/reports/{name}", "shop_pay.py:take_plan /shop/plans/{pid}/take", "shop_reading.py:read_paper /shop/stores/{sid}/papers/read",
    "shop_reading.py:read_slip /shop/stores/{sid}/slip/read", "shop_reviews.py:answer /shop/stores/{sid}/reviews/{rid}/answer", "shop_reviews.py:of_store /shop/stores/{sid}/reviews",
    "shop_reviews.py:reviews /shop/products/{pid}/reviews", "shop_reviews.py:write /shop/products/{pid}/reviews", "shop_store_reviews.py:one /shop/ratings/{about}/{ref}", "shop_store_reviews.py:ratings /shop/stores/{sid}/ratings", "shop_store_reviews.py:write /shop/ratings", "shop_send.py:choice /shop/sends/{pid}/choice", "shop_send.py:counters /shop/stores/{sid}/counters",
    "shop_send.py:get_days /shop/stores/{sid}/send-days", "shop_send.py:get_send /shop/sends/{pid}", "shop_send.py:got /shop/sends/{pid}/got", "shop_send.py:put_days /shop/stores/{sid}/send-days",
    "shop_hubs.py:set_hub /shop/stores/{sid}/hub", "shop_hubs.py:move /shop/stores/{sid}/hub-move", "shop_gap20.py:weighed /shop/stores/{sid}/parts/{pid}/lines/{lid}/weighed", "shop_gap20.py:put_bb /shop/stores/{sid}/products/{pid}/best-before", "shop_gap20.py:list_bb /shop/stores/{sid}/best-before", "shop_order_split.py:split /shop/stores/{sid}/parts/{pid}/split", "shop_order_split.py:later_step /shop/stores/{sid}/parts/{pid}/later", "shop_gift_wrap.py:store_gift /shop/stores/{sid}/parts/{pid}/gift", "shop_order_split.py:store_cut /shop/stores/{sid}/parts/{pid}/lines/{lid}/cancel", "shop_more.py:more /shop/stores/{sid}/products/{pid}/more", "shop_more.py:set_more /shop/stores/{sid}/products/{pid}/more", "shop_send.py:sent /shop/sends/{pid}/sent", "shop_store_tools.py:busy /shop/stores/{sid}/kitchen/busy", "shop_store_tools.py:cook /shop/stores/{sid}/kitchen", "shop_store_tools.py:finished /shop/stores/{sid}/kitchen/finished",
    "shop_store_tools.py:first /shop/stores/{sid}/kitchen/first", "shop_store_tools.py:kitchen /shop/stores/{sid}/kitchen", "shop_store_tools.py:limits /shop/stores/{sid}/kitchen/limits", "shop_store_tools.py:look /shop/stores/{sid}/photos/look", "shop_store_tools.py:names /shop/stores/{sid}/names",
    "shop_store_tools.py:read_it /shop/stores/{sid}/products/read", "shop_store_tools.py:read_list /shop/stores/{sid}/list/read", "shop_store_tools.py:sort_photos /shop/stores/{sid}/photos/sort",
    "shop_store_tools.py:today /shop/stores/{sid}/today",
    # vibeloop5, 21 Dec: counter QR; "mine" = the asker's own store, else the store must be the asker's (owner_id check), switch counterQr OFF
    "money_next.py:counter_qr /shop/stores/{sid}/counter-qr",
    # vibeloop5, 22 Dec: biz_money.py, shop_base.store_of with the accounts/orders role first, then a shop part switch
    "biz_money.py:closing /shop/stores/{sid}/closing", "biz_money.py:gst_month /shop/stores/{sid}/gst-month", "biz_money.py:khata_remind /shop/stores/{sid}/khata/{buyer}/remind", "biz_money.py:morning /shop/stores/{sid}/morning",
    # read by vibeloop6, 16 Dec: shop_base.store_of with the "orders" role first, then the order must be that store's
    "shop_order_times.py:new_code /shop/stores/{sid}/hand-code/{pid}",
    # read by vibeloop4, 17 Dec: shop_base.store_of with the "accounts" role first
    # read by vibeloop8, 21 Dec (more_parts.py): each asks shop_base.store_of with the "products" or "orders" role first; try_list lets a buyer see only their own asks
    "more_parts.py:live_hour_put /shop/stores/{sid}/live-hour", "more_parts.py:maker_put /shop/stores/{sid}/maker", "more_parts.py:story_put /shop/stores/{sid}/story",
    "more_parts.py:try_answer /shop/stores/{sid}/try/{tid}/answer", "more_parts.py:try_list /shop/stores/{sid}/try",
    # read by vibeloop8, 21 Dec (shop_growth.py): _need asks shop_base.store_of with the "products" or "accounts" role first, then the switches
    "shop_growth.py:feed /shop/stores/{sid}/feed", "shop_growth.py:funnel /shop/stores/{sid}/funnel", "shop_growth.py:sales /shop/stores/{sid}/sales",
    # read by LoopVib15, 27 Dec: ingredients and suppliers; _need and _store ask shop_base.store_of with the stock, accounts or manager role first, then the switch
    "shop_pantry.py:listed /shop/stores/{sid}/pantry", "shop_pantry.py:put_settings /shop/stores/{sid}/pantry/settings", "shop_pantry.py:new /shop/stores/{sid}/pantry", "shop_pantry.py:waste /shop/stores/{sid}/pantry/waste", "shop_pantry.py:dishes /shop/stores/{sid}/pantry/dishes", "shop_pantry.py:put_dish /shop/stores/{sid}/pantry/dishes/{pid}", "shop_pantry.py:one /shop/stores/{sid}/pantry/{iid}", "shop_pantry.py:patch /shop/stores/{sid}/pantry/{iid}", "shop_pantry.py:remove /shop/stores/{sid}/pantry/{iid}", "shop_pantry.py:move /shop/stores/{sid}/pantry/{iid}/moves", "shop_supply.py:set_one /shop/stores/{sid}/suppliers/one", "shop_supply.py:remove /shop/stores/{sid}/suppliers/{i}", "shop_supply.py:one /shop/stores/{sid}/suppliers/{i}", "shop_supply.py:suggest /shop/stores/{sid}/supply/suggest", "shop_supply.py:add_file /shop/stores/{sid}/supply/files", "shop_supply.py:bill /shop/stores/{sid}/supply/bills", "shop_supply.py:paid /shop/stores/{sid}/supply/paid", "shop_supply.py:fault /shop/stores/{sid}/supply/faults", "shop_supply.py:settle /shop/stores/{sid}/supply/papers/{i}/settle", "shop_supply.py:papers /shop/stores/{sid}/supply/papers", "shop_supply.py:papers_file /shop/stores/{sid}/supply/papers.csv", "shop_supply.py:paper_file /shop/stores/{sid}/supply/papers/{i}/file",
    "shop_quick.py:missing /shop/stores/{sid}/orders/{pid}/lines/{lid}/missing", "shop_fee_papers.py:months /shop/stores/{sid}/fee-papers", "shop_fee_papers.py:one /shop/stores/{sid}/fee-papers/{month}",
    # read by vibeloop1, 27 Dec: each asks shop_base.store_of first (days: anyone of the store; pickups: "orders"; the ones that write: "manager", with the row locked)
    "shop_days.py:days /shop/stores/{sid}/days", "shop_days.py:drop_day /shop/stores/{sid}/days/{rid}", "shop_days.py:put_day /shop/stores/{sid}/days",
    # read by vibeloop1, 27 Dec: all prices of a store ask store_of with the "products" role first (tests/test_shop_two_stores.py walks them); own questions on forms: the caller's own answers, a store's only with the "owner" role
    "shop_price_many.py:prices /shop/stores/{sid}/prices", "shop_price_many.py:change /shop/stores/{sid}/prices/change", "shop_price_many.py:undo /shop/stores/{sid}/prices/undo", "staff_fields.py:more /forms/{form}/more", "staff_fields.py:answer /forms/{form}/more",
    # vibeloop14, 27 Dec: shop_base.store_of with the "owner" role first
    "shop_place.py:get_place /shop/stores/{sid}/place", "shop_place.py:put_gallery /shop/stores/{sid}/gallery",      # the "manager" role first
    # live bids (vibeloop14, 27 Dec): the store's two ask store_of / _may_sell for the "products" role and _own the product; the three for buyers take only a product they can see and tell nobody who bids
    "shop_bids.py:bids /shop/bids", "shop_bids.py:look /shop/products/{pid}/bid", "shop_bids.py:bid /shop/products/{pid}/bid", "shop_bids.py:get_lot /shop/stores/{sid}/products/{pid}/bid", "shop_bids.py:set_lot /shop/stores/{sid}/products/{pid}/bid",
    "shop_checks.py:get_contact /shop/stores/{sid}/contact", "shop_checks.py:put_contact /shop/stores/{sid}/contact",
    # test stores: shop_trial._store asks first: the store's own orders role, or a named tester, and only while the test runs; the list shows only those stores
    "shop_trial.py:one /shop/trials/{sid}", "shop_trial.py:order /shop/trials/{sid}/orders", "shop_trial.py:step /shop/trials/{sid}/orders/{oid}/{step}", "shop_trial.py:trials /shop/trials",
    "shop_pickup.py:pickups /shop/stores/{sid}/pickups", "shop_pickup.py:put_hours /shop/stores/{sid}/pickup-hours",
]

def test_every_other_door_to_a_business_is_under_business():
    """The middleware asks the role only under /business/. Whoever reaches a business elsewhere is listed here with who asks.
    Keyed by module, function and route, so two handlers with one name can't swap places.
    The 8 confirmed doors come first (spark_boost: the role or the owner; lead forms: the leads role; marketplace: the owner; Vibe Bridge:
    the leads part only for a business role with leads.read). The rest are flagged by name only: each calls a bare name the check can't
    resolve in its module, and that name is also a business helper. Each still needs its own review.
    ACCEPTED GAP: unresolved attribute calls on unknown objects aren't followed. The real guard for business data is the runtime role
    check (biz_access); this static test is a second net."""
    seen = _doors(pathlib.Path(B.__file__).parent)
    assert seen == sorted([*SHOP_DOORS,
        # message plans (vibeloop3): _seat asks the role for campaigns.write at each call; the admin ones ask the staff right
        "biz_plan.py:decide /admin/message-plans/{owner}/{pid}/{what}", "biz_plan.py:desk /admin/message-plans", "biz_plan.py:drop /me/message-plans/{pid}", "biz_plan.py:one /me/message-plans/{pid}", "biz_plan.py:plans /me/message-plans", "biz_plan.py:set_rules /admin/message-plans", "biz_plan.py:step /me/message-plans/{pid}/{what}", "biz_plan.py:write /me/message-plans/{pid}",
        # linked apps (page 99, crossAccounts): role_in gives only the caller's own business or team; the answer holds its name for the label beside the caller's own account, nothing else of it
        "cross_post.py:again /posts/{pid}/cross/{svc}/again", "cross_post.py:check /me/cross/telegram/check", "cross_post.py:mine /me/cross", "cross_post.py:pick /me/cross/{svc}/place", "cross_post.py:send /posts/{pid}/cross", "cross_post.py:status /posts/{pid}/cross", "cross_post.py:whose /me/cross/{svc}/for",
        "routes_uploads.py:start /uploads",      # LoopVib15, 26 Dec: avatar_use.used_in only looks up whether the caller's own used files are marked AI-made; no business data in or out
        "ads_free.py:get_allowed /ads/allowed",      # free ads (vibeloop4, 26 Dec): role_in gives only the caller's own business or team; it answers what they may make, no numbers of the business
        # read by vibeloop1, 26 Dec: a flash sale's waiting room (fair_queue._own: store_of with the "products" role), what runs out soon (store_of with "stock"), resting parts (staff with "config")
        # turning photos (spin_view._seller: store_of with the "products" role, then the product is this store's own)
        "spin_view.py:store_look /shop/stores/{sid}/products/{pid}/spin", "spin_view.py:store_set /shop/stores/{sid}/products/{pid}/spin", "spin_view.py:store_drop /shop/stores/{sid}/products/{pid}/spin",
        "fair_queue.py:store_look /shop/stores/{sid}/products/{pid}/room", "fair_queue.py:store_set /shop/stores/{sid}/products/{pid}/room", "stock_ahead.py:look /shop/stores/{sid}/ahead",
        "step_down.py:by_hand /admin/step-down/level", "step_down.py:look /admin/step-down", "step_down.py:put /admin/step-down",
        "post_tools.py:put_wa /me/wa-button",      # WhatsApp button (vibeloop4, 26 Dec): only the person's own short link (links_more.make_short); reaches no business
        "enterprise_campaigns.py:check /ent/campaigns/check",      # Enterprise (vibeloop4): WRITE asks the company role campaigns.write; it only checks, writes nothing
        "shop_finding.py:choose /shop/stores/{sid}/cuisines", "shop_finding.py:mine /shop/stores/{sid}/cuisines",      # what a store cooks (vibeloop13, 27 Dec): store_of asks the store's own role "manager"; test_shop_finding tries it as a stranger (404)
        "shop_flash.py:get_flash /shop/stores/{sid}/products/{pid}/flash", "shop_flash.py:set_flash /shop/stores/{sid}/products/{pid}/flash",      # flash sale (vibeloop6): store_of / _may_sell ask the store's own role, _own the product
        "rji_zero.py:ask /raji/ask",      # RAJI 1.0 (vibeloop6, 26 Dec): "why was my ad refused" (raji_ads.why_refused) asks the role for campaigns.read and reads only the person's own business
        "raji_hush.py:hush_find /rji/hush/find",      # RAJI in Hush (vibeloop10): reaches businesses only through search_all finders, each with its own rule
        "shop_loyalty.py:opt_in /shop/stores/{sid}/loyalty", "shop_loyalty.py:opt_state /shop/stores/{sid}/loyalty",      # loyalty (vibeloop10): store_of with the manager right; spend reads only an open opted-in store      # RAJI in Hush (vibeloop10): reaches businesses only through search_all finders, each with its own rule
        "routes_shop_store.py:answer_cancel /shop/stores/{sid}/cancel-ask/{pid}", "routes_shop_store.py:in_stock /shop/stores/{sid}/products/{pid}/in-stock", "shop_store_tools.py:setup /shop/stores/{sid}/setup",      # shop UX lane 3 (vibeloop8): store_of asks the store's own role (orders, stock, manager) and _own the product; nothing reaches another business
        "marketplace.py:create /briefs",
        "routes_leadforms.py:export_csv /lead-forms/{fid}/export.csv",
        "routes_leadforms.py:export_file /lead-forms/{fid}/export.{fmt}",
        "shop_supply.py:cancel /shop/stores/{sid}/supply-orders/{poid}/cancel", "shop_supply.py:order /shop/stores/{sid}/supply-orders", "shop_supply.py:pickup /shop/stores/{sid}/orders/{pid}/problem/{rid}/pickup", "shop_supply.py:receive /shop/stores/{sid}/supply-orders/{poid}/receive", "shop_supply.py:received /shop/stores/{sid}/orders/{pid}/problem/{rid}/received", "shop_supply.py:set_suppliers /shop/stores/{sid}/suppliers", "shop_supply.py:supply /shop/stores/{sid}/supply", "spark_boost.py:buy /boosts",
        "spark_boost.py:buy_many /boosts/many", "spark_boost.py:mine /boosts",
        # public video website (vl9, 21 Dec): each page shows one ad from the ad engine (next_ads.web_serve / house ads), never business data, and asks no role
        "public_discover.py:communities /communities", "public_discover.py:flicks /flicks", "public_discover.py:trending /trending", "public_discover.py:watch /watch",
        "site_extras.py:calm /calm", "site_extras.py:festival /festival/{name}", "site_extras.py:playlist /l/{cid}",      # vl9 website ideas: the same public shelves (public_discover._show), public posts only; no business is reached
        "public_site.py:profile /@{handle}", "public_site.py:search /search",
        "public_site.py:open_app /open/{kind}/{ref}",      # the way into the app (vibeloop8, 26 Dec): an app link and the store buttons, nothing about the post or person
        "spark_boost.py:one /boosts/{bid}",
        # release 23, read (vibeloop4): the public page of one post, and RAJI's marketing ideas and words from the caller's own posts and orders; no business role is involved
        "public_site.py:post /p/{pid}",
        "rji_extra.py:marketing /raji/marketing",
        "rji_extra.py:words /raji/marketing/words",
        # a ringing order read aloud (readAloud OFF), read by vibeloop10: only a ring of the caller's own; a store's order passes shop_base.store_of with the "orders" role and must be that store's
        "read_aloud.py:words /me/rings/{rid}/words",
        # the shared business inbox (bizInbox OFF), reviewed (vibeloop8): _seat asks the role (leads.write) at every request, _chat the customer's yes
        "biz_inbox.py:assign /biz-inbox/{cid}/assign",
        "biz_inbox.py:inbox /biz-inbox",
        "biz_inbox.py:log /biz-inbox/{cid}/log",
        "biz_inbox.py:read /biz-inbox/{cid}",
        "biz_inbox.py:reply /biz-inbox/{cid}/reply",
        "spark_boost.py:stop_mine /boosts/{bid}/stop",
        "vibe_bridge.py:bridge /bridge",
        # the money book (moneyBook OFF), reviewed (vibeloop5): get() asks the caller's role in this very book at every request and answers 404 otherwise; flagged by a shared helper name
        "money_book.py:fill /me/money/{bid}/fill",
        "money_book.py:settings /me/money/{bid}",
        # Learn Route, reviewed (vibeloop8): the person's own saved list and day plan, kept under their own id; no business is read or written. Bare-name flags:
        "routes_learn_route_more.py:plan /learn-route/plan",
        "routes_learn_route_more.py:saved /learn-route/saved",
        "routes_learn_route_more.py:set_plan /learn-route/plan",
        # One Tap requests (oneTap OFF), reviewed (vibeloop1): works_for asks the role (leads.write) at every request, put_shop the owner or an admin; the buyer only reaches their own
        "onetap_requests.py:answer /onetap/requests/{rid}/answer",
        "onetap_requests.py:cancel /onetap/requests/{rid}/cancel",
        "onetap_requests.py:chat /onetap/requests/{rid}/chat",
        "onetap_requests.py:kinds /onetap/kinds",
        "onetap_requests.py:my_shop /me/onetap-shop",
        "onetap_requests.py:put_shop /me/onetap-shop",
        "onetap_requests.py:requests /onetap/requests",
        "onetap_requests.py:send /onetap/requests",
        "public_site.py:form_page /form/{code}",      # read by vibeloop1, 26 Dec: a lead form's public page says what GET /f/{code} says, to anyone with the link; it changes nothing
        "public_site.py:invite /qr/{token}",      # reviewed (vibeloop1, 15 Dec): a static "open in the app" page; reads no business and no group, flagged by a shared helper name
        "rji_agent.py:do_it /rji/do",      # reviewed (vibeloop8): only plans a change to the person's own setting (settings_registry), writes nothing; flagged by a bare name
        # R192 RAJI (vibeloop10), reviewed: /rji/ads/* enforce a real business-role check via rji_content._ads_access (biz_access.role_in + GRANTS),
        # not a list entry — ads_overview needs campaigns.read, ads_draft needs campaigns.write, ads_budget is owner/admin only; each raises 403 on a role
        # that lacks the grant (test_rji_content.test_rji_ads_enforces_business_role). chat/voice/phone/intent act on the caller's own data and touch no business. Bare-name static flags:
        "rji_chat.py:chat /rji/chat",
        "rji_content.py:ads_budget /rji/ads/{cid}/budget",
        "rji_content.py:ads_draft /rji/ads/draft",
        "rji_content.py:ads_overview /rji/ads/overview",
        "rji_phone.py:intent /rji/phone/intent",
        "rji_voice.py:turn /rji/voice/turn",
        # flagged by name only (unresolved bare call that shares a business helper's name):
        "app_installs.py:store /ads/campaigns/{cid}/store",
        # Tue 12:00 cut, read by vibeloop8: company sign-in. The setup and connecting ask enterprise.company() for the role; start and finish name a company by its email domain and open only enterprise_sso.OPEN.
        "enterprise_sso.py:connect /ent/sso/link", "enterprise_sso.py:finish /auth/company/finish", "enterprise_sso.py:put_sso /ent/sso", "enterprise_sso.py:start /auth/company/start",
        "next_shop.py:counter_bill /shop/stores/{sid}/bill-counters/{cid}/bill", "next_shop.py:counters /shop/stores/{sid}/bill-counters", "next_shop.py:starter_mine /shop/stores/{sid}/starter-list",
        "notes.py:answer_invite /me/notes/invites/{owner}/{nid}",
        "notif_rules.py:put_item /me/notif-rules/item",
        "notif_rules.py:put_rules /me/notif-rules",
        "planner.py:answer_invite /me/planner/invites/{owner}/{iid}",
        "planner.py:rsvp /me/planner/events/{owner}/{eid}/rsvp",
        "public_discover.py:categories /categories",
        "public_discover.py:category /c/{name}",
        "routes_addons_b12.py:pet_create /addons/b12/pets",
        "routes_addons_b12.py:pet_follow /addons/b12/pets/{pid}/follow",
        "routes_addons_b12.py:pet_get /addons/b12/pets/{pid}",
        "routes_addons_b12.py:pet_like /addons/b12/pets/{pid}/like",
        "routes_addons_b12.py:pet_list /addons/b12/pets",
        "routes_addons_b12.py:pet_update /addons/b12/pets/{pid}",
        "routes_app_family.py:decide /admin/app-family/changes/{cid}/{decision}",
        "routes_app_family.py:propose_shop /admin/app-family/shops/{sid}",
        "routes_learn_route.py:listing /learn-route/listings/{lid}",       # 7c8d84121: its _on() switch helper shares a business helper's name;
        "routes_learn_route.py:listings /learn-route/listings",            # reviewed: staff-verified course listings, no business data
        "routes_search2.py:search_v2 /search/v2",
        "routes_search2.py:suggest /search/suggest",
        "routes_security.py:mfa_setup /me/2fa/setup",
        "routes_subs.py:run_all /admin/subscriptions/run",
        "routes_worthit.py:get_shops /posts/{pid}/worthit/shops",
        "search_all.py:search_all /search/all",
    ]), seen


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
    assert got == ["routes_a.py:a_alias /a/alias", "routes_a.py:a_deep /a/deep", "routes_a.py:a_long /a/long"], got


def _pkg(tmp_path, files):
    app = tmp_path / "app"; app.mkdir()
    for name, text in files.items(): (app / name).write_text(text)
    return app


HELPER = "def my_adv(u):\n    return u\n\ndef do_thing(u):\n    return my_adv(u)\n"


def test_a_from_app_import_module_alias_is_followed(tmp_path):
    app = _pkg(tmp_path, {"helper.py": HELPER, "routes_a.py": "from app import helper\nfrom fastapi import APIRouter\nrouter = APIRouter()\n\n"
                          "@router.get('/a/x')\ndef a_x(u):\n    return helper.do_thing(u)\n"})
    assert _doors(app) == ["routes_a.py:a_x /a/x"]


def test_an_import_as_module_alias_is_followed(tmp_path):
    app = _pkg(tmp_path, {"helper.py": HELPER, "routes_b.py": "import app.helper as H\nfrom fastapi import APIRouter\nrouter = APIRouter()\n\n"
                          "@router.get('/b/x')\ndef b_x(u):\n    return H.do_thing(u)\n"})
    assert _doors(app) == ["routes_b.py:b_x /b/x"]


def test_a_dunder_import_call_is_followed(tmp_path):
    app = _pkg(tmp_path, {"helper.py": HELPER, "routes_c.py": "from fastapi import APIRouter\nrouter = APIRouter()\n\n"
                          "@router.get('/c/x')\ndef c_x(u):\n    return __import__('app.helper', fromlist=['do_thing']).do_thing(u)\n"})
    assert _doors(app) == ["routes_c.py:c_x /c/x"]


def test_an_unresolved_bare_call_to_a_business_name_is_flagged(tmp_path):
    app = _pkg(tmp_path, {"biz_access.py": "def zap(u):\n    return u\n", "routes_d.py": "from fastapi import APIRouter\nrouter = APIRouter()\n\n"
                          "@router.get('/d/x')\ndef d_x(u):\n    return zap(u)\n\n@router.get('/d/none')\ndef d_none(u):\n    return u\n"})
    assert _doors(app) == ["routes_d.py:d_x /d/x"]
