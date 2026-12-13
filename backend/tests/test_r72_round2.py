"""R72 slice 3, round 2: photo tags (approve before showing), reposts (only when the author allows), the duck curve, product colour variants. All OFF."""
import pytest
from app import models as M, timeline_render as tr
from app.db import SessionLocal
from tests.conftest import login

U4 = "u4@demo.vibeloop.app"


@pytest.fixture
def on(monkeypatch):
    from app import config
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    def set_(k, v=True): monkeypatch.setitem(BASE["features"], k, v); cache.clear()
    return set_


def _photo(client, h, text="a photo"):
    with SessionLocal() as db: db.merge(M.MediaFile(id="r72pic", owner_id="usr_riya", mime="image/png", size=1, kind="image")); db.commit()
    r = client.post("/posts", headers=h, json={"kind": "photo", "text": text, "mediaUrl": "/media/r72pic.png"}); assert r.status_code == 200, r.text
    return r.json()["id"]


def test_photo_tags_wait_for_the_person(client, riya, on):
    pid = _photo(client, riya); zoya = login(client, U4)
    assert client.post(f"/posts/{pid}/tags", headers=riya, json={"userId": "u4", "x": 0.5, "y": 0.5}).status_code == 403   # OFF
    on("photoTags")
    assert client.post(f"/posts/{pid}/tags", headers=zoya, json={"userId": "u3", "x": 0.5, "y": 0.5}).status_code == 404   # only the author tags
    r = client.post(f"/posts/{pid}/tags", headers=riya, json={"userId": "u4", "x": 0.2, "y": 0.3}); assert r.status_code == 200 and r.json()["status"] == "pending"
    other = login(client, "admin@vibeloop.app")
    assert client.get(f"/posts/{pid}/tags", headers=other).json()["items"] == []                    # nobody else sees it yet
    assert [x["userId"] for x in client.get("/me/tags/pending", headers=zoya).json()["items"]] == ["u4"]
    assert client.post(f"/posts/{pid}/tags/u4/approve", headers=riya).status_code == 404            # only they can say yes
    assert client.post(f"/posts/{pid}/tags/u4/approve", headers=zoya).json()["status"] == "approved"
    assert [x["userId"] for x in client.get(f"/posts/{pid}/tags", headers=other).json()["items"]] == ["u4"]
    gone = client.delete(f"/posts/{pid}/tags/u4", headers=zoya); assert gone.status_code == 200                  # they can take it off any time
    assert client.get(f"/posts/{pid}/tags", headers=other).json()["items"] == []
    with SessionLocal() as db: db.add(M.Edge(user_id="u4", kind="block", target="usr_riya")); db.commit()
    try: assert client.post(f"/posts/{pid}/tags", headers=riya, json={"userId": "u4", "x": 0.1, "y": 0.1}).status_code == 400   # a blocked pair can't tag
    finally:
        with SessionLocal() as db: db.query(M.Edge).filter(M.Edge.user_id == "u4", M.Edge.kind == "block").delete(); db.commit()


def test_photo_tags_are_the_persons_data():
    from app import erase_extra as E, export_kv as X
    assert "phototag" in E.BY_PERSON and "phototag" in E.BY_POST and "phototag" in X.GIVEN
    with SessionLocal() as db:
        db.merge(M.KV(ns="phototag", key="pX:u5", value={"by": "usr_riya", "x": 0.1, "y": 0.2, "status": "approved", "at": 1})); db.commit()
        E._kv_by_part(db, {"phototag": ""}, {"u5"}); db.commit()
        assert db.get(M.KV, ("phototag", "pX:u5")) is None


