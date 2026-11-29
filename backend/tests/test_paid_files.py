"""A paid Stash file opens for its creator, for people who own the item now and for store staff; every other way to its address is closed."""
import time
import pytest
from app import media_access as A, models as M, paid_files as PF
from app.db import SessionLocal
from app.routes_money import mark_paid
from tests.conftest import login

@pytest.fixture()
def shop(client, admin):
    client.put("/admin/money/settings", headers=admin, json={"money": True, "store": True}); return client
@pytest.fixture()
def buyer(client): return login(client, "u4@demo.vibeloop.app")
@pytest.fixture()
def other(client): return login(client, "u5@demo.vibeloop.app")

ok = lambda **k: (lambda *a: A.Access(True, **k))  # noqa: E731

def upload(owner="usr_riya", mime="application/zip", kind="file", **kw):
    from app.routes_media import MEDIA_DIR
    import os
    mid = M.nid("f").replace("_", ""); ext = {"application/zip": "zip", "video/mp4": "mp4", "image/png": "png"}[mime]; os.makedirs(MEDIA_DIR, exist_ok=True)
    with open(os.path.join(MEDIA_DIR, f"{mid}.{ext}"), "wb") as f: f.write(b"paid bytes")
    with SessionLocal() as db: db.add(M.MediaFile(id=mid, owner_id=owner, mime=mime, size=10, kind=kind, scan_status="clean", **kw)); db.commit()
    return f"/media/{mid}.{ext}"
def product(c, h, url, price=9900, title="LUT pack"): r = c.post("/store/products", json={"title": title, "price": price, "mediaUrl": url}, headers=h); assert r.status_code == 200, r.text; return r.json()["id"]
def pay(pid, uid="u4", amount=9900):
    with SessionLocal() as db:
        o = M.Order(user_id=uid, kind="product", ref_id=pid, creator_id="usr_riya", amount=amount, provider="razorpay", provider_ref="pl"); db.add(o); db.commit(); mark_paid(db, o.id, "razorpay"); db.commit(); return o.id
def link(c, h, pid): r = c.get(f"/store/products/{pid}/access", headers=h); return r.json().get("url") if r.status_code == 200 else r.status_code
def get(c, url, h=None): return c.get(url, headers=h or {})
def set_order(oid, st):
    with SessionLocal() as db: db.get(M.Order, oid).status = st; db.commit()


def test_everyone_else_is_refused_by_address(shop, riya, buyer, other):
    url = upload(); pid = product(shop, riya, url)
    for h in (None, buyer, other): assert get(shop, url, h).status_code == 404
    assert link(shop, buyer, pid) == 403
    pay(pid); assert get(shop, url).status_code == 404 and get(shop, url, other).status_code == 404 and link(shop, other, pid) == 403
    r = get(shop, url, buyer); assert r.status_code == 200 and r.content == b"paid bytes" and r.headers["cache-control"] == "no-store"
    assert get(shop, url, riya).status_code == 200

def test_the_buyers_link_works_without_signing_in_and_carries_nothing_reusable(shop, riya, buyer):
    url = upload(); pid = product(shop, riya, url); pay(pid); l = link(shop, buyer, pid); assert get(shop, l).status_code == 200
    u2 = upload(); p2 = product(shop, riya, u2, title="other")
    q = l.split("?")[1]; l2 = PF.link_for(u2, p2, "u4"); assert "u4" not in q and pid not in q
    for bad in (url, u2 + "?" + q, l.split("&key")[0], l.split("&key")[0] + "&key" + l2.split("&key")[1], l.replace("exp=", "exp=1"), l[:-30], l.replace("sig=", "sig=0"), PF.link_for(url, p2, "u4"), PF.link_for(url, pid, "u5"), PF.link_for(url, pid, "nobody"), PF.link_for(url, "", "u4")):
        assert get(shop, bad).status_code == 404, bad

@pytest.mark.parametrize("exp", [-1, PF.LINK_SEC + 3600])
def test_a_link_lives_an_hour_at_most(shop, riya, exp):
    url = upload(); pid = product(shop, riya, url); pay(pid); t = int(time.time()) + exp; n = url.split("/")[-1]
    from app.crypto_store import encrypt
    from urllib.parse import quote
    k = encrypt(f"buyer:u4:{pid}"); assert get(shop, f"{url}?exp={t}&sig={PF._sig(n, k, t)}&key={quote(k, safe='')}").status_code == 404

@pytest.mark.parametrize("st", ["refunded", "chargeback", "voided", "failed", "created", "unknown"])
def test_losing_the_item_closes_the_file_and_the_link_at_once(shop, riya, buyer, st):
    url = upload(); pid = product(shop, riya, url); oid = pay(pid); l = link(shop, buyer, pid); assert get(shop, l).status_code == 200
    set_order(oid, st); assert get(shop, l).status_code == 404 and get(shop, url, buyer).status_code == 404 and link(shop, buyer, pid) == 403
    set_order(oid, "paid"); assert get(shop, l).status_code == 200

