"""Lists that asked the database once per person or post (vibeloop2, 26 Dec: on 30,000 people the first feed asked 3,110 questions and took 6.2 s,
the time box 2,020). The answers are the same as one by one, and more people cost no more questions."""
import threading
from sqlalchemy import event, func, select
from app import models as M, pulse_score as PS, trust_score as TS
from app.cache import cache
from app.db import SessionLocal, engine
from app.glow_visible import Viewer
from app.removed_content import NS

DAY = 86_400_000


class Asked:
    def __enter__(self): self.n, self.me = 0, threading.get_ident(); event.listen(engine, "before_cursor_execute", self._one); return self
    def __exit__(self, *a): event.remove(engine, "before_cursor_execute", self._one)
    def _one(self, *a): self.n += threading.get_ident() == self.me      # not what a background thread asks


def _people(db, n: int, tag: str) -> list[str]:
    now, ids = M.now_ms(), []
    for i in range(n):
        u = M.User(id=f"usr_{tag}{i}", handle=f"{tag}{i}", email=f"{tag}{i}@example.com", password_hash="x", name=f"{tag} {i}", created_at=now - i * 40 * DAY, phone_verified=i % 2 == 0, email_verified=i % 3 == 0,
                   suspended=i % 7 == 6, settings={"restrictedUntil": now + DAY} if i % 5 == 4 else {}, profile={"social_private": i % 4 == 3})
        db.add(u); ids.append(u.id); db.flush()
        ps = [M.Post(author_id=u.id, kind="text", text="x", audience="public", hidden=k < i % 4) for k in range(5)]
        db.add_all(ps); db.flush()
        if i % 4 == 3: db.add(M.KV(ns="post_deleted", key=ps[0].id, value={"at": now}))
        if i % 6 == 5: db.add(M.KV(ns=NS, key=u.id, value={"items": [{"id": "a", "at": now}, {"id": "b", "at": now - 400 * DAY}]}))
        for _ in range(i % 3): db.add(M.Report(reporter_id="usr_riya", target=ps[4].id, reason="spam"))
    db.commit(); return ids


def _alone(db, u) -> tuple[int, int]:
    """The strikes and the open reports, counted the plain way for one person."""
    now = M.now_ms(); hid = list(db.scalars(select(M.Post.id).where(M.Post.author_id == u.id, M.Post.hidden.is_(True))))
    own = sum(1 for p in hid if db.get(M.KV, ("post_deleted", p))); r = db.get(M.KV, (NS, u.id))
    staff = sum(1 for x in (r.value["items"] if r else []) if x["at"] > now - 180 * DAY)
    mine = list(db.scalars(select(M.Post.id).where(M.Post.author_id == u.id)))
    return max(staff, len(hid) - own), db.scalar(select(func.count()).select_from(M.Report).where(M.Report.target.in_(mine), M.Report.status == "open"))


def test_the_scores_of_many_people_are_the_same_as_one_by_one(client):
    with SessionLocal() as db:
        ids = _people(db, 14, "sc"); cfg = PS.config(db); us = [db.get(M.User, i) for i in ids]
        many, risk = TS.scores(db, us), PS.horizons(db, us, cfg)
        for u in us:
            strikes, reports = _alone(db, u); limited = u.suspended or (u.settings or {}).get("restrictedUntil")
            assert many[u.id]["parts"]["standing"] == (0 if limited else max(0, 30 - 10 * strikes)), u.id
            assert many[u.id] == TS.score(db, u) and risk[u.id] == PS.horizon(db, u, cfg) and risk[u.id]["parts"]["openReports30d"] == reports
        assert len({m["parts"]["standing"] for m in many.values()}) > 2      # the people really differ


def test_more_authors_cost_no_more_questions(client, monkeypatch):
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "trustHorizon", True)
    with SessionLocal() as db:
        ids = _people(db, 30, "mq"); cfg = PS.config(db); n = []
        for part in (ids[:3], ids[3:]):
            cache.delete(*[f"pulse:held:{i}" for i in part])
            with Asked() as a: held = PS._held_authors(db, set(part), cfg, None)
            n.append(a.n); assert held == {i for i in part if PS.horizon(db, db.get(M.User, i), cfg)["holdsPosts"]}
        assert n[1] <= n[0], n
        with Asked() as a: again = PS._held_authors(db, set(ids[3:]), cfg, None)
        assert again == held and a.n <= n[1] - 4      # kept for ten minutes, as before