def test_reposts_only_when_allowed(client, riya, on):
    pid = _photo(client, riya, "repost me"); zoya = login(client, U4)
    assert client.post(f"/posts/{pid}/repost", headers=zoya, json={}).status_code == 403             # OFF
    on("reposts")
    assert client.post(f"/posts/{pid}/repost", headers=zoya, json={}).status_code == 403             # the author hasn't allowed it
    assert client.put(f"/posts/{pid}/reposts", headers=zoya, json={"allow": True}).status_code == 404  # only the author decides
    assert client.put(f"/posts/{pid}/reposts", headers=riya, json={"allow": True}).status_code == 200
    r = client.post(f"/posts/{pid}/repost", headers=zoya, json={"text": "look"}); assert r.status_code == 200, r.text
    rid = r.json()["id"]
    got = client.get(f"/posts/{rid}/repost-of", headers=riya); assert got.status_code == 200 and got.json()["post"]["id"] == pid and got.json()["author"]["id"] == "usr_riya"
    assert client.post(f"/posts/{rid}/repost", headers=riya, json={}).status_code == 400              # a repost of a repost points at the original: riya's own
    client.put(f"/posts/{pid}/reposts", headers=riya, json={"allow": False})
    assert client.get(f"/posts/{rid}/repost-of", headers=zoya).status_code == 404                     # switched off: gone from every repost
    client.put(f"/posts/{pid}/reposts", headers=riya, json={"allow": True})
    with SessionLocal() as db: db.get(M.Post, pid).hidden = True; db.commit()
    assert client.get(f"/posts/{rid}/repost-of", headers=zoya).status_code == 404                     # removed original: gone too
    assert client.get("/me/reposts-default", headers=riya).json() == {"allow": False}                 # the account default is OFF


def test_duck_curve():
    assert tr.duck_filter() == "[bed][key]sidechaincompress=threshold=0.05:ratio=8:attack=20:release=300[ducked]"   # the curve used before
    assert "ratio=20" in tr.duck_filter("strong") and "ratio=4" in tr.duck_filter("light") and tr.duck_filter("bogus") == tr.duck_filter()
    doc = {"duckLevel": "strong"}
    assert tr.duck_level(doc, False) == "normal" and tr.duck_level(doc, True) == "strong"             # OFF: the chosen curve is not used
    audio = [{"path": "/m/s.mp3", "at": 0, "until": 2, "gain": -12, "duck": True}]
    fc = lambda d: (c := tr.build("ffmpeg", "/v.mp4", "/o.mp4", audio, [], True, duck=d))[c.index("-filter_complex") + 1]  # noqa: E731
    assert tr.duck_filter("strong") in fc("strong") and tr.duck_filter() in fc("normal")


def test_product_variants(client, riya, on):
    on("store"); on("money")
    r = client.post("/store/products", headers=riya, json={"title": "Wallpaper pack", "price": 0})
    if r.status_code != 200: pytest.skip(f"store not open in this setup: {r.text}")
    pid = r.json()["id"]
    body = {"variants": [{"name": "Mango", "hex": "#FFC23D"}, {"name": "Sea", "hex": "#2F80ED", "previewUrl": None}]}
    assert client.put(f"/store/products/{pid}/variants", headers=riya, json=body).status_code == 403      # OFF
    on("productVariants")
    assert client.put(f"/store/products/{pid}/variants", headers=login(client, U4), json=body).status_code == 404   # not theirs
    assert client.put(f"/store/products/{pid}/variants", headers=riya, json={"variants": [{"name": "x", "hex": "red"}]}).status_code == 422
    assert client.put(f"/store/products/{pid}/variants", headers=riya, json=body).status_code == 200
    got = client.get(f"/store/products/{pid}/variants", headers=riya).json()
    assert [v["name"] for v in got["variants"]] == ["Mango", "Sea"] and got["variants"][0]["id"]