@pytest.mark.parametrize("how", ["suspended", "deleted"])
def test_a_closed_account_loses_its_link(shop, riya, buyer, how):
    url = upload(); pid = product(shop, riya, url); pay(pid); l = link(shop, buyer, pid)
    with SessionLocal() as db:
        u = db.get(M.User, "u4")
        if how == "suspended": u.suspended = True
        else: u.settings = {**(u.settings or {}), "deletedAt": 1}
        db.commit()
    assert get(shop, l).status_code == 404

def test_old_style_links_do_not_open_a_paid_file(shop, riya):
    from app.routes_media import scan_link, signed_attachment, snap_link
    url = upload(); product(shop, riya, url)
    assert get(shop, signed_attachment({"url": url})["url"]).status_code == 404 and get(shop, snap_link(url)).status_code == 404
    assert get(shop, scan_link(url.split("/")[-1])).status_code == 200      # the scanner still may

def test_a_file_free_in_one_item_and_paid_in_another_is_paid(shop, riya, buyer, other):
    url = upload(); free = product(shop, riya, url, 0, "free"); paid = product(shop, riya, upload(), 9900, "x")
    assert get(shop, url).status_code == 200
    with SessionLocal() as db: db.get(M.Product, paid).media_url = url; db.commit()         # however it came to be shared
    assert shop.post("/store/orders", json={"productId": free}, headers=other).json()["mediaUrl"] is None
    assert get(shop, url).status_code == 404 and get(shop, url, other).status_code == 404 and link(shop, other, free) == 409
    pay(paid); assert get(shop, url, buyer).status_code == 200 and get(shop, link(shop, buyer, paid)).status_code == 200

def test_two_paid_items_with_one_file_count_each(shop, riya, buyer, other):
    url = upload(); a, b = product(shop, riya, url, title="a"), product(shop, riya, url, title="b"); oa = pay(a, "u4"); pay(b, "u5")
    set_order(oa, "refunded"); assert get(shop, url, buyer).status_code == 404 and get(shop, url, other).status_code == 200
    assert shop.patch(f"/store/products/{a}", json={"mediaUrl": upload()}, headers=riya).status_code == 200
    assert get(shop, url, other).status_code == 200 and get(shop, url).status_code == 404

def test_one_item_made_free_does_not_open_the_other(shop, riya, buyer):
    url = upload(); a, b = product(shop, riya, url, title="a"), product(shop, riya, url, title="b")
    assert shop.patch(f"/store/products/{a}", json={"price": 0}, headers=riya).status_code == 200 and get(shop, url).status_code == 404

def test_what_was_sold_stays_closed_and_stays_the_buyers(shop, riya, buyer, other):
    url = upload(); pid = product(shop, riya, url); pay(pid); assert shop.patch(f"/store/products/{pid}", json={"mediaUrl": upload()}, headers=riya).status_code == 200
    assert get(shop, url).status_code == 404 and get(shop, url, other).status_code == 404 and get(shop, url, buyer).status_code == 200      # the old file
    u2 = upload(); p2 = product(shop, riya, u2); pay(p2); assert shop.patch(f"/store/products/{p2}", json={"price": 0}, headers=riya).status_code == 400
    assert shop.patch(f"/store/products/{p2}", json={"price": 0, "mediaUrl": upload()}, headers=riya).status_code == 200      # a new upload may be given away
    assert get(shop, u2).status_code == 404 and get(shop, u2, buyer).status_code == 200

@pytest.mark.parametrize("st", ["created", "creating", "unknown", "failed", "expired"])
def test_a_payment_that_arrives_after_the_file_was_swapped_still_gets_what_was_bought(shop, riya, buyer, st):
    url = upload(); pid = product(shop, riya, url)
    with SessionLocal() as db: o = M.Order(user_id="u4", kind="product", ref_id=pid, creator_id="usr_riya", amount=9900, provider="razorpay", provider_ref="pl", status=st); db.add(o); db.commit(); oid = o.id
    assert shop.patch(f"/store/products/{pid}", json={"price": 0}, headers=riya).status_code == 400
    assert shop.patch(f"/store/products/{pid}", json={"mediaUrl": upload()}, headers=riya).status_code == 200 and get(shop, url).status_code == 404
    with SessionLocal() as db: mark_paid(db, oid, "razorpay"); db.commit()
    assert get(shop, url, buyer).status_code == 200 and get(shop, url).status_code == 404
    l = shop.get(f"/store/products/{pid}/access", headers=buyer).json(); assert l["url"].startswith(url + "?") and not l["newerUrl"].startswith(url + "?")      # what was paid for, and the newer one
    assert get(shop, l["url"]).status_code == 200 and get(shop, l["newerUrl"]).status_code == 200

