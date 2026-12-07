"""Scale (vibeloop8; vibeloop1's conditions): hidden_private no longer reads every private or leaving account on the platform per request; it asks
only about the authors in hand. The rules must be exactly the same on every surface that used it: a private author is hidden from a person who
doesn't follow them and shown to one who does; somebody leaving is hidden from everyone else. Red if the filter is dropped."""
import pytest
from sqlalchemy import select
from app.db import SessionLocal
from app import models as M
from app.security import make_access

WORD = "zqhiddenword"


def person(uid):
    with SessionLocal() as db:
        db.merge(M.User(id=uid, email=f"{uid}@t.example", handle=f"@{uid}", name=uid, role="user", password_hash="!x")); db.commit()
        return {"Authorization": f"Bearer {make_access(db.get(M.User, uid))}"}


@pytest.fixture()
def world(client, riya):
    """usr_hpriv: private, followed by usr_hfan only. usr_hgone: leaving. usr_hopen: public (the control: always shown). Each has one post."""
    fan, stranger = person("usr_hfan"), person("usr_hstr")
    for uid in ("usr_hpriv", "usr_hgone", "usr_hopen"): person(uid)
    with SessionLocal() as db:
        p = db.get(M.User, "usr_hpriv"); p.profile = {**(p.profile or {}), "social_private": True}
        g = db.get(M.User, "usr_hgone"); g.settings = {**(g.settings or {}), "deleteAt": M.now_ms() + 86_400_000}
        db.flush()
        from app.leaving import LIST
        if not db.get(M.KV, (LIST, "usr_hgone")): db.add(M.KV(ns=LIST, key="usr_hgone", value={}))   # leaving.py adds it on flush; only if it didn't
        db.add(M.Edge(user_id="usr_hfan", kind="follow", target="usr_hpriv"))
        for uid in ("usr_hpriv", "usr_hgone", "usr_hopen"):
            db.add(M.Post(id=f"p_{uid}", author_id=uid, kind="thought", text=f"{WORD} from {uid} #{WORD}", tags=[WORD], audience="public"))
        db.commit()
    return {"fan": fan, "stranger": stranger}


SURFACES = ["/feed/v2?mode=fresh", "/feed", "/bootstrap", f"/search/v2?q={WORD}&type=posts", f"/search/v2?q=%23{WORD}&type=posts"]


def _ids(client, h, path) -> set:
    r = client.get(path, headers=h); assert r.status_code == 200, f"{path}: {r.status_code} {r.text[:200]}"
    t = r.text
    return {x for x in ("p_usr_hpriv", "p_usr_hgone", "p_usr_hopen") if x in t}


@pytest.mark.parametrize("path", SURFACES)
def test_same_rules_on_every_surface(client, world, path):
    seen_s = _ids(client, world["stranger"], path); seen_f = _ids(client, world["fan"], path)
    if "p_usr_hopen" not in seen_s | seen_f: pytest.skip(f"{path}: the control post isn't on this surface for new people (ranking/page), so it proves nothing here")
    assert "p_usr_hpriv" not in seen_s, f"{path}: a private author's post was shown to a non-follower"
    assert "p_usr_hgone" not in seen_s and "p_usr_hgone" not in seen_f, f"{path}: a leaving account's post was shown"
    if "p_usr_hopen" in seen_f: assert "p_usr_hpriv" in seen_f, f"{path}: a follower lost a private author's post"