def test_a_list_of_posts_is_checked_together_with_the_same_answer(client):
    with SessionLocal() as db:
        ids = _people(db, 16, "pk"); me = db.get(M.User, "usr_riya")
        db.add_all([M.Edge(user_id=me.id, kind="block", target=ids[1]), M.Edge(user_id=ids[2], kind="block", target=me.id), M.Edge(user_id=me.id, kind="follow", target=ids[3])]); db.commit()
        posts = list(db.scalars(select(M.Post).where(M.Post.author_id.in_(ids)).order_by(M.Post.id)))
        one = Viewer(db, me); plain = [p.id for p in posts if one.suggest(p)]
        assert [p.id for p in Viewer(db, me).picks(iter([*posts, None]))] == plain
        by = {p.author_id for p in posts if p.id in plain}; assert not by & {ids[1], ids[2], ids[6], ids[7]} and {ids[0], ids[3]} <= by
        n = []
        for part in (ids[8:10], ids[8:]):
            ps = [p for p in posts if p.author_id in part]; db.info.pop("vl_pending_known", None); V = Viewer(db, me)
            with Asked() as a: V.picks(ps)
            n.append(a.n)
        assert n[1] <= n[0] + 1, n


def test_the_reviews_with_a_report_are_found(client):
    from app.shop_reviews_desk import _reported
    with SessionLocal() as db:
        rs = [M.Review(type="product", target_id=f"p{i}", author_id="usr_riya", rating=4, text="ok") for i in range(3)]
        db.add_all(rs); db.flush()
        db.add_all([M.Report(reporter_id="usr_riya", target=f"review:{rs[0].id}", reason="x"), M.Report(reporter_id="usr_riya", target=f"review:{rs[1].id}", reason="x", status="closed"),
                    M.Report(reporter_id="usr_riya", target=rs[2].id, reason="x")]); db.flush()
        assert set(db.scalars(select(M.Review.id).where(M.Review.id.in_([r.id for r in rs]), _reported()))) == {rs[0].id}; db.rollback()


def _remembering(db):
    db.info["kv_once"], db.info["facts"] = {}, {}; return db      # as on a page that only reads


def test_the_raji_plans_of_many_people_are_the_same_as_one_by_one(client, monkeypatch):
    from app import rji_plans as RP, routes_subs
    monkeypatch.setattr(routes_subs, "plan_features", lambda db, pid: ["rji:plus"])      # a LoopVib plan that carries RAJI Plus
    now = M.now_ms()
    with SessionLocal() as db:
        ids = _people(db, 24, "tr")
        for i, uid in enumerate(ids):
            if i % 3 == 0: db.add(M.KV(ns="rji", key=f"admin:{uid}", value={"tier": "business", "until": now + DAY if i % 2 else now - DAY}))
            if i % 4 == 0: db.add_all([RP.RjiSub(user_id=uid, tier=t, status=st, starts_at=now - DAY, ends_at=now + d * DAY) for t, st, d in (("pro", "cancelled", 2), ("plus", "active", 9), ("business", "ended", 9), ("enterprise", "active", -1))])
            if i % 5 == 0: db.add(M.Subscription(user_id=uid, plan_id="plan_none", status="active", order_id=f"ord_{uid}", renews_at=now + 9 * DAY, at=now))
        db.commit()
    with SessionLocal() as db: plain = {i: RP.tier_of(db, db.get(M.User, i)) for i in ids}
    assert {"free", "plus", "pro", "business"} <= set(plain.values())
    n = []
    for part in (ids[:4], ids):
        with SessionLocal() as db:
            _remembering(db); RP.tier_of(db, db.get(M.User, "usr_riya"))      # the settings every line shares
            with Asked() as a: got = RP.tiers_of(db, [*part, "usr_nobody"])
            n.append(a.n); assert got == {i: plain[i] for i in part}
    assert n[1] <= n[0] + 1, n


def test_a_list_of_businesses_is_the_same_as_one_by_one(client):
    from app import models_ads as A
    from app.enterprise_models import EntCompany
    from app.routes_account_mode import NS as MODE
    from app.routes_advertisers import adv_json, advs_json
    with SessionLocal() as db:
        ids = _people(db, 12, "bz"); advs = [A.Advertiser(owner_id=o, business_name=o, email="b@example.com", category="shop") for o in ids]; db.add_all(advs); db.flush()
        for i, a in enumerate(advs):
            for k in range(i % 3): db.add(A.AdWalletEntry(advertiser_id=a.id, kind="topup", amount=500 + k, idem=f"{a.id}:{k}"))
            if i % 4 == 0: db.add(EntCompany(id=a.id))
            if i % 3 == 0: db.add_all([M.KV(ns=MODE, key=a.owner_id, value={"mode": "professional"}), M.KV(ns="adv_kind", key=a.id, value={"kind": "agency"})])
        db.commit(); keys = [a.id for a in advs]
    with SessionLocal() as db: plain = [adv_json(db.get(A.Advertiser, k), db) for k in keys]
    assert {p["wallet"] for p in plain} == {0, 500, 1001} and {p["needsBrand"] for p in plain} == {True, False} and {p["advertiserType"] for p in plain} == {"professional", "normal"}
    n = []
    for part in (keys[:3], keys):
        with SessionLocal() as db:
            _remembering(db); rows = [db.get(A.Advertiser, k) for k in part]
            with Asked() as a: got = advs_json(rows, db)
            n.append(a.n); assert got == plain[:len(part)]
    assert n[1] <= n[0], n