def test_each_buyer_gets_the_file_of_their_own_order_however_often_it_was_swapped(shop, riya, monkeypatch):
    t = [10**12]; monkeypatch.setattr(PF.M, "now_ms", lambda: t[0]); urls = [upload() for _ in range(3)]; pid = product(shop, riya, urls[0]); want = {}
    for step, u in enumerate([urls[0], urls[1], urls[0], urls[2]]):
        if step: t[0] += 1000; assert shop.patch(f"/store/products/{pid}", json={"mediaUrl": u}, headers=riya).status_code == 200
        t[0] += 1000
        with SessionLocal() as db:
            uid = f"u{step + 1}"; o = M.Order(user_id=uid, kind="product", ref_id=pid, creator_id="usr_riya", amount=9900, provider="razorpay", provider_ref="pl", status="paid", at=t[0]); db.add(o); db.commit(); want[uid] = u
    with SessionLocal() as db:
        p = db.get(M.Product, pid); assert {x: PF.bought(db, p, db.get(M.User, x)) for x in want} == want and PF.bought(db, p, db.get(M.User, "u5")) is None

def test_a_paid_file_cannot_be_sent_in_a_chat(shop, riya):
    from fastapi import HTTPException
    from app import routes_chat as RC
    import inspect
    url = upload(); product(shop, riya, url); fn = next(f for n, f in inspect.getmembers(RC, inspect.isfunction) if f.__module__ == RC.__name__ and "MediaGrant(media_id=media_id" in inspect.getsource(f))
    with SessionLocal() as db:
        kw = {"db": db, "media_id": PF.mid_of(url), "conv_id": "cv_x"}; args = {k: kw.get(k) for k in inspect.signature(fn).parameters if k in kw}
        assert set(inspect.signature(fn).parameters) <= set(kw), "the helper changed: call it properly here"
        with pytest.raises(HTTPException) as e: fn(**args)
        assert e.value.status_code == 400 and not db.get(M.MediaGrant, (PF.mid_of(url), "cv_x"))

def test_an_unsold_file_that_was_swapped_out_stays_closed(shop, riya):
    url = upload(); pid = product(shop, riya, url); shop.patch(f"/store/products/{pid}", json={"mediaUrl": upload()}, headers=riya); assert get(shop, url).status_code == 404

def test_an_unsold_item_made_free_opens(shop, riya, other):
    url = upload(); pid = product(shop, riya, url); shop.patch(f"/store/products/{pid}", json={"price": 0}, headers=riya); assert get(shop, url).status_code == 200

@pytest.mark.parametrize("public_first", [True, False])
def test_public_and_paid(shop, riya, public_first):
    url = upload(public=public_first)
    r = shop.post("/store/products", json={"title": "x", "price": 9900, "mediaUrl": url}, headers=riya); assert r.status_code == (400 if public_first else 200)
    if not public_first:
        with SessionLocal() as db: db.get(M.MediaFile, PF.mid_of(url)).public = True; db.commit()     # a writer that sets it directly
        assert get(shop, url).status_code == 404
        assert shop.post("/sparks", json={"text": "look", "mediaUrl": url}, headers=riya).status_code == 200      # already public: using it again is never refused (vibeloop1's decision) …
        assert get(shop, url).status_code == 404      # … and the reading rule still closes it
def test_a_paid_file_that_is_not_public_cannot_be_published(shop, riya):
    url = upload(); product(shop, riya, url); assert shop.post("/sparks", json={"text": "look", "mediaUrl": url}, headers=riya).status_code == 400 and get(shop, url).status_code == 404

def test_making_an_item_paid_with_a_public_file_is_refused(shop, riya):
    pid = product(shop, riya, upload(public=True), 0); assert shop.patch(f"/store/products/{pid}", json={"price": 9900}, headers=riya).status_code == 400

def test_a_chat_the_reader_is_not_in_does_not_open_it(shop, riya, buyer):
    url = upload(); product(shop, riya, url)
    with SessionLocal() as db: db.add(M.MediaGrant(media_id=PF.mid_of(url), conv_id="cv_any")); db.commit()
    assert get(shop, url, buyer).status_code == 404

@pytest.mark.parametrize("role,ok", [("finance_admin", True), ("super_admin", True), ("support", False), ("marketing_admin", False), ("moderator", False)])
def test_staff_need_the_stores_permission(shop, riya, role, ok):
    from tests.test_admin_roles import as_role
    url = upload(); pid = product(shop, riya, url); h = as_role(shop, role); assert get(shop, url, h).status_code == 404      # never by just being staff
    r = shop.post(f"/admin/store/products/{pid}/file", headers=h); assert (r.status_code == 200) is ok
    with SessionLocal() as db: assert db.query(M.Audit).filter_by(action="store.file_opened", detail=pid).count() == int(ok)
    if ok:
        assert get(shop, r.json()["url"]).status_code == 200
        with SessionLocal() as db: db.get(M.User, "u5").role = "creator"; db.commit()
        assert get(shop, r.json()["url"]).status_code == 404

