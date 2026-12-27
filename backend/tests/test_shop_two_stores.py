"""Store A never sees or changes anything of store B (C2, 27 Dec). Two walks over every /shop/stores/{sid}/... door the app really has, so a new one is held to it too:
1. somebody with a store of their own knocks at another store: refused, and refused because the store asked who they are, not because a part was off;
2. they knock at their own store with a product, order, offer... of the other one: refused, and nothing there changes."""
import re, sys
from datetime import date
import pytest
from sqlalchemy import text
from app import models as M, models_shop as S, shop_base as B
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from app.feature_registry import META
from app.main import app
from app.models_food import PantryItem, SpecialDay, StoreTable, StoreWait, TableTake
from tests.test_shop_orders import ALWAYS, buy, ok, put, shop      # noqa: F401  (fixture)

ROOT = "/shop/stores/{sid}"
# Doors for buyers: no store's people needed. Path (after the store) -> why.
BUYER: dict[str, str] = {
    "GET ": "the store's own page", "GET /ratings": "the stars of the store, open like its page", "GET /badge": "its level, on that page", "GET /story": "its story", "GET /live-hour": "when it is live", "GET /slots": "when it can deliver", "POST /match": "a shopping list against its live products",
    "POST /chat": "a buyer writes to the store", "POST /door": "a buyer says which door they came in by; the store's own people are no buyers", "POST /counter": "a buyer asks for a bill", "GET /counter": "their own bill", "GET /khata/mine": "what they owe there themselves", "GET /bottles/mine": "their own bottles",
    "GET /booking/times": "free times", "GET /booking/tables": "free tables for a visit", "POST /booking/quote": "what a visit costs", "GET /booking/again": "their own last visit", "GET /wait/look": "how long the line is", "POST /wait": "a buyer stands in line", "POST /bookings": "a buyer books", "POST /print/quote": "what a print costs", "POST /prints": "a buyer orders prints", "PUT /tell": "tell me when it opens", "DELETE /tell": "stop telling me",
    "GET /street": "how many homes near their own address: a number", "POST /street": "a buyer joins", "DELETE /street": "a buyer leaves", "GET /pool": "how many neighbours order together: a number", "POST /pool": "a buyer joins", "GET /try": "their own asks; the store's people see all, by role", "POST /try": "a buyer asks",
    "GET /group-buys": "open group buys", "POST /group-buys": "a buyer starts one", "POST /group-buys/{gid}/join": "a buyer joins", "POST /group-buys/{gid}/leave": "a buyer leaves"}
OWN_CHECK = {"GET /counter-qr"}      # asks for the owner itself, not through shop_base: the refusal alone counts
# The last word of the path is no thing of a store: a month, a kind of paper, a report's name.
CHILDLESS = {"PUT /papers/{paper}/read", "GET /fee-papers/{month}", "GET /reports/{name}"}
# Doors that answer the same for "nothing there" and "not yours": the very answer.
# offers/share: only LoopVib's own offers are shared, so a store's offer is "Not found" there for its own people too.
EMPTY = {"POST /offers/{oid}/share": '{"detail":"Not found"}', "DELETE /staff/{uid}": '{"ok":true}', "GET /stock/{pid}": "[]", "POST /khata/{buyer}/remind": '{"detail":"Nothing is open for this buyer"}'}
BODY: dict[tuple[str, str], dict] = {("POST", "/seating/move"): {"booking": "x1", "tables": ["x1"]}, ("PUT", "/tables"): {"was": "x", "tables": []}}
FILES = {"POST /supply/files": {"file": ("bill.pdf", b"%PDF-1.4\n%%EOF", "application/pdf")}}
QUERY = {"month": "2026-12", "area": "IN", "start": "2026-12-28", "amount": 5000, "pin": "560001", "ref": "x", "service": "x", "day": "2026-12-28", "words": "fresh shop"}

def doors(routes):
    for r in routes:
        if type(r).__name__ == "_IncludedRouter": yield from doors(r.original_router.routes)
        elif getattr(r, "path", "").startswith(ROOT): yield from ((m, r) for m in r.methods - {"HEAD", "OPTIONS"})

NAMED = {}      # field name -> an id of store A, so a body also names the other store's things

