"""Money paid for media that is gone by capture: no grant, refund of that line only, once; nothing lost when it is there."""
import os, uuid
import pytest
from sqlalchemy import select
from app.db import SessionLocal
from app import models as M, media_rights as MR, models_recon as RR, price_book as PB
from app.routes_media import MEDIA_DIR

CLEAN, UHD = MR.SKU["clean"], MR.SKU["uhd"]


@pytest.fixture()
def db(client):
    s = SessionLocal()
    try: yield s
    finally: s.rollback(); s.close()


def _file(db, owner):
    i = "mu" + uuid.uuid4().hex[:12]; os.makedirs(MEDIA_DIR, exist_ok=True); open(os.path.join(MEDIA_DIR, i + ".jpg"), "wb").write(b"x")
    db.add(M.MediaFile(id=i, owner_id=owner, mime="image/jpeg", size=1, kind="image", scan_status="clean", public=True)); return f"/media/{i}.jpg"


def _setup(db, skus=(CLEAN,), items=2):
    a = db.get(M.User, "usr_riya"); b = db.scalar(select(M.User).where(M.User.email == "admin@vibeloop.app"))
    media = [{"url": _file(db, a.id), "wm": _file(db, a.id), "uhd": _file(db, a.id)} for _ in range(items)]
    p = M.Post(author_id=a.id, kind="photo", text="unlock", media=media); db.add(p); db.flush()
    db.merge(M.KV(ns="mediadl", key=p.id, value={"downloads": True}))
    ref = f"{p.id}:0"
    lines = [{"code": c, "name": c, "unitPrice": 600, "qty": 1, "amount": 600, "refundable": False, "ref": ref, "media": MR.ident(db, ref)} for c in skus]
    extra = {"code": "credit_packs.mini_package", "name": "Mini", "unitPrice": 1000, "qty": 1, "amount": 1000, "refundable": False}
    tot = 600 * len(skus) + 1000
    o = M.Order(user_id=b.id, kind="service", ref_id="q", creator_id=None, amount=tot, currency="INR", provider="razorpay", status="paid", test_mode=True); db.add(o); db.flush()
    db.add(PB.ServiceQuote(user_id=b.id, book_version=1, lines=[*lines, extra], subtotal=tot, total=tot, expires_at=M.now_ms() + 9999, order_id=o.id)); db.flush()
    return o, p, b

def _mid(p, n=0): return MR.media_id(p.media[n])
def _ent(db, b, p, mid=None): return {k: True for k, v in MR._grants(db, b.id, mid or _mid(p)).items() if MR._live(v)}
def _refunds(db, o): return db.scalars(select(RR.Refund).where(RR.Refund.order_id == o.id)).all()


def test_present_media_is_granted_and_not_refunded(db):
    o, p, b = _setup(db); PB.on_paid(db, o); PB.on_paid(db, o)
    assert _ent(db, b, p).get("clean") and _refunds(db, o) == []


def test_two_unlocks_for_one_photo_are_both_granted(db):
    o, p, b = _setup(db, (CLEAN, UHD)); PB.on_paid(db, o)
    e = _ent(db, b, p); assert e.get("clean") and e.get("uhd") and _refunds(db, o) == []


def _gone_post(db, p): p.hidden = True
def _gone_item(db, p): p.media = p.media[1:]          # item 1 becomes item 0: a DIFFERENT photo at the same position
def _gone_all(db, p): p.media = []
def _gone_wm_key(db, p): p.media = [{k: v for k, v in p.media[0].items() if k != "wm"}, p.media[1]]
def _gone_wm_file(db, p): os.remove(os.path.join(MEDIA_DIR, p.media[0]["wm"].split("/")[-1]))
def _gone_row(db, p): db.delete(db.get(M.MediaFile, p.media[0]["url"].split("/")[-1].split(".")[0]))
def _downloads_off(db, p): db.merge(M.KV(ns="mediadl", key=p.id, value={"downloads": False}))