def test_a_video_people_pay_for_is_never_streamed_openly(shop, riya):
    from app import hls
    url = upload(mime="video/mp4", kind="video"); product(shop, riya, url); mid = PF.mid_of(url)
    with SessionLocal() as db:
        db.get(M.MediaFile, mid).public = True; db.add(M.KV(ns=hls.NS, key=mid, value={"status": "done", "renditions": ["240p"]})); db.commit()
        assert not hls.servable(db, db.get(M.MediaFile, mid))
    assert shop.get(f"/media/hls/{mid}").status_code == 404 and shop.get(f"/hls/{mid}/master.m3u8").status_code == 404

@pytest.mark.parametrize("where", ["rule", "loading", "items", "owner check"])
def test_anything_that_breaks_closes_the_file(shop, riya, monkeypatch, where):
    url = upload(); product(shop, riya, url)
    def boom(*a, **k): raise RuntimeError("x")
    if where == "rule": monkeypatch.setattr(A, "RULES", [("broken", boom)])
    elif where == "loading": monkeypatch.setattr(A, "_rules", boom)
    elif where == "items": monkeypatch.setattr(PF, "items", boom)
    else: monkeypatch.setattr(PF, "may_open", boom)
    assert get(shop, url, riya).status_code == 404 and get(shop, url).status_code == 404

def test_the_rule_is_loaded_even_if_nothing_imported_it():
    import subprocess, sys
    r = subprocess.run([sys.executable, "-c", "from app import media_access as A; print([n for n, _ in A._rules()])"], capture_output=True, text=True); assert "paid file" in r.stdout, r.stderr

@pytest.mark.parametrize("kw,code,cache", [({"public": True}, 200, "public, max-age=86400"), ({}, 200, "public, max-age=86400")])
def test_other_files_are_served_as_before(shop, kw, code, cache):
    r = get(shop, upload(**kw)); assert r.status_code == code and r.headers["cache-control"] == cache
def test_view_once_stays_closed(shop, riya, monkeypatch):
    url = upload(view_once=True); assert get(shop, url).status_code == 404 and get(shop, url, riya).status_code == 200
    monkeypatch.setattr(A, "_rules", lambda: [("yes", ok())]); assert get(shop, url).status_code == 404       # a permission doesn't widen it
    monkeypatch.setattr(A, "_rules", lambda: [("no", lambda *a: A.DENY)]); assert get(shop, url, riya).status_code == 404   # a refusal counts

def test_a_rule_whose_query_fails_refuses_and_leaves_the_request_usable(shop, riya, monkeypatch):
    from sqlalchemy import text
    url = upload(public=True); n = A.FAILED["sql"]
    monkeypatch.setattr(A, "_rules", lambda: [("sql", lambda db, *a: db.execute(text("select nope from nowhere")))]); assert get(shop, url, riya).status_code == 404 and A.FAILED["sql"] == n + 1

def test_every_module_with_a_rule_is_loaded():
    import pathlib, re
    d = pathlib.Path(A.__file__).parent; src = (d / "media_access.py").read_text(); body = src[src.index("def _rules"):src.index("def special")]
    for f in d.rglob("*.py"):
        if f.name != "media_access.py" and re.search(r"^@(?:\w+\.)?rule\(", f.read_text(), re.M): assert f.stem in body, f.name

@pytest.mark.parametrize("kind", ["public", "chat", "paid"])
def test_a_junk_signature_opens_nothing_from_the_bucket(shop, riya, monkeypatch, kind):
    from app import routes_media as RM
    import os
    url = upload(public=kind == "public"); os.remove(os.path.join(RM.MEDIA_DIR, url.split("/")[-1])); seen = []
    if kind == "paid": product(shop, riya, url)
    if kind == "chat":
        with SessionLocal() as db: db.add(M.MediaGrant(media_id=PF.mid_of(url), conv_id="cv_any")); db.commit()
    monkeypatch.setattr(RM.storage, "is_s3", lambda: True); monkeypatch.setattr(RM.storage, "url", lambda name, **k: (seen.append(k), "https://bucket.example/x")[1])
    r = shop.get(url + f"?exp={int(time.time()) + 60}&sig=junk&key=junk", follow_redirects=False)
    assert (r.status_code, [k["public"] for k in seen]) == ((307, [True]) if kind == "public" else (404, []))

def test_names_that_look_alike_are_not_confused(shop, riya):
    url = upload(); pid = product(shop, riya, url); plain = upload()
    with SessionLocal() as db: db.get(M.Product, pid).media_url = plain[:-5] + "%.zip"; db.commit()
    assert get(shop, plain).status_code == 200

def test_bucket_links_for_paid_files_are_short(shop, riya, buyer, monkeypatch):
    from app import routes_media as RM
    import os
    url = upload(); pid = product(shop, riya, url); pay(pid); l = link(shop, buyer, pid); os.remove(os.path.join(RM.MEDIA_DIR, url.split("/")[-1])); seen = {}
    monkeypatch.setattr(RM.storage, "is_s3", lambda: True); monkeypatch.setattr(RM.storage, "url", lambda name, **k: (seen.update(k), "https://bucket.example/x")[1])
    r = shop.get(l, follow_redirects=False); assert r.status_code == 307 and seen["ttl"] == PF.LINK_BUCKET_SEC and not seen["public"] and r.headers["cache-control"] == "no-store"
    seen.clear(); assert shop.get(url, follow_redirects=False).status_code == 404 and not seen