def fill(sch, defs):
    """The smallest body its model takes."""
    if "$ref" in sch: return fill(defs[sch["$ref"].split("/")[-1]], defs)
    if "enum" in sch: return sch["enum"][0]
    if "const" in sch: return sch["const"]
    if "anyOf" in sch: return fill(sch["anyOf"][0], defs)
    t = sch.get("type")
    if t == "object": return {n: NAMED.get(n) or fill(v, defs) for n, v in sch.get("properties", {}).items() if n in sch.get("required", ()) or n in NAMED}
    if t == "array": return [fill(sch["items"], defs)] * sch.get("minItems", 1)
    if t in ("integer", "number"): return sch.get("minimum", 1)
    if t == "boolean": return True
    if sch.get("format") == "date": return "2026-12-28"
    p = sch.get("pattern")
    for x in ("test-key-body", "a" * 32, "morning", "/media/x.jpg", "2026-12-28", "10:00", "2026-12", "560001", "9876543210", "TN", "a", "1") if p else ():
        if re.search(p, x): return x
    return ("x" * max(sch.get("minLength", 1), 5))[:sch.get("maxLength", 99)]

def body_of(m, r):
    if (m, r.path[len(ROOT):]) in BODY: return BODY[m, r.path[len(ROOT):]]
    f = getattr(r, "body_field", None)
    if not f: return None
    from pydantic import TypeAdapter
    j = TypeAdapter(f.field_info.annotation).json_schema(by_alias=True); return fill(j, j.get("$defs", {}))

@pytest.fixture
def two(shop, monkeypatch):      # noqa: F811
    """Store A (Riya's, with an order) and store B of u5, both open; every switch these doors name is on."""
    x = shop; words = {w for _, r in doors(app.routes) for w in re.findall(r'"(\w+)"', open(sys.modules[r.endpoint.__module__].__file__).read())}
    for _ in range(4): words |= {n for w in words & set(META) for n in META[w][3]}      # what a switch needs is on too
    for w in (words - {"storeJoinStop"}) & {f for f, v in BASE["features"].items() if v is False}: monkeypatch.setitem(BASE["features"], w, True)
    s = ok(x.c.post("/shop/stores", headers=x.other, json={"name": "Store B", "kind": "grocery", "address": "2 Gandhi Road", "pin": "560001", "lat": 12.97, "lng": 77.59, "hours": ALWAYS, "services": ["standard"], "orderWays": ["loopvib"]}))
    x.b = s["id"]
    with SessionLocal() as db: db.get(S.ShopStore, x.b).state = "open"; db.commit()
    ok(put(x, x.rice, 1)); o = buy(x)
    with SessionLocal() as db:
        p = db.query(S.ShopOrderPart).filter_by(store_id=x.sid).first(); x.part, x.line = p.id, db.query(S.ShopOrderLine).filter_by(part_id=p.id).first().id; now = M.now_ms()
        p.quote = {**(p.quote or {}), "later": {"lines": [], "why": "Dal comes tomorrow", "by": now + 10 ** 8, "at": now, "state": "waiting"}}      # a second packet, so its own store gets further than "Not found"
        db.add(S.ShopStaff(store_id=x.sid, user_id="u6", role="orders")); of = S.ShopOffer(store_id=x.sid, name="Ten off", rule={}, state="live"); rv = M.Review(type="product", author_id="u1", target_id=x.rice, rating=4, text="Good rice")
        pb = S.ShopProblem(part_id=x.part, line_id=x.line, buyer_id="u1", what="broken", want="money", state="agreed")
        bn = S.ShopBanner(slot_id="home", store_id=x.sid, person_id="u4", from_at=now, until_at=now + 10 ** 9, unit="week", state="waiting", key="b1"); dy = SpecialDay(store_id=x.sid, name="Pongal", from_day=date(2027, 1, 14), to_day=date(2027, 1, 14)); db.add_all([of, rv, pb, bn, dy]); db.flush()
        x.day = dy.id; x.offer, x.review, x.problem, x.banner = of.id, rv.id, pb.id, bn.id
        kv_put(db, "shopLoyalty", "rules", {"on": True}); kv_put(db, "hygiene", "rules", {"kinds": ["grocery"]}); kv_put(db, "shop_area", "IN", {w: True for w in ("shopQuick", "shopNormal", "shopHygiene")}); db.get(S.ShopItem, x.rice).url = "https://example.com/rice"; kv_put(db, "shop_supply", x.sid, {"suppliers": [{"id": "sup1", "name": "Mill"}], "orders": [{"id": "po1", "supplier": "sup1", "key": "k1", "at": now, "by": None, "state": "open", "lines": [], "keys": []}]}); kv_put(db, "shop_try", x.sid, {"t1": {"by": "u1", "products": [x.rice], "day": "2026-12-30", "slot": "a", "state": "asked", "at": now}})
        kv_put(db, "hygck", f"{x.sid}:2026-52:1", {"store": x.sid, "openAt": now, "how": "week", "status": "open", "slots": ["Kitchen"], "photos": {}, "raji": [], "strike": False}); db.commit()
    x.fault = ok(x.c.post(f"/shop/stores/{x.sid}/supply/faults", headers=x.seller, json={"supplier": "sup1", "what": "damaged", "key": "fault-key-a", "file": ok(x.c.post(f"/shop/stores/{x.sid}/supply/files", headers=x.seller, files=FILES["POST /supply/files"]))["file"]}))["id"]
    with SessionLocal() as db:      # an ingredient, a table with people at it, and a waiting line; store B keeps a line too, so its own door is open
        for i in (x.sid, x.b): st = db.get(S.ShopStore, i); st.settings = {**(st.settings or {}), "booking": {"wait": True}}
        it = PantryItem(store_id=x.sid, name="Rice flour", unit="kg", qty=5000, supplier_id="sup1"); tb = StoreTable(store_id=x.sid, no="1", seats=4); db.add_all([it, tb]); db.flush()
        tk = TableTake(store_id=x.sid, table_id=tb.id, from_at=now, until_at=now + 10 ** 7, people=2, state="seated", sat_at=now, steps=[{"to": "seated", "at": now}]); wt = StoreWait(store_id=x.sid, user_id="u1", key="wait-key-a", people=2); db.add_all([tk, wt]); db.commit()
        x.item, x.table, x.take, x.wait = it.id, tb.id, tk.id, wt.id
    x.chat = ok(x.c.post(f"/shop/stores/{x.sid}/counter", headers=x.buyer))["chat"]; assert o; x.asked = []; real = B.role_in
    def role_in(db, u, s): x.asked.append(s.id); return real(db, u, s)
    monkeypatch.setattr(B, "role_in", role_in); return x