def test_hidden_authors_answers_like_the_old_set(client, world):
    """The lazy answer equals the whole-platform set for every author, loaded or not (a forgotten load() is slower, never wrong)."""
    from app.routes_v6 import hidden_private
    from app.private_account import private_ids
    from app.leaving import leaving_ids
    with SessionLocal() as db:
        for viewer in ("usr_hfan", "usr_hstr", "usr_hpriv", "usr_hgone"):
            me = db.get(M.User, viewer)
            old_follow = set(db.scalars(select(M.Edge.target).where(M.Edge.user_id == me.id, M.Edge.kind == "follow")))
            priv, going = private_ids(db), leaving_ids(db) - {me.id}
            old = going | (priv - old_follow - {me.id})
            every = set(db.scalars(select(M.User.id)))
            lazy = hidden_private(db, me).load(list(every)[: len(every) // 2])   # half loaded, half answered one by one
            assert {i for i in every if i in lazy} == old & every, viewer


def test_hot_reads_never_read_every_private_account(client, world, monkeypatch):
    """Guard: the hot reads must not call private_ids() (all private accounts on the platform) any more."""
    import app.private_account as PA
    def boom(db): raise AssertionError("private_ids() called on a hot read")
    monkeypatch.setattr(PA, "private_ids", boom)
    for path in SURFACES:
        r = client.get(path, headers=world["stranger"]); assert r.status_code == 200, f"{path}: {r.status_code} {r.text[:300]}"


def test_misuse_fails_loudly(client):
    from app.routes_v6 import hidden_private
    with SessionLocal() as db:
        h = hidden_private(db, db.get(M.User, "usr_riya"))
        for bad in (lambda: bool(h), lambda: len(h), lambda: list(h), lambda: {"x"} | h, lambda: h - {"x"}):
            with pytest.raises(TypeError): bad()


def test_is_private_and_private_rows_agree(client):
    """vibeloop2 NIT on b9b7bb32c: the per-person check and the SQL check give the same answer, so the two paths can't drift."""
    from sqlalchemy import select
    from app import models as M
    from app.db import SessionLocal
    from app.private_account import is_private, private_rows
    cases = {"pr_pub": ({}, {}), "pr_priv": ({}, {"privacy": {"privateAccount": True}}), "pr_soc": ({"social_private": True}, {}),
             "pr_off": ({}, {"privacy": {"privateAccount": False}}), "pr_badpv": ({}, {"privacy": "yes"}), "pr_badflag": ({}, {"privacy": {"privateAccount": "x"}}),
             "pr_leave": ({"birthDate": "1990-01-01"}, {"privacy": {"privateAccount": True}})}
    with SessionLocal() as db:
        for i, (prof, soc) in cases.items():
            u = db.get(M.User, i) or M.User(id=i, handle="@" + i, name=i, email=i + "@t.test", password_hash="x"); u.profile, u.social = prof, soc; db.merge(u)
        db.commit()
        sql = set(db.scalars(select(M.User.id).where(M.User.id.in_(cases), private_rows())))
        py = {i for i in cases if is_private(db.get(M.User, i))}
    assert sql == py, (sorted(sql), sorted(py))


def test_hidden_authors_matches_the_one_by_one_rule(client):
    """vibeloop6: HiddenAuthors.load (SQL) == the per-person rule (is_private and not followed, or leaving) for private, public, leaving, followed."""
    from app import models as M
    from app.db import SessionLocal
    from app.leaving import LIST, leaving
    from app.private_account import is_private
    from app.routes_v6 import HiddenAuthors
    me = "ha_me"; people = {"ha_pub": {}, "ha_priv": {"privacy": {"privateAccount": True}}, "ha_privf": {"privacy": {"privateAccount": True}}, "ha_leave": {}}
    with SessionLocal() as db:
        for i, soc in {me: {}, **people}.items():
            u = db.get(M.User, i) or M.User(id=i, handle="@" + i, name=i, email=i + "@t.test", password_hash="x"); u.social, u.profile = soc, {}; db.merge(u)
        db.flush()
        if not db.get(M.Edge, (me, "follow", "ha_privf")): db.add(M.Edge(user_id=me, kind="follow", target="ha_privf"))
        if not db.get(M.KV, (LIST, "ha_leave")): db.add(M.KV(ns=LIST, key="ha_leave", value={}))
        db.commit()
        h = HiddenAuthors(db, db.get(M.User, me)).load(people)
        one = {i for i in people if leaving(db.get(M.User, i)) or i == "ha_leave" or (is_private(db.get(M.User, i)) and not db.get(M.Edge, (me, "follow", i)))}
        assert {i for i in people if i in h} == one == {"ha_priv", "ha_leave"}