def test_lists_give_the_link_only_to_owners(shop, riya, buyer, other, admin):
    url = upload(); pid = product(shop, riya, url); pay(pid); f = lambda h: next(p for p in shop.get("/store", headers=h).json() if p["id"] == pid)["mediaUrl"]  # noqa: E731
    assert f(other) is None and get(shop, f(buyer)).status_code == 200 and get(shop, f(riya)).status_code == 200
    assert get(shop, next(p for p in shop.get("/me/purchases", headers=buyer).json() if p["id"] == pid)["mediaUrl"]).status_code == 200
    assert next(p for p in shop.get("/admin/store", headers=admin).json()["products"] if p["id"] == pid)["mediaUrl"] is None


@pytest.mark.parametrize("rules,want", [
    ([], None), ([lambda *a: None], None), ([ok(private=False)], A.Access(True, False)), ([lambda *a: A.DENY], A.DENY),
    ([ok(), lambda *a: A.DENY], A.DENY), ([lambda *a: A.DENY, ok()], A.DENY), ([lambda *a: None, lambda *a: A.DENY, ok()], A.DENY),
    ([ok(private=False, ttl=300), ok(private=True, ttl=60, store=False)], A.Access(True, True, 60, False)), ([ok(ttl=None), ok(ttl=60)], A.Access(True, True, 60)),
    ([ok(), lambda *a: 1 / 0], A.DENY), ([lambda *a: 1 / 0, ok()], A.DENY), ([ok(private=False), lambda *a: None], A.Access(True, False))])
def test_one_refusal_beats_every_permission_and_the_strictest_wins(monkeypatch, rules, want):
    monkeypatch.setattr(A, "_rules", lambda: [(str(i), r) for i, r in enumerate(rules)]); m = type("F", (), {"id": "f1"})()
    assert A.special(None, m, "f1.zip", None, A.Link()) == want


@pytest.mark.parametrize("status", ["pending", "held", "blocked"])
@pytest.mark.parametrize("role,ok_", [("moderator", True), ("super_admin", True), ("finance_admin", False), ("marketing_admin", False)])
def test_the_safety_reviewer_can_see_a_held_paid_file_and_nobody_else_new(shop, riya, buyer, status, role, ok_):
    from tests.test_admin_roles import as_role
    url = upload(); pid = product(shop, riya, url); pay(pid)
    with SessionLocal() as db: db.get(M.MediaFile, PF.mid_of(url)).scan_status = status; db.commit()
    assert get(shop, url, as_role(shop, role)).status_code == (200 if ok_ else 404) and get(shop, url, buyer).status_code == 404 and get(shop, url).status_code == 404

def test_once_it_is_clean_the_reviewer_has_no_way_in(shop, riya):
    from tests.test_admin_roles import as_role
    url = upload(); product(shop, riya, url); assert get(shop, url, as_role(shop, "moderator")).status_code == 404

@pytest.mark.parametrize("how", ["chat", "zap"])
@pytest.mark.parametrize("via", ["create", "new file", "new price"])
def test_a_file_already_sent_to_someone_cannot_be_sold(shop, riya, how, via):
    url = upload(view_once=how == "zap")
    if how == "chat":
        with SessionLocal() as db: db.add(M.MediaGrant(media_id=PF.mid_of(url), conv_id="cv_any")); db.commit()
    if via == "create": r = shop.post("/store/products", json={"title": "x", "price": 9900, "mediaUrl": url}, headers=riya)
    elif via == "new file": r = shop.patch(f"/store/products/{product(shop, riya, upload())}", json={"mediaUrl": url}, headers=riya)
    else:
        pid = product(shop, riya, None, 0)
        with SessionLocal() as db: db.get(M.Product, pid).media_url = url; db.commit()
        r = shop.patch(f"/store/products/{pid}", json={"price": 9900}, headers=riya)
    assert r.status_code == 400
    with SessionLocal() as db: assert not PF.is_paid(db, PF.mid_of(url))

def test_two_edits_at_once_lose_no_old_file(shop, riya):
    import threading
    url = upload(); pid = product(shop, riya, url); pay(pid); new = [upload(), upload()]; holder = SessionLocal(); holder.get(M.Product, pid, with_for_update=True); out = []
    ts = [threading.Thread(target=lambda u=u: out.append(shop.patch(f"/store/products/{pid}", json={"mediaUrl": u}, headers=riya).status_code)) for u in new]; [t.start() for t in ts]
    ts[0].join(1); assert not out; holder.rollback(); holder.close(); [t.join(20) for t in ts]; assert out == [200, 200]
    with SessionLocal() as db: last = db.get(M.Product, pid).media_url; assert all(PF.is_paid(db, PF.mid_of(u)) for u in [url, *new]) and last in new