def call(x, m, r, h, sid, **ids):
    path = r.path.replace("{sid}", sid)
    for n, v in ids.items(): path = path.replace("{" + n + "}", str(v))
    path = re.sub(r"\{\w+\}", "x1", path); q = {n: v for n, v in QUERY.items() if n in {p.alias for p in r.dependant.query_params}}
    with SessionLocal() as db:      # an earlier door may have closed it
        for s in db.query(S.ShopStore).filter(S.ShopStore.id.in_((x.sid, x.b))): s.state = "open"
        db.commit()
    x.asked.clear(); f = FILES.get(f"{m} {r.path[len(ROOT):]}"); j = None if f else body_of(m, r); return x.c.request(m, path, headers=h, params=q, **({"files": f} if f else {"json": j} if j is not None else {}))

def test_nobody_gets_into_another_store(two):
    x = two; bad = []; n = 0
    for m, r in sorted(doors(app.routes), key=lambda d: (d[1].path, d[0])):
        way = r.path[len(ROOT):]; n += 1; a = call(x, m, r, x.other, x.sid, pid=x.part if re.match("/(orders|parts|hand|cancel)", way) else x.rice, lid=x.line, uid="u6", month="2026-12", slot=0, step="offer" if way.startswith("/wait/") else "accept", name="gst", buyer="u1", paper="gst")
        if f"{m} {way}" in BUYER: continue
        if a.status_code not in (403, 404) or x.sid not in x.asked and f"{m} {way}" not in OWN_CHECK: bad.append((m, way, a.status_code, "asked" if x.sid in x.asked else "never asked", a.text[:140]))
    assert BUYER.keys() | CHILDLESS | EMPTY.keys() <= {f"{m} {r.path[len(ROOT):]}" for m, r in doors(app.routes)}; assert n > 150 and not bad, "\n" + "\n".join(map(str, bad))