@pytest.mark.parametrize("gone", [_gone_post, _gone_item, _gone_all, _gone_wm_key, _gone_wm_file, _gone_row, _downloads_off])
def test_gone_media_refunds_that_line_once_and_never_grants(db, gone):
    o, p, b = _setup(db); keep = list(p.media); mid = _mid(p); gone(db, p); db.flush()
    PB.on_paid(db, o); PB.on_paid(db, o)
    r = _refunds(db, o)
    assert [x.amount for x in r] == [600] and r[0].status == "requested" and not _ent(db, b, p, mid)   # this line only, not the ₹10 pack
    p.hidden = False; p.media = keep; db.merge(M.KV(ns="mediadl", key=p.id, value={"downloads": True})); db.flush()
    PB.on_paid(db, o)                                                                               # back again: still no double benefit
    assert len(_refunds(db, o)) == 1 and not _ent(db, b, p, mid)


def test_one_missing_line_does_not_cancel_the_other(db):
    o, p, b = _setup(db, (CLEAN, UHD)); _gone_wm_key(db, p); db.flush(); PB.on_paid(db, o)
    e = _ent(db, b, p); assert e.get("uhd") and not e.get("clean") and [x.amount for x in _refunds(db, o)] == [600]


def test_replay_after_delivery_and_later_deletion_does_not_refund(db):
    o, p, b = _setup(db); PB.on_paid(db, o); p.hidden = True; db.flush(); PB.on_paid(db, o)
    assert _refunds(db, o) == []


def test_rendering_between_quote_and_payment_still_delivers(db):
    o, p, b = _setup(db); m = dict(p.media[0]); m["orig"] = m["url"]; m["url"] = _file(db, "usr_riya")
    p.media = [m, p.media[1]]; db.flush(); PB.on_paid(db, o)
    assert _ent(db, b, p).get("clean") and _refunds(db, o) == []


# ---- the unlock follows the file ----
def test_removing_an_earlier_photo_does_not_move_the_unlock(db):
    o, p, b = _setup(db); PB.on_paid(db, o); other = _mid(p, 1); p.media = p.media[1:]; db.flush()
    assert not MR.has(db, b, p, 0, "clean") and not _ent(db, b, p, other)          # the second photo was never bought
def test_reordering_keeps_the_bought_photo_unlocked(db):
    o, p, b = _setup(db); PB.on_paid(db, o); p.media = [p.media[1], p.media[0]]; db.flush()
    assert MR.has(db, b, p, 1, "clean") and not MR.has(db, b, p, 0, "clean")
@pytest.mark.parametrize("v", [{"clean": True, "orders": ["o"]}, {"v": 2}, {"v": 1, "grants": {"clean": {"o": []}}}, []])
def test_old_or_broken_rows_grant_nothing(db, v):
    o, p, b = _setup(db)
    for k in (f"{b.id}:{p.id}:0", f"{b.id}:{_mid(p)}"): db.merge(M.KV(ns="mediaent", key=k, value=v))
    db.flush(); assert not MR.has(db, b, p, 0, "clean")


# ---- refunds and disputes ----
def _refund(db, o, amount, line=None):
    from app.routes_recon import finalize
    r = RR.Refund(order_id=o.id, amount=amount, reason="staff", requested_by="t"); db.add(r); db.flush()
    if line: db.add(M.KV(ns="refundline", key=r.id, value={"line": line}))
    return r, lambda st="processed": finalize(db, r, st, "x", "t")
def _line(p, sku): return f"{sku} {p.id}:0"
def _disp(o, st="open", i="d1"): return {"id": i, "orderId": o.id, "status": st}

def test_refund_takes_back_only_its_line_and_only_when_processed(db):
    o, p, b = _setup(db, (CLEAN, UHD)); PB.on_paid(db, o); r, done = _refund(db, o, 600, _line(p, CLEAN))
    assert _ent(db, b, p) == {"clean": True, "uhd": True}                            # only requested
    done(); assert _ent(db, b, p) == {"uhd": True}
def test_failed_refund_takes_nothing_back(db):
    o, p, b = _setup(db); PB.on_paid(db, o); _refund(db, o, 600, _line(p, CLEAN))[1]("failed"); assert _ent(db, b, p) == {"clean": True}
