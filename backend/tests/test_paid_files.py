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
    q = l.split("?")[1]
    for bad in (url, u2 + "?" + q, l.replace("to=u4", "to=u5"), l.replace(f"item={pid}", f"item={p2}"), l.replace("exp=", "exp=1"), l[:-30], l.replace("sig=", "sig=0"), l.split("&item")[0], l.split("&to")[0]):
        assert get(shop, bad).status_code == 404, bad

@pytest.mark.parametrize("exp", [-1, PF.LINK_SEC + 3600])
def test_a_link_lives_an_hour_at_most(shop, riya, exp):
    url = upload(); pid = product(shop, riya, url); pay(pid); t = int(time.time()) + exp; n = url.split("/")[-1]
    assert get(shop, f"{url}?exp={t}&sig={PF._sig(n, pid, 'u4', t)}&item={pid}&to=u4").status_code == 404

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
    u2 = upload(); p2 = product(shop, riya, u2); pay(p2); shop.patch(f"/store/products/{p2}", json={"price": 0}, headers=riya)
    assert get(shop, u2).status_code == 404 and get(shop, link(shop, buyer, p2)).status_code == 200 and link(shop, other, p2) == 403      # now free: the sold file isn't opened to all

def test_an_unsold_item_made_free_opens(shop, riya, other):
    url = upload(); pid = product(shop, riya, url); shop.patch(f"/store/products/{pid}", json={"price": 0}, headers=riya); assert get(shop, url).status_code == 200

@pytest.mark.parametrize("public_first", [True, False])
def test_public_and_paid(shop, riya, public_first):
    url = upload(public=public_first)
    r = shop.post("/store/products", json={"title": "x", "price": 9900, "mediaUrl": url}, headers=riya); assert r.status_code == (400 if public_first else 200)
    if not public_first:
        with SessionLocal() as db: db.get(M.MediaFile, PF.mid_of(url)).public = True; db.commit()     # a writer that sets it directly
        assert get(shop, url).status_code == 404
        assert shop.post("/sparks", json={"text": "look", "mediaUrl": url}, headers=riya).status_code == 400

def test_making_an_item_paid_with_a_public_file_is_refused(shop, riya):
    pid = product(shop, riya, upload(public=True), 0); assert shop.patch(f"/store/products/{pid}", json={"price": 9900}, headers=riya).status_code == 400

def test_a_chat_the_file_was_sent_in_does_not_open_it(shop, riya, buyer):
    url = upload(); product(shop, riya, url)
    with SessionLocal() as db: db.add(M.MediaGrant(media_id=PF.mid_of(url), conv_id="cv_any")); db.commit()
    assert get(shop, url, buyer).status_code == 404

@pytest.mark.parametrize("role,ok", [("finance_admin", True), ("super_admin", True), ("support", False), ("marketing_admin", False), ("moderator", False)])
def test_staff_need_the_stores_permission(shop, riya, role, ok):
    from tests.test_admin_roles import as_role
    url = upload(); product(shop, riya, url); assert (get(shop, url, as_role(shop, role)).status_code == 200) is ok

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
def test_view_once_stays_closed(shop, riya): assert get(shop, upload(view_once=True)).status_code == 404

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
    assert get(shop, next(p for p in shop.get("/admin/store", headers=admin).json()["products"] if p["id"] == pid)["mediaUrl"]).status_code == 200


ok = lambda **k: (lambda *a: A.Access(True, **k))  # noqa: E731
@pytest.mark.parametrize("rules,want", [
    ([], None), ([lambda *a: None], None), ([ok(private=False)], A.Access(True, False)), ([lambda *a: A.DENY], A.DENY),
    ([ok(), lambda *a: A.DENY], A.DENY), ([lambda *a: A.DENY, ok()], A.DENY), ([lambda *a: None, lambda *a: A.DENY, ok()], A.DENY),
    ([ok(private=False, ttl=300), ok(private=True, ttl=60, store=False)], A.Access(True, True, 60, False)), ([ok(ttl=None), ok(ttl=60)], A.Access(True, True, 60)),
    ([ok(), lambda *a: 1 / 0], A.DENY), ([lambda *a: 1 / 0, ok()], A.DENY), ([ok(private=False), lambda *a: None], A.Access(True, False))])
def test_one_refusal_beats_every_permission_and_the_strictest_wins(monkeypatch, rules, want):
    monkeypatch.setattr(A, "_rules", lambda: [(str(i), r) for i, r in enumerate(rules)]); m = type("F", (), {"id": "f1"})()
    assert A.special(None, m, "f1.zip", None, A.Link()) == want