def test_a_held_paid_file_that_is_also_in_a_chat_or_a_zap_stays_closed_to_the_reviewer(shop, riya):
    from tests.test_admin_roles import as_role
    for kw in ({}, {"view_once": True}):
        url = upload(); pid = product(shop, riya, url)
        with SessionLocal() as db:
            m = db.get(M.MediaFile, PF.mid_of(url)); m.scan_status = "pending"
            if kw: m.view_once = True
            else: db.add(M.MediaGrant(media_id=m.id, conv_id="cv_any"))
            db.commit()
        assert get(shop, url, as_role(shop, "moderator")).status_code == 404
def test_a_rule_that_raises_shuts_the_reviewer_out_too(shop, riya, monkeypatch):
    from tests.test_admin_roles import as_role
    url = upload(); product(shop, riya, url)
    with SessionLocal() as db: db.get(M.MediaFile, PF.mid_of(url)).scan_status = "pending"; db.commit()
    h = as_role(shop, "moderator"); monkeypatch.setattr(PF, "items", lambda *a: 1 / 0); assert get(shop, url, h).status_code == 404

def test_an_order_waits_for_an_edit_and_gets_the_new_price_and_file(shop, riya, buyer, monkeypatch):
    import threading
    from app.providers import razorpay
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})
    from app import sandbox; monkeypatch.setattr(sandbox, "SANDBOX_MONEY", True)
    url, new, out = upload(), upload(), []; pid = product(shop, riya, url)
    with SessionLocal() as db:
        p = PF.lock_item(db, pid); PF.before_change(db, p, new, 5000); p.media_url, p.price = new, 5000; db.flush()
        t = threading.Thread(target=lambda: out.append(shop.post("/store/orders", json={"productId": pid}, headers=buyer).json())); t.start(); t.join(1); assert not out
        db.commit()
    t.join(20)
    with SessionLocal() as db: o = db.get(M.Order, out[0]["orderId"]); assert o.amount == 5000; mark_paid(db, o.id, o.provider); db.commit(); assert PF.bought(db, db.get(M.Product, pid), db.get(M.User, "u4")) == new

def test_an_edit_waits_for_an_order(shop, riya, buyer):
    import threading
    url, out = upload(), []; pid = product(shop, riya, url)
    with SessionLocal() as db:
        PF.lock_item(db, pid); t = threading.Thread(target=lambda: out.append(shop.patch(f"/store/products/{pid}", json={"price": 0}, headers=riya).status_code)); t.start(); t.join(1); assert not out
        db.add(M.Order(user_id="u4", kind="product", ref_id=pid, creator_id="usr_riya", amount=9900, provider="razorpay", status="created")); db.commit()
    t.join(20); assert out == [400]        # it saw the order that came first

@pytest.mark.parametrize("step", [0, -5000])
def test_a_clock_that_stands_still_or_goes_back_changes_nothing(shop, riya, monkeypatch, step):
    t = [10**12]; monkeypatch.setattr(PF.M, "now_ms", lambda: t[0]); a, b = upload(), upload(); pid = product(shop, riya, a)
    with SessionLocal() as db: db.add(M.Order(user_id="u4", kind="product", ref_id=pid, creator_id="usr_riya", amount=1, provider="razorpay", status="paid", at=t[0])); db.commit()
    t[0] += step; assert shop.patch(f"/store/products/{pid}", json={"mediaUrl": b}, headers=riya).status_code == 200
    with SessionLocal() as db:
        assert PF.bought(db, db.get(M.Product, pid), db.get(M.User, "u4")) == a and PF.history(db, pid)[0][0] > 10**12
        o = M.Order(user_id="u5", kind="product", ref_id=pid, creator_id="usr_riya", amount=1, provider="razorpay", status="paid"); PF.order_time(db, o); db.add(o); db.commit()
        assert PF.bought(db, db.get(M.Product, pid), db.get(M.User, "u5")) == b

def test_an_old_item_with_an_outside_address_still_reaches_its_buyer(shop, riya, buyer, other):
    pid = product(shop, riya, upload()); pay(pid)
    with SessionLocal() as db: db.get(M.Product, pid).media_url = "https://files.example/x.zip"; db.commit()
    assert link(shop, buyer, pid) == "https://files.example/x.zip" and link(shop, other, pid) == 403


def report(c, h, url): return c.post("/speakup", json={"category": "spam", "targetType": "none", "details": "please look at this file", "evidence": [url]}, headers=h)
def test_evidence_and_sale_exclude_each_other(shop, riya):
    from app.routes_speakup import own_attachments
    from fastapi import HTTPException
    url = upload(); product(shop, riya, url)
    with SessionLocal() as db:
        with pytest.raises(HTTPException) as e: own_attachments(db, db.get(M.User, "usr_riya"), [url])
        assert e.value.status_code == 400
        u2 = upload(); db.add(M.Ticket(code="SU-T1", reporter_id="usr_riya", category="spam", target_type="none", details="x", evidence=[u2], at=M.now_ms(), updated_at=M.now_ms())); db.commit()
    assert shop.post("/store/products", json={"title": "x", "price": 9900, "mediaUrl": u2}, headers=riya).status_code == 400