def test_duck_curve_setting_on_the_render(client, riya, monkeypatch, on):
    """ON: the author's chosen curve reaches ffmpeg; OFF: the render uses the curve it always had."""
    import os, tempfile, types
    from app.config_resolver import BASE
    scratch = tempfile.mkdtemp(prefix="dk", dir=os.environ.get("TMPDIR") or None)
    vid = os.path.join(scratch, "v.mp4"); open(vid, "wb").write(b"old")
    doc = {"tracks": [{"id": "m", "kind": "music", "items": [{"id": "a", "src": "/media/dk.mp3", "at": 0, "until": 3}]}]}
    seen = []
    def run(cmd): seen.append(cmd); open(cmd[-1], "wb").write(b"new")
    on("videoTimeline")
    with SessionLocal() as db:
        p = types.SimpleNamespace(id="p-dk", author_id="usr_riya", edit={})
        db.merge(M.KV(ns="timeline", key="p-dk", value=doc)); db.merge(M.KV(ns="duckcurve", key="p-dk", value={"level": "strong"}))
        db.merge(M.MediaFile(id="dk", owner_id="usr_riya", mime="audio/mpeg", size=1, kind="audio")); db.commit()
        args = (db, p, vid, True, run, lambda u: "/m/dk.mp3" if u.startswith("/media/") else None, "ffmpeg", scratch)
        assert tr.apply(*args) is True and tr.duck_filter() in seen[-1][seen[-1].index("-filter_complex") + 1]      # duckCurve OFF
        on("duckCurve"); db.info.clear()
        assert tr.apply(*args) is True and tr.duck_filter("strong") in seen[-1][seen[-1].index("-filter_complex") + 1]
        db.query(M.KV).filter(M.KV.key == "p-dk").delete(); db.commit()


def test_my_followers_count(client, riya):
    with SessionLocal() as db:
        from sqlalchemy import func, select
        n = db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "follow", M.Edge.target == "usr_riya"))
    assert client.get("/me/followers-count", headers=riya).json() == {"followers": n}


def _teen(uid, on=True):
    with SessionLocal() as db:
        u = db.get(M.User, uid); u.profile = {**(u.profile or {}), "teen": on, "birthDate": "2012-01-01" if on else "1995-01-01"}; db.commit()


def test_tags_refuse_minors_declined_stays_and_one_notice(client, riya, on):
    on("photoTags"); pid = _photo(client, riya, "minors"); zoya = login(client, U4)
    from app.v2common import are_friends
    with SessionLocal() as db: stranger = next(i for i in ("u5", "u6", "u3", "u2", "u1") if db.get(M.User, i) and not are_friends(db, "usr_riya", i))
    _teen(stranger)
    try: assert client.post(f"/posts/{pid}/tags", headers=riya, json={"userId": stranger, "x": 0.5, "y": 0.5}).status_code == 400   # an adult and a teen who aren't friends
    finally: _teen(stranger, False)
    tag = lambda: client.post(f"/posts/{pid}/tags", headers=riya, json={"userId": "u4", "x": 0.5, "y": 0.5}).status_code  # noqa: E731
    with SessionLocal() as db: before = db.query(M.Notice).filter(M.Notice.user_id == "u4").count()
    assert tag() == 200; gone = client.delete(f"/posts/{pid}/tags/u4", headers=riya); assert gone.status_code == 200 and tag() == 200   # the author's own take-back and again
    with SessionLocal() as db: assert db.query(M.Notice).filter(M.Notice.user_id == "u4").count() == before + 1   # one notice per Drop and person
    gone = client.delete(f"/posts/{pid}/tags/u4", headers=zoya); assert gone.status_code == 200                  # they decline: a marker stays
    assert tag() == 400 and client.get(f"/posts/{pid}/tags", headers=riya).json()["items"] == []    # never shown, no tagging again
    gone = client.delete(f"/posts/{pid}/tags/u4", headers=riya); assert gone.status_code == 404                  # only they clear it
    gone = client.delete(f"/posts/{pid}/tags/u4", headers=zoya); assert gone.status_code == 200 and tag() == 200
    gone = client.delete(f"/posts/{pid}", headers=riya); assert gone.status_code == 200
    with SessionLocal() as db: assert not db.query(M.KV).filter(M.KV.ns.in_(["phototag", "phototold"]), M.KV.key.startswith(pid + ":")).count()   # gone with the Drop