# The other store's things, by the name in the path. pid and rid mean different things at different doors.
def ids_of(x, way):
    part = re.match(r"/(orders|parts|hand-code|cancel-ask)", way)
    return {"pid": x.part if part else x.rice, "lid": x.line, "rid": x.review if "/reviews/" in way else x.problem if "/problem/" in way else x.day, "oid": x.offer, "bid": x.banner, "poid": "po1", "tid": x.table if "/tables/" in way else "t1", "iid": x.item, "i": x.fault if "/papers/" in way else "sup1", "take": x.take, "wid": x.wait,
            "cid": f"{x.sid}:2026-52:1" if "/hygiene/" in way else x.chat, "gid": "g1", "buyer": "u1", "uid": "u6", "slot": 0, "step": "offer" if way.startswith("/wait/") else "accept"}

LOOK = """select 'item', md5(coalesce(string_agg(t::text, '' order by t::text), '')) from shop_items t where store_id = :s union all select 'part', md5(string_agg(t::text, '' order by t::text)) from shop_order_parts t where store_id = :s
 union all select 'line', md5(string_agg(t::text, '' order by t::text)) from shop_order_lines t where product_id = :p union all select 'stock', md5(string_agg(t::text, '' order by t::text)) from shop_stock t where product_id in (select product_id from shop_items where store_id = :s)
 union all select 'offer', md5(string_agg(t::text, '' order by t::text)) from shop_offers t where store_id = :s union all select 'staff', md5(string_agg(t::text, '' order by t::text)) from shop_staff t where store_id = :s
 union all select 'banner', md5(string_agg(t::text, '' order by t::text)) from shop_banners t where store_id = :s union all select 'store', md5(t::text) from shop_stores t where id = :s
 union all select 'product', md5(string_agg(t::text, '' order by t::text)) from store_products t where id in (select product_id from shop_items where store_id = :s) union all select 'kv', md5(string_agg(t::text, '' order by t::text)) from kv t where key like :s || '%'""" + "".join(f" union all select '{t}', md5(string_agg(t::text, '' order by t::text)) from {t} t where store_id = :s" for t in ("pantry_items", "pantry_moves", "store_suppliers", "supplier_papers", "store_tables", "table_takes", "store_waits"))

def test_nobody_reaches_another_stores_things_through_their_own(two):
    x = two; look = lambda: {a: b for a, b in SessionLocal().execute(text(LOOK), {"s": x.sid, "p": x.rice})}; bad = []; blind = []; said = {}      # noqa: E731
    NAMED.update({"productId": x.rice, "productIds": [x.rice], "products": [x.rice], "lineId": x.line, "partId": x.part, "offerId": x.offer}); kids = [(m, r, r.path[len(ROOT):]) for m, r in doors(app.routes)]
    try:
        was = look()
        for m, r, way in kids:
            child = "{" in way and f"{m} {way}" not in CHILDLESS; b = body_of(m, r); names = child or (isinstance(b, dict) and set(b) & set(NAMED))
            if not names or f"{m} {way}" in BUYER: continue
            a = call(x, m, r, x.other, x.b, **ids_of(x, way)); said[m, way] = a.status_code, a.text
            if (now := look()) != was: bad.append((m, way, a.status_code, "CHANGED", [n for n in was if was[n] != now[n]])); was = now
            elif EMPTY.get(f"{m} {way}") == a.text: continue
            elif a.status_code < 400 and (child or any(i in a.text for i in (x.rice, x.part, x.line))) or a.status_code >= 500 or child and a.status_code not in (403, 404): bad.append((m, way, a.status_code, a.text[:140]))
        for m, r, way in sorted(kids, key=lambda k: k[0] == "DELETE"):      # taking away comes last. The same ids at their own store get another answer: the refusal above was about the store
            if "{" in way and f"{m} {way}" not in {*CHILDLESS, *BUYER, *EMPTY} and (a := call(x, m, r, x.seller, x.sid, **ids_of(x, way))).status_code == 404 and (404, a.text) == said[m, way]: blind.append((m, way))
    finally: NAMED.clear()
    assert not bad, "\n" + "\n".join(map(str, bad))
    assert not blind, "\nnot proven:\n" + "\n".join(map(str, blind))