def test_unnamed_part_refund_takes_nothing_back(db):
    o, p, b = _setup(db); PB.on_paid(db, o); _refund(db, o, 600)[1](); assert _ent(db, b, p) == {"clean": True}   # same amount, but not a guess
def test_full_refund_takes_everything_back(db):
    o, p, b = _setup(db, (CLEAN, UHD)); PB.on_paid(db, o); _refund(db, o, o.amount)[1](); assert _ent(db, b, p) == {}
def test_refunding_one_order_leaves_another_orders_unlock(db):
    o, p, b = _setup(db); PB.on_paid(db, o); MR.grant(db, b.id, _mid(p), f"{p.id}:0", "clean", "other_order")
    _refund(db, o, o.amount)[1](); assert _ent(db, b, p) == {"clean": True}
def test_webhook_replay_after_refund_does_not_restore(db):
    o, p, b = _setup(db); PB.on_paid(db, o); _refund(db, o, o.amount)[1](); PB.on_paid(db, o); assert _ent(db, b, p) == {}
def test_dispute_pauses_won_restores(db):
    o, p, b = _setup(db); PB.on_paid(db, o); PB.on_dispute(db, _disp(o)); assert _ent(db, b, p) == {}
    PB.on_dispute(db, _disp(o, "won")); assert _ent(db, b, p) == {"clean": True}
def test_dispute_lost_stays_revoked(db):
    o, p, b = _setup(db); PB.on_paid(db, o); PB.on_dispute(db, _disp(o)); PB.on_dispute(db, _disp(o, "lost")); assert _ent(db, b, p) == {}
def test_lost_dispute_with_named_line_returns_the_other(db):
    o, p, b = _setup(db, (CLEAN, UHD)); PB.on_paid(db, o); PB.on_dispute(db, _disp(o)); PB.on_dispute(db, _disp(o, "lost"), [_line(p, CLEAN)])
    assert _ent(db, b, p) == {"uhd": True}
def test_winning_a_dispute_does_not_undo_a_refund_or_another_dispute(db):
    o, p, b = _setup(db); PB.on_paid(db, o); PB.on_dispute(db, _disp(o)); PB.on_dispute(db, _disp(o, i="d2"))
    PB.on_dispute(db, _disp(o, "won")); assert _ent(db, b, p) == {}
    PB.on_dispute(db, _disp(o, "won", "d2")); assert _ent(db, b, p) == {"clean": True}
    PB.on_dispute(db, _disp(o)); _refund(db, o, o.amount)[1](); PB.on_dispute(db, _disp(o, "won")); assert _ent(db, b, p) == {}
def _blockers(db, b, p, o, kind="clean"): return MR._grants(db, b.id, _mid(p))[kind][o.id]
def test_part_dispute_lost_stays_under_review_until_lines_are_named(db):
    o, p, b = _setup(db, (CLEAN, UHD)); PB.on_paid(db, o); d = {**_disp(o, "lost"), "amount": 600}; PB.on_dispute(db, _disp(o)); PB.on_dispute(db, d)
    assert _blockers(db, b, p, o) == ["dispute:d1"] and MR.under_review(db, b, p, 0, "clean") and len(PB.paused_lines(db, d)) == 2
    PB.on_dispute(db, d, [_line(p, CLEAN)])
    assert _blockers(db, b, p, o) == ["chargeback:d1"] and _ent(db, b, p) == {"uhd": True} and PB.paused_lines(db, d) == []
    assert not MR.under_review(db, b, p, 0, "clean")                                  # decided: no longer "under review"
def test_full_dispute_lost_is_final_not_under_review(db):
    o, p, b = _setup(db); PB.on_paid(db, o); PB.on_dispute(db, _disp(o)); PB.on_dispute(db, {**_disp(o, "lost"), "amount": o.amount})
    assert _blockers(db, b, p, o) == ["chargeback:d1"] and not MR.under_review(db, b, p, 0, "clean")
def test_refund_is_not_called_under_review(db):
    o, p, b = _setup(db); PB.on_paid(db, o); PB.on_dispute(db, _disp(o)); _refund(db, o, o.amount)[1](); assert not MR.under_review(db, b, p, 0, "clean")