def test_a_minors_public_drop_can_be_reposted_with_credit_and_default_is_settings_safe(client, riya, on):
    # owner, 5 Dec: a minor's Drops may be reposted like anyone's, always crediting the original
    on("reposts"); pid = _photo(client, riya, "teen drop"); zoya = login(client, U4)
    client.put(f"/posts/{pid}/reposts", headers=riya, json={"allow": True})
    _teen("usr_riya")
    try:
        r = client.post(f"/posts/{pid}/repost", headers=zoya, json={}); assert r.status_code == 200, r.text
        of = client.get(f"/posts/{r.json()['id']}/repost-of", headers=zoya); assert of.status_code == 200, of.text
        assert of.json()["post"]["id"] == pid and of.json()["author"]["id"] == "usr_riya"     # credited to its author
    finally: _teen("usr_riya", False)
    assert client.put("/me/reposts-default", headers=riya, json={"allow": True}).json() == {"allow": True}
    from app.user_json import OWN_ROUTE, SHAPES
    assert "repostsDefault" in OWN_ROUTE["settings"] and SHAPES["settings"].clean({"repostsDefault": "yes"}).get("repostsDefault") in (None, False)
    client.put("/me/reposts-default", headers=riya, json={"allow": False})


def test_product_colours_erased_with_the_seller():
    from app import erase_extra as E, export_kv as X
    assert E.BY_OWNER.get("prodvar") == "owner" and "ordervar" in E.BY_PERSON and "ordervar" in X.GIVEN


def test_colour_price_stock_and_file_at_checkout(client, riya, admin, on, monkeypatch):
    """The colour's own price is charged (the app's is never read), a sold-out colour is refused, the paid colour's file opens, the choice is kept."""
    from app.providers import razorpay
    from app.routes_money import mark_paid
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})   # test path: no live call
    client.put("/admin/money/settings", headers=admin, json={"money": True, "store": True})
    client.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "w"}}, headers=admin)
    def f(owner="usr_riya"):
        with SessionLocal() as db: mid = M.nid("f").replace("_", ""); db.add(M.MediaFile(id=mid, owner_id=owner, mime="application/zip", size=10, kind="file")); db.commit()
        return f"/media/{mid}.zip"
    pid = client.post("/store/products", json={"title": "Wall pack", "price": 9900, "mediaUrl": f(), "rightsDeclared": True}, headers=riya).json()["id"]
    buyer = login(client, U4)
    sea_file = f()
    on("productVariants")
    vs = client.put(f"/store/products/{pid}/variants", headers=riya, json={"variants": [{"name": "Sea", "hex": "#2F80ED", "price": 14900, "stock": 1, "fileUrl": sea_file}, {"name": "Mango", "hex": "#FFC23D"}]}).json()["variants"]
    sea, mango = vs[0]["id"], vs[1]["id"]
    seen = client.get(f"/store/products/{pid}/variants", headers=buyer).json()["variants"]
    assert "fileUrl" not in seen[0] and seen[0]["hasFile"] is True                                   # the file stays the seller's
    assert client.post("/store/orders", headers=buyer, json={"productId": pid, "variantId": "nope"}).status_code == 404
    o = client.post("/store/orders", headers=buyer, json={"productId": pid, "variantId": sea, "amount": 1}).json()
    with SessionLocal() as db:
        assert db.get(M.Order, o["orderId"]).amount == 14900                                         # the colour's price, from the server
        assert db.get(M.KV, ("ordervar", f"u4:{o['orderId']}")).value["variant"] == sea
        mark_paid(db, o["orderId"], "razorpay"); db.commit()
        assert next(v for v in db.get(M.KV, ("prodvar", pid)).value["variants"] if v["id"] == sea)["stock"] == 0
    link = client.get(f"/store/products/{pid}/access", headers=buyer).json()["url"]
    assert sea_file.split("/")[-1].split(".")[0] in link                                            # the Sea file
    other = login(client, "admin@vibeloop.app")
    assert client.post("/store/orders", headers=other, json={"productId": pid, "variantId": sea}).status_code == 409   # Sea is sold out
    o2 = client.post("/store/orders", headers=other, json={"productId": pid, "variantId": mango}).json()
    with SessionLocal() as db: assert db.get(M.Order, o2["orderId"]).amount == 9900                 # no own price: the product's
    on("productVariants", False)
    assert client.post("/store/orders", headers=other, json={"productId": pid, "variantId": mango}).status_code == 400   # OFF: colours are refused