@pytest.mark.parametrize("status", ["clean", "pending"])
@pytest.mark.parametrize("role,ok_", [("moderator", True), ("finance_admin", False), ("marketing_admin", False), ("creator", False)])
def test_evidence_that_is_sold_opens_for_the_reports_reviewer_bound_and_audited(shop, riya, status, role, ok_):
    from tests.test_admin_roles import as_role
    url, else_ = upload(), upload(); product(shop, riya, url); product(shop, riya, else_)
    with SessionLocal() as db:
        ts = [M.Ticket(code=f"SU-{i}", reporter_id="usr_riya", category="spam", target_type="none", details="x", evidence=[u], at=M.now_ms(), updated_at=M.now_ms()) for i, u in enumerate((url, else_))]
        db.add_all(ts); db.get(M.MediaFile, PF.mid_of(url)).scan_status = status; db.commit(); t, t2 = (x.id for x in ts)
    h = as_role(shop, role); r = shop.post(f"/admin/speakup/{t}/evidence", json={"url": url}, headers=h); assert (r.status_code == 200) is ok_
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "report.evidence_opened", M.Audit.detail.contains(PF.mid_of(url))).count() == int(ok_)
    if not ok_: return
    l = r.json()["url"]; assert get(shop, l, h).status_code == 200 and (get(shop, l).status_code == 200) is (status == "clean")
    assert shop.post(f"/admin/speakup/{t}/evidence", json={"url": else_}, headers=h).status_code == 404 and get(shop, PF.link_for(else_, t, "u5", kind="report")).status_code == 404
    with SessionLocal() as db: db.get(M.Ticket, t).evidence = []; db.commit()
    assert get(shop, l, h).status_code == (404 if status == "clean" else 200)      # bound to the report; a held one is the reviewer's anyway
    with SessionLocal() as db: db.get(M.Ticket, t).evidence = [url]; db.get(M.User, "u5").role = "creator"; db.commit()
    assert get(shop, l).status_code == 404

@pytest.mark.parametrize("where", ["details", "staff note", "rating", "support text", "staff reply", "legal order row", "evidence of someone else", "longer id", "https", "odd history"])
def test_typed_text_never_makes_a_file_an_attachment(shop, riya, where):
    from tests.test_admin_roles import as_role
    url = upload(); product(shop, riya, url); mid = PF.mid_of(url); h = as_role(shop, "moderator")
    kw = dict(code="SU-X", reporter_id="u4", category="spam", target_type="none", details="x", evidence=[], history=[], at=M.now_ms(), updated_at=M.now_ms()); H = lambda **k: kw.update(history=[{"at": 1, **k}])  # noqa: E731
    if where == "details": kw["details"] = f"see {url} please"
    elif where == "staff note": H(by="@mod", note=f"look at {url}", public=url)
    elif where == "rating": H(rating=5, ratingNote=url)
    elif where == "support text": H(**{"from": "user"}, msg=url, attachments=[])
    elif where == "staff reply": H(**{"from": "staff"}, msg="x", attachments=[url])
    elif where == "legal order row": kw.update(category="legal_order", reporter_id="u5", evidence=[url])
    elif where == "evidence of someone else": kw["evidence"] = [url]
    elif where == "longer id": kw.update(reporter_id="usr_riya", evidence=[f"/media/{mid}0.zip", f"/media/0{mid}.zip", f"/media/{mid[:-1]}.zip"])
    elif where == "https": kw.update(reporter_id="usr_riya", evidence=[f"https://evil.example{url}"])
    else: kw.update(reporter_id="usr_riya", history=["text " + url, None, {"from": "user", "attachments": None}, {"from": "user", "attachments": [5, {"u": url}]}])
    with SessionLocal() as db: x = M.Ticket(**kw); db.add(x); db.commit(); t = x.id
    assert shop.post(f"/admin/speakup/{t}/evidence", json={"url": url}, headers=h).status_code == 404 and get(shop, PF.link_for(url, t, "u5", kind="report")).status_code == 404
    with SessionLocal() as db: assert not db.query(M.Audit).filter_by(action="report.evidence_opened").count()

def test_a_reply_on_a_support_request_is_an_attachment(shop, riya):
    from tests.test_admin_roles import as_role
    url = upload(); product(shop, riya, url)
    with SessionLocal() as db: x = M.Ticket(code="SU-R", reporter_id="usr_riya", category="spam", target_type="none", details="x", evidence=[], history=[{"at": 1, "from": "user", "msg": "here", "attachments": [url]}], at=M.now_ms(), updated_at=M.now_ms()); db.add(x); db.commit(); t = x.id
    assert get(shop, shop.post(f"/admin/speakup/{t}/evidence", json={"url": url}, headers=as_role(shop, "moderator")).json()["url"]).status_code == 200

