"""Top categories in the one search (owner, 26 Dec 06:50): OFF by default; counted numbers, the admin's rule, and nobody sees a part that is closed to them."""
import pytest
from sqlalchemy import delete
from app import models as M, models_shop as S, search_categories as SC
from app.cache import cache
from app.db import SessionLocal
from app.search_ux import SearchLog
from tests.test_more_parts import sw      # noqa: F401  (fixture)

DAY = 86_400_000; KINDS = (("tcfash", None, "Tcfashion"), ("tcfash.shoes", "tcfash", "Tcshoes"), ("tcfash.sarees", "tcfash", "Tcsarees"), ("tcgad", None, "Tcgadgets"))


def fresh(): cache.delete("search:categories")
def ask(c, h, q): r = c.get("/search/all", headers=h, params={"q": q}); assert r.status_code == 200, r.text; return r.json()
def names(rows): return [r["name"] for r in rows]


@pytest.fixture()
def full(sw):      # noqa: F811
    """Shoes: 6 pairs, 4 of them new, well rated and sold. Sarees: 3 old ones. Gadgets: 1."""
    now = M.now_ms(); pid = 0
    with SessionLocal() as db:
        for k, up, n in KINDS: db.merge(S.ShopKind(id=k, parent_id=up, name=n, asks=[], needs=[])); db.flush()
        db.merge(S.ShopStore(id="sst_tc", owner_id="u2", name="Tc corner", kind="fashion", state="open", state_code="TN")); db.flush()
        for k, title, n, new in (("tcfash.shoes", "Tcrunner", 6, 4), ("tcfash.sarees", "Tcsilk", 3, 0), ("tcgad", "Tclamp", 1, 0)):
            for i in range(n):
                pid += 1; p = f"tcp_{pid}"; db.merge(M.Product(id=p, creator_id="u2", title=f"{title} {i}", price=49900, active=True)); db.flush()
                db.merge(S.ShopItem(product_id=p, store_id="sst_tc", kind_id=k, state="live", find=f"{title} {i}".lower(), sold=9 if k == "tcfash.shoes" else 0, stars_sum=20 if k == "tcfash.shoes" else 0, stars_n=4 if k == "tcfash.shoes" else 0, at=now - (2 if i < new else 40) * DAY))
        db.commit()
    for k in ("unifiedSearch", "searchCategories", "shop"): sw(k, True)
    fresh(); yield sw
    with SessionLocal() as db:
        ids = [f"tcp_{i}" for i in range(1, pid + 1)]; db.execute(delete(S.ShopItem).where(S.ShopItem.product_id.in_(ids))); db.execute(delete(M.Product).where(M.Product.id.in_(ids)))
        for k, _, _ in reversed(KINDS): db.execute(delete(S.ShopKind).where(S.ShopKind.id == k))
        db.execute(delete(S.ShopStore).where(S.ShopStore.id == "sst_tc")); db.execute(delete(M.KV).where(M.KV.ns == "search", M.KV.key == "categories")); db.execute(delete(SearchLog).where(SearchLog.who.like("tc%"))); db.commit()
    fresh()


def test_off_nothing_is_said(client, riya, sw):      # noqa: F811
    assert client.get("/search/categories", headers=riya).status_code == 404
    sw("unifiedSearch", True); assert client.get("/search/categories", headers=riya).status_code == 404 and "categories" not in ask(client, riya, "shoes")


def test_a_search_names_the_categories_that_fit(client, riya, full):
    d = ask(client, riya, "tcshoes")["categories"]; one = d["fits"][0]; assert (one["name"], one["of"], one["in"], one["n"], one["key"]) == ("Tcshoes", "Tcfashion", "Shop", 6, "tcfash.shoes") and one["why"] in ("trending", "top")
    assert {"Tcsarees", "Tcfashion"} <= set(names(d["related"]))      # its neighbours and the one above
    d = ask(client, riya, "tcrunner")["categories"]; assert d["fits"][0]["name"] == "Tcshoes" and d["fits"][0]["inside"] == 6      # no category is called that: it is where the things are
    assert names(ask(client, riya, "tcsaress")["categories"]["fits"])[:1] == ["Tcsarees"]      # a slip of the finger
    assert ask(client, riya, "qqzzqq")["categories"] == {"fits": [], "related": []}
    full("shop", False); assert not [c for c in ask(client, riya, "tcshoes")["categories"]["fits"] if c["where"] == "shop"]      # the shop is closed: so are its categories


def test_the_empty_page_and_what_is_counted(client, riya, full):
    d = client.get("/search/categories", headers=riya); assert d.status_code == 200, d.text; got = d.json()["lists"]
    shop = lambda k: [c["name"] for c in got.get(k, []) if c["where"] == "shop" and c["name"].startswith("Tc")]      # noqa: E731
    assert "Tcshoes" in shop("trending") and "Tcshoes" in shop("new") and "Tcshoes" in shop("top") and "Tcsarees" not in shop("trending") + shop("new") + shop("top")
    by = {c["key"]: c for c in SC.numbers(SessionLocal()) if c["where"] == "shop"}
    assert (by["tcfash"]["n"], by["tcfash"]["week"], by["tcfash"]["sold"], by["tcfash.sarees"]["n"]) == (9, 4, 54, 3)      # the one above holds what is below it
    with SessionLocal() as db: db.add_all([SearchLog(module="glow", q="tcgadgets", who=f"tc{i}", results=1) for i in range(5)]); db.commit()
    by = {c["key"]: c for c in SC.numbers(SessionLocal()) if c["where"] == "shop"}; assert by["tcgad"]["searched"] == 5 and by["tcgad"]["parts"]["trending"] == 100 and by["tcfash"]["searched"] == 0