def test_last_piece_of_a_colour_is_sold_once(client, riya, admin, on, monkeypatch):
    """Money read (vibeloop3): an open payment page holds the colour's last piece; a payment that comes anyway raises the sold-out alert."""
    from app.providers import razorpay
    from app.routes_money import mark_paid
    from app import pay_orders
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})   # test path
    client.put("/admin/money/settings", headers=admin, json={"money": True, "store": True})
    client.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "w"}}, headers=admin)
    with SessionLocal() as db: mid = M.nid("f").replace("_", ""); db.add(M.MediaFile(id=mid, owner_id="usr_riya", mime="application/zip", size=10, kind="file")); db.commit()
    pid = client.post("/store/products", json={"title": "Last one", "price": 9900, "mediaUrl": f"/media/{mid}.zip", "rightsDeclared": True}, headers=riya).json()["id"]
    on("productVariants")
    vid = client.put(f"/store/products/{pid}/variants", headers=riya, json={"variants": [{"name": "Ink", "hex": "#111111", "stock": 1}]}).json()["variants"][0]["id"]
    a, b = login(client, U4), login(client, "admin@vibeloop.app")
    oa = client.post("/store/orders", headers=a, json={"productId": pid, "variantId": vid}); assert oa.status_code == 200, oa.text
    assert client.post("/store/orders", headers=b, json={"productId": pid, "variantId": vid}).status_code == 409   # A's open page holds it
    with SessionLocal() as db:      # a second order made anyway (e.g. before the hold existed), then both paid
        ob = M.Order(user_id="usr_admin", kind="product", ref_id=pid, creator_id="usr_riya", amount=9900, provider="razorpay", status="created"); db.add(ob); db.flush()
        db.merge(M.KV(ns="ordervar", key=f"usr_admin:{ob.id}", value={"product": pid, "variant": vid, "name": "Ink", "hex": "#111111", "at": 1})); db.commit(); obid = ob.id
        mark_paid(db, oa.json()["orderId"], "razorpay"); db.commit()
        mark_paid(db, obid, "razorpay"); db.commit()
        alerts = (db.get(M.KV, (pay_orders.NS, obid)).value or {}).get("alerts", [])
        assert any("sold out" in x for x in alerts)
        assert not (db.get(M.KV, (pay_orders.NS, oa.json()["orderId"])) and any("sold out" in x for x in (db.get(M.KV, (pay_orders.NS, oa.json()["orderId"])).value or {}).get("alerts", [])))


def test_tags_from_someone_leaving_are_not_asked_or_approved(client, riya, on):
    """The leaving rule (test_erasure_waits): a tag by somebody who is leaving is neither listed nor approvable."""
    from app.leaving import LIST
    on("photoTags"); pid = _photo(client, riya, "leaving"); zoya = login(client, U4)
    assert client.post(f"/posts/{pid}/tags", headers=riya, json={"userId": "u4", "x": 0.4, "y": 0.4}).status_code == 200
    def leave(on):
        with SessionLocal() as db:
            u = db.get(M.User, "usr_riya"); st = dict(u.settings or {})
            if on: st["deleteAt"] = M.now_ms() + 86_400_000
            else: st.pop("deleteAt", None)
            u.settings = st; db.flush()      # the leaving list follows the settings by itself
            if on and not db.get(M.KV, (LIST, "usr_riya")): db.add(M.KV(ns=LIST, key="usr_riya", value={"at": 1}))
            if not on: db.query(M.KV).filter(M.KV.ns == LIST, M.KV.key == "usr_riya").delete()
            db.commit()
    leave(True)
    try:
        assert client.get("/me/tags/pending", headers=zoya).json()["items"] == []
        assert client.post(f"/posts/{pid}/tags/u4/approve", headers=zoya).status_code == 404
    finally:
        leave(False)
    assert client.post(f"/posts/{pid}/tags/u4/approve", headers=zoya).status_code == 200