def test_finance_queue_shows_the_pause_and_its_age_first(client, admin, db):
    from app import disputes as D
    o, p, b = _setup(db); PB.on_paid(db, o); d = D.open_dispute(db, "razorpay", "dq" + o.id, o.id, 600, "x", "t")
    d = D.resolve(db, dict(d), "lost", "t"); d["history"][-1]["at"] -= 5 * 3_600_000; D._save(db, d); db.commit()
    r = client.get("/admin/money/disputes", headers=admin).json()[0]
    assert r["id"] == d["id"] and r["needsLines"] and r["pausedLines"] == [_line(p, CLEAN)] and r["pausedHours"] == 5
def test_buyer_is_told_under_review(db):
    from app import disputes as D
    o, p, b = _setup(db); PB.on_paid(db, o); D.open_dispute(db, "razorpay", "dn" + o.id, o.id, 600, "x", "t")
    n = db.scalars(select(M.Notice).where(M.Notice.user_id == b.id).order_by(M.Notice.at.desc())).first()
    assert n.title == "Payment under review" and "not refused" in n.body
def test_part_refund_endpoint_asks_which_line(client, admin, db):
    o, p, b = _setup(db); db.commit()
    r = client.post("/admin/money/refunds", headers=admin, json={"orderId": o.id, "amount": 600, "reason": "x"})
    assert r.status_code == 400 and r.json()["detail"]["lines"] == [_line(p, CLEAN), "other"]
    assert client.post("/admin/money/refunds", headers=admin, json={"orderId": o.id, "amount": 600, "reason": "x", "line": "nope"}).status_code == 400

def test_screen_can_list_the_lines_to_choose(client, admin, riya, db):
    o, p, b = _setup(db, (CLEAN, UHD)); db.commit()
    assert [x["line"] for x in client.get(f"/admin/money/orders/{o.id}/media-lines", headers=admin).json()] == [_line(p, CLEAN), _line(p, UHD)]
    assert client.get(f"/admin/money/orders/{o.id}/media-lines", headers=riya).status_code == 403


# ---- evidence asked for by vibeloop1 (29 Nov) ----
@pytest.mark.parametrize("method,path", [("get", "/admin/money/orders/x/media-lines"), ("get", "/admin/money/disputes"), ("post", "/admin/money/disputes/x/lines")])
def test_non_finance_staff_and_members_are_refused(client, admin, riya, method, path):
    from tests.test_admin_roles import as_role
    kw = {"json": {"lines": []}} if method == "post" else {}
    try:
        h = as_role(client, "moderator")
        assert client.get("/admin/overview", headers=h).status_code == 200                 # really staff, so the 403 is about finance
        assert getattr(client, method)(path, headers=h, **kw).status_code == 403
    finally:
        s = SessionLocal(); s.get(M.User, "u5").role = "fan"; s.commit(); s.close()
    assert getattr(client, method)(path, headers=riya, **kw).status_code == 403
    assert getattr(client, method)(path, **kw).status_code == 401
    assert getattr(client, method)(path, headers=admin, **kw).status_code in (200, 404, 409)  # finance gets past the guard


def test_order_without_unlocks_still_takes_a_part_refund_with_no_line(client, admin, db):
    b = db.scalar(select(M.User).where(M.User.email == "admin@vibeloop.app"))
    o = M.Order(user_id=b.id, kind="service", ref_id="plain", creator_id=None, amount=2000, currency="INR", provider="razorpay", status="paid", test_mode=True); db.add(o); db.flush()
    db.add(PB.ServiceQuote(user_id=b.id, book_version=1, lines=[{"code": "credit_packs.mini_package", "name": "Mini", "amount": 2000, "qty": 1}], subtotal=2000, total=2000, expires_at=1, order_id=o.id)); db.commit()
    assert client.get(f"/admin/money/orders/{o.id}/media-lines", headers=admin).json() == []
    r = client.post("/admin/money/refunds", headers=admin, json={"orderId": o.id, "amount": 500, "reason": "x"})
    assert r.status_code == 200 and r.json()["remaining"] == 1500