def test_a_page_of_products_knows_what_is_mine(client):
    from app import paid_files as PF, routes_store as RS
    with SessionLocal() as db:
        me = db.get(M.User, "usr_riya"); ps = [M.Product(creator_id="usr_riya" if i == 0 else "u1", title=f"p{i}", price=100) for i in range(8)]; db.add_all(ps); db.flush()
        paid = lambda p, st: M.Order(id=f"ord_{p.id}", user_id=me.id, kind="product", ref_id=p.id, status=st, amount=100, provider="mock")
        db.add_all([M.StoreClaim(user_id=me.id, product_id=ps[1].id, creator_id="u1"), paid(ps[2], "paid"), paid(ps[3], "created"), paid(ps[4], "paid"), M.StoreClaim(user_id=me.id, product_id=ps[5].id, creator_id="u1"), M.StoreClaim(user_id="u1", product_id=ps[6].id, creator_id="u1")])
        db.add_all([PF.ProductRevocation(product_id=ps[i].id, user_id=me.id, by="x", reason="r") for i in (0, 4, 5)]); db.flush()
        have = RS.owned(db, me, ps); assert have == {p.id for p in ps if RS.owns(db, me, p)} == {ps[0].id, ps[1].id, ps[2].id}
        with Asked() as a: RS.owned(db, me, ps)
        assert a.n == 3; db.rollback()


def test_how_suspicious_many_accounts_look(client):
    from app import routes_trust as RT
    with SessionLocal() as db:
        ids = _people(db, 9, "sp"); people = [db.get(M.User, i) for i in ids]
        db.add_all([M.SpamFlag(user_id=i, kind="mass", detail="d", status=s) for i, s in ((ids[1], "open"), (ids[1], "open"), (ids[2], "cleared"), (ids[3], "counting"))])
        db.add_all([M.Report(reporter_id="u1", target=ids[k], reason="spam") for k in (1, 4, 4)]); db.flush()
        with Asked() as a: got = RT.suspicions(db, people)
        assert a.n == 3 and got == {u.id: RT.suspicion(db, u) for u in people}
        assert "2 spam flag(s)" in got[ids[1]][1] and "1 report(s)" in got[ids[1]][1] and "2 report(s)" in got[ids[4]][1]
        assert not any("flag" in w for k in (2, 3) for w in got[ids[k]][1]); db.rollback()


def test_a_list_of_recipes_asks_no_more_for_more_lines(client):
    from app.addons import routes_addons_b4 as B4
    from app.leaving import Away, pre
    with SessionLocal() as db:
        ids = _people(db, 6, "rc"); me = db.get(M.User, "usr_riya")
        rs = [B4.B4Recipe(user_id=i, title="r", ingredients=["a"], steps=["b"], minutes=5, servings=2) for i in ids]; db.add_all(rs); db.flush()
        db.add_all([B4.B4RecipeSave(recipe_id=rs[0].id, user_id=me.id), B4.B4RecipeSave(recipe_id=rs[0].id, user_id="u1"), B4.B4RecipeSave(recipe_id=rs[1].id, user_id="u1")]); db.commit()
        n = []
        for part in (rs[:2], rs):
            db.expunge_all(); me = db.get(M.User, "usr_riya"); away = Away(db, me)
            with Asked() as a:
                rows = pre(away, part, people=True); known = B4.recipe_counts(db, rows, me); got = [B4.recipe_json(db, r, me, known=known) for r in rows]
            n.append(a.n); assert got == [B4.recipe_json(db, r, me) for r in part]
        assert n[1] <= n[0], n      # six recipes ask no more than two; the first look may also read the settings anew
        assert [(g["saves"], g["saved"], g["user"]["id"]) for g in got[:3]] == [(2, True, ids[0]), (1, False, ids[1]), (0, False, ids[2])]