def test_repost_info_says_whether_the_button_shows(client, riya, on):
    on("reposts"); pid = _photo(client, riya, "info"); zoya = login(client, U4)
    info = lambda h: client.get(f"/posts/{pid}/repost-info", headers=h).json()  # noqa: E731
    assert info(zoya)["canRepost"] is False                                          # reposts off for this Drop
    client.put(f"/posts/{pid}/reposts", headers=riya, json={"allow": True})
    assert info(zoya)["canRepost"] is True and info(riya) == {"canRepost": False, "allow": True}   # never your own
    _teen("usr_riya")
    try: assert info(zoya)["canRepost"] is True                                      # a minor's public Drop: allowed, credited (owner, 5 Dec)
    finally: _teen("usr_riya", False)
    with SessionLocal() as db: db.add(M.Edge(user_id="u4", kind="block", target="usr_riya")); db.commit()
    try: assert client.get(f"/posts/{pid}/repost-info", headers=zoya).status_code == 404 or info(zoya)["canRepost"] is False   # a block
    finally:
        with SessionLocal() as db: db.query(M.Edge).filter(M.Edge.user_id == "u4", M.Edge.kind == "block").delete(); db.commit()


def test_people_are_changed_on_a_published_drop_and_tags_from_is_kept(client, riya, on):
    """R187 §19: the author changes who is tagged after publishing; the Drop keeps its id, likes and comments; "who can tag me" is obeyed."""
    pid = _photo(client, riya, "tag me later"); zoya = login(client, U4); on("photoTags"); on("commentRules")
    client.post(f"/posts/{pid}/comments", headers=zoya, json={"text": "nice"}); client.post(f"/posts/{pid}/react", headers=zoya, json={"emoji": "❤️"})
    was = client.get(f"/posts/{pid}", headers=riya).json()
    ask = lambda: client.post(f"/posts/{pid}/tags", headers=riya, json={"userId": "u4", "x": 0.4, "y": 0.4})
    rule = lambda w: client.put("/me/comment-rules", headers=zoya, json={"tagsFrom": w})
    try:
        with SessionLocal() as db: db.query(M.Edge).filter_by(user_id="u4", kind="follow", target="usr_riya").delete(); db.commit()
        assert rule("nobody").json()["tagsFrom"] == "nobody" and ask().status_code == 400
        assert client.put("/me/comment-rules", headers=zoya, json={"slowSec": 10}).json()["tagsFrom"] == "nobody"      # an older app doesn't undo it
        rule("following"); assert ask().status_code == 400
        with SessionLocal() as db: db.add(M.Edge(user_id="u4", kind="follow", target="usr_riya")); db.commit()
        assert ask().json()["status"] == "pending"
        rule("nobody"); assert ask().status_code == 200                       # already asked: moving the spot isn't a new tag
        gone = client.delete(f"/posts/{pid}/tags/u4", headers=riya); assert gone.status_code == 200      # the author takes a person off again
        assert client.get(f"/posts/{pid}/tags", headers=riya).json()["items"] == []
        now = client.get(f"/posts/{pid}", headers=riya).json()
        assert {k: now[k] for k in now if k != "views"} == {k: was[k] for k in was if k != "views"}
    finally: client.put("/me/comment-rules", headers=zoya, json={"tagsFrom": "everyone"})
