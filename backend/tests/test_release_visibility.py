"""Row 1664: a release is public or it isn't made. What "public" is today: the title in search, not the drafts."""
import importlib.util, pathlib
import pytest
from sqlalchemy import select
from app import models as M
from app.db import SessionLocal
from tests.conftest import login

RIGHTS = {"rights": True, "music": True, "consent": True}


def tok(client, h, vis): return client.post("/approvals", headers=h, json={"action": "publish", "payload": f"l1:{vis}"}).json()["token"]


@pytest.fixture
def l1(client, riya):
    """l1 as it was, whatever a case did to it"""
    with SessionLocal() as db:
        was = db.get(M.Loop, "l1").status; ids = set(db.scalars(select(M.Publish.id)).all())
    yield
    with SessionLocal() as db:
        db.get(M.Loop, "l1").status = was
        for p in db.scalars(select(M.Publish)).all():
            if p.id not in ids: db.delete(p)
        db.commit()


@pytest.mark.parametrize("vis", ["unlisted", "supporters", "Public", " public", "public ", "", "private"])
def test_another_word_is_refused_and_nothing_happens(client, riya, l1, vis):
    t = tok(client, riya, vis)
    with SessionLocal() as db: before = db.get(M.Loop, "l1").status, len(db.scalars(select(M.Publish)).all())
    r = client.post("/loops/l1/publish", headers=riya, json={"visibility": vis, "approvalToken": t, "rights": RIGHTS})
    assert r.status_code == 422 and "only be released as public" in r.json()["detail"]
    with SessionLocal() as db: assert (db.get(M.Loop, "l1").status, len(db.scalars(select(M.Publish)).all())) == before


def test_the_refusal_does_not_use_up_the_approval(client, riya, l1):
    t = tok(client, riya, "public"); go = lambda v: client.post("/loops/l1/publish", headers=riya, json={"visibility": v, "approvalToken": t, "rights": RIGHTS}).status_code
    assert go("unlisted") == 422
    assert go("public") == 200


def test_somebody_elses_loop_is_still_not_found(client, admin, l1):
    r = client.post("/loops/l1/publish", headers=admin, json={"visibility": "unlisted", "approvalToken": "x", "rights": RIGHTS})
    assert r.status_code in (403, 404)


def test_what_public_is(client, riya, l1):
    assert client.post("/loops/l1/publish", headers=riya, json={"visibility": "public", "approvalToken": tok(client, riya, "public"), "rights": RIGHTS}).status_code == 200
    with SessionLocal() as db: lp = db.get(M.Loop, "l1"); title = lp.title; inside = {m["id"] for m in lp.members}
    h = login(client, "fan1@demo.vibeloop.app"); me = client.get("/me", headers=h).json()["id"]
    hit = [x for x in client.get("/search/v2", headers=h, params={"q": title, "type": "loops"}).json()["loops"] if x["id"] == "l1"]
    assert len(hit) == 1 and set(hit[0]) == {"id", "title", "template", "ownerId"}
    assert client.get("/loops/l1", headers=h).status_code == (200 if me in inside else 404)


def test_older_releases_are_counted_and_not_changed(client, riya, l1):
    spec = importlib.util.spec_from_file_location("crv", pathlib.Path(__file__).parents[1] / "scripts" / "count_release_visibility.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    n = lambda c, v: sum(r["releases"] for r in c if r["visibility"] == v)
    with SessionLocal() as db:
        a = m.counts(db)
        for i, v in enumerate(("unlisted", "supporters", "Riya's secret")): db.add(M.Publish(loop_id="l1", visibility=v, approver="@x", token_id=f"crv_{i}"))
        db.commit(); b = m.counts(db)
        assert [n(b, v) - n(a, v) for v in ("public", "unlisted", "supporters", "other")] == [0, 1, 1, 1]
        assert "secret" not in str(b)
        assert sorted(db.scalars(select(M.Publish.visibility).where(M.Publish.token_id.like("crv_%"))).all()) == sorted(["unlisted", "supporters", "Riya's secret"])