def test_staff_decide_the_order_and_what_is_seen(client, riya, admin, full):
    U = "/admin/search/categories"; assert client.get(U, headers=riya).status_code == 403
    d = client.get(U, headers=admin, params={"q": "tcshoes"}).json(); R = d["rule"]; assert d["test"]["fits"][0]["id"] == "shop:tcfash.shoes" and next(c for c in d["items"] if c["id"] == "shop:tcfash.shoes")["parts"]["rating"] > 70
    put = lambda **k: client.put(U, headers=admin, json={**{x: R[x] for x in ("v", "weights", "least", "off", "first", "words")}, **k})      # noqa: E731
    r = put(first=["shop:tcgad"], off=["shop:tcfash.sarees"], words={"shop:tcgad": ["Tcwidgets", "x"]}); assert r.status_code == 200, r.text; n = r.json()["rule"]; assert n["v"] == R["v"] + 1 and n["words"] == {"shop:tcgad": ["tcwidgets"]} and r.json()["items"][0]["id"] == "shop:tcgad"
    assert put().status_code == 409                                                           # an old page can't save over it
    got = client.get("/search/categories", headers=riya).json()["lists"]; assert got["first"][0]["name"] == "Tcgadgets" and got["first"][0]["why"] == "first" and got["popular"][0]["name"] == "Tcgadgets"
    assert ask(client, riya, "tcwidgets")["categories"]["fits"][0]["name"] == "Tcgadgets" and "Tcsarees" not in names(ask(client, riya, "tcsarees")["categories"]["fits"])
    for bad in ({"weights": {"popular": 11}}, {"weights": {"luck": 1}}, {"weights": dict.fromkeys(SC.PARTS, 0)}, {"first": ["shop:nope"]}, {"first": ["shop:tcgad", "shop:tcgad"]}, {"first": ["shop:tcgad"], "off": ["shop:tcgad"]}): assert put(v=n["v"], **bad).status_code == 400, bad
    old = [c["id"] for c in put(v=n["v"], weights={"popular": 0, "trending": 0, "searched": 0, "rating": 10, "fresh": 0}).json()["items"]]; assert old.index("shop:tcfash.shoes") < old.index("shop:tcfash.sarees")


def test_best_match_first_and_a_slip_finds_what_was_meant(client, riya, full):
    full("money", True); full("store", True); find = lambda q, **k: client.get("/search/all", headers=riya, params={"q": q, "cats": "products", **k}).json()      # noqa: E731
    with SessionLocal() as db:
        for i, t in enumerate(("Tclamp", "Old Tclamp stand", "New bright tclamps", "Xtclampx")): db.merge(M.Product(id=f"tcb_{i}", creator_id="u2", title=t, price=100, active=True, at=M.now_ms() - (9 - i) * DAY))
        db.commit()
    try:
        order = lambda **k: [r["title"] for r in find("tclamp", limit=20, **k)["results"]["products"] if r["id"].startswith("tcb_")]      # noqa: E731
        assert order() == ["Xtclampx", "New bright tclamps", "Old Tclamp stand", "Tclamp"]      # off: newest first, as before
        full("searchBestFirst", True); assert order() == ["Tclamp", "New bright tclamps", "Old Tclamp stand", "Xtclampx"] and order(sort="new")[0] == "Xtclampx"
        cache.delete("search:known"); d = find("tcgadgest"); assert "instead" not in d      # nothing is called that, so nothing is claimed
        with SessionLocal() as db: db.merge(M.Product(id="tcb_9", creator_id="u2", title="Two tcgadgets", price=100, active=True)); db.commit()
        d = find("tcgadgest"); assert d["instead"] == "tcgadgets" and d["results"]["products"][0]["id"] == "tcb_9" and d["q"] == "tcgadgest"
    finally:
        with SessionLocal() as db: db.execute(delete(M.Product).where(M.Product.id.like("tcb_%"))); db.commit()
        cache.delete("search:known")


def test_typing_is_one_search(client, riya, full):
    full("money", True); full("store", True)      # so something is found: a search that finds nothing is not kept in the history
    for q in ("tcr", "tcrun", "tcrunner"): ask(client, riya, q)
    with SessionLocal() as db: assert [r.q for r in db.query(SearchLog).filter(SearchLog.q.like("tcr%"))] == ["tcrunner"]; db.query(SearchLog).filter(SearchLog.q.like("tcr%")).delete(synchronize_session=False); db.commit()
    assert [h["q"] if isinstance(h, dict) else h for h in client.get("/me/search-history", headers=riya).json()][:1] == ["tcrunner"]