def test_a_legal_order_takes_only_the_staff_members_own_uploads(shop, riya):
    from tests.test_admin_roles import as_role
    h = as_role(shop, "moderator"); theirs, mine, sold = upload(), upload("u5"), upload(); product(shop, riya, sold)
    b = lambda e: {"authority": "Court", "reference": "REF/1", "orderDate": "2026-11-01", "targetType": "user", "targetId": "u4", "details": "take down", "evidence": e}  # noqa: E731
    assert [shop.post("/admin/speakup/legal-order", json=b([e]), headers=h).status_code for e in (theirs, sold, "/media/nope.zip")] == [400, 400, 400]
    r = shop.post("/admin/speakup/legal-order", json=b([mine, "https://court.example/o.pdf"]), headers=h); assert r.status_code == 200, r.text

def test_members_of_an_old_chat_keep_the_photo_that_was_sold_later(shop, riya, buyer, other):
    from app.routes_media import signed_attachment
    url = upload(); pid = product(shop, riya, url)
    with SessionLocal() as db:
        c = db.query(M.Conv).first(); c.members = [{"id": "u4"}, {"id": "usr_riya"}] if c.members and isinstance(c.members[0], dict) else ["u4", "usr_riya"]
        db.add(M.MediaGrant(media_id=PF.mid_of(url), conv_id=c.id)); db.commit()
    assert get(shop, url, buyer).status_code == 200 and get(shop, url, other).status_code == 404 and get(shop, url).status_code == 404
    assert get(shop, signed_attachment({"url": url})["url"]).status_code == 200      # the chat's own link, as they have it today

@pytest.mark.parametrize("who", ["second buyer", "edit", "payment", "webhook"])
def test_a_slow_gateway_holds_nobody_else(shop, riya, buyer, other, admin, monkeypatch, who):
    import threading, time as T
    from app.providers import razorpay
    gate, inside, first, done = threading.Event(), threading.Event(), [], []
    def slow(cfg, **k):
        if not inside.is_set(): inside.set(); gate.wait(20)
        return {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"}
    monkeypatch.setattr(razorpay, "create_link", slow); monkeypatch.setattr(razorpay, "link_paid", lambda cfg, ref: 9900); shop.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "w"}}, headers=admin)
    url = upload(); r = shop.post("/store/products", json={"title": "pop", "price": 9900, "mediaUrl": url, "stock": 9}, headers=riya); pid = r.json()["id"]
    with SessionLocal() as db: o = M.Order(user_id="u6", kind="product", ref_id=pid, creator_id="usr_riya", amount=9900, provider="razorpay", provider_ref="pl_x", status="created"); db.add(o); db.commit(); oid = o.id
    t = threading.Thread(target=lambda: first.append(shop.post("/store/orders", json={"productId": pid}, headers=buyer).status_code)); t.start(); assert inside.wait(10)
    def other_one():
        if who == "second buyer": done.append(shop.post("/store/orders", json={"productId": pid}, headers=other).status_code)
        elif who == "edit": done.append(shop.patch(f"/store/products/{pid}", json={"title": "new"}, headers=riya).status_code)
        elif who == "payment":
            with SessionLocal() as db: mark_paid(db, oid, "razorpay"); db.commit(); done.append(200)
        else:
            import hashlib, hmac, json
            body = json.dumps({"event": "payment_link.paid", "payload": {"payment_link": {"entity": {"reference_id": oid}}}}).encode()
            r = shop.post("/webhooks/razorpay", content=body, headers={"X-Razorpay-Signature": hmac.new(b"w", body, hashlib.sha256).hexdigest()}); assert r.json()["status"] == "paid"; done.append(r.status_code)
    s = T.monotonic(); t2 = threading.Thread(target=other_one); t2.start(); t2.join(6); took = T.monotonic() - s; gate.set(); t.join(20); t2.join(20)
    assert done == [200] and took < 5 and first == [200]

@pytest.mark.parametrize("n", [1, 5])
def test_queries_per_image_and_per_list_do_not_grow_with_what_was_sold(shop, riya, buyer, n):
    from sqlalchemy import event
    from app.db import engine
    q, plain, url = [], upload(public=True), upload(); pid = product(shop, riya, url); pay(pid)
    for _ in range(n): product(shop, riya, upload()); assert shop.patch(f"/store/products/{pid}", json={"mediaUrl": upload()}, headers=riya).status_code == 200
    def seen(c, cur, st, *a): q.append(st)
    event.listen(engine, "before_cursor_execute", seen)
    try:
        get(shop, plain); image = len(q); q.clear(); get(shop, url, buyer); paid = len(q); q.clear(); shop.get("/store", headers=buyer); store = len(q)
    finally: event.remove(engine, "before_cursor_execute", seen)
    print(f"QUERIES n={n}: public image {image}, paid file {paid}, store list {store}")
    assert image <= 8 and paid <= 14
