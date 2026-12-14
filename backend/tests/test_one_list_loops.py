"""ONE LIST rows 1599–1616 and 1631 (Loops): behaviour the code has, now named in tests (vibeloop2, 1 Dec)."""
from types import SimpleNamespace as NS
from app import score as S
from app import models as M
from app.db import SessionLocal


def L(**k): return NS(opened_at=0, window_hours=24, **k)
def R(at=0, kind="share", text="loved the hook", version="A"): return NS(at=at, kind=kind, text=text, version=version)


def test_row1601_reactions_after_the_window_dont_count():
    rs = [R(at=1000), R(at=2000), R(at=24 * 3600_000 + 1)]
    assert len(S.counted(L(), rs)) == 2


def test_row1611_one_or_two_letters_dont_count():
    assert S.low_effort("ok") and S.low_effort("k") and not S.low_effort("") and not S.low_effort("good")
    rs = [R(text="ok"), R(text="k"), R(text="this works")]
    assert [r.text for r in S.counted(L(), rs)] == ["this works"]


def test_row1616_longer_words_weigh_more():
    assert S.quality("good, but the end drags on a bit") > S.quality("good one") > 0
    long_share = [R(kind="share", text="x" * 100), R(kind="skip", text="meh."), R(kind="skip", text="nah.")]
    short_share = [R(kind="share", text="yes."), R(kind="skip", text="x" * 100), R(kind="skip", text="y" * 100)]
    assert S.loop_score(L(), long_share) > S.loop_score(L(), short_share)     # the same kinds, the longer words count more


def _loop(client, h, lid):
    return client.post("/loops", headers=h, json={"id": lid, "title": "Score test", "template": "short", "minScore": 90, "draft": {"text": "a"}}).json()


def test_rows1599_1600_1615_patch_keeps_reason_b_version_and_notes(client, riya):
    l = _loop(client, riya, "lp_patch_t")
    out = client.patch(f"/loops/{l['id']}", headers=riya, json={"failReason": "hook too slow", "status": "archived", "note": "try a faster open", "versionB": {"text": "b"}}).json()
    with SessionLocal() as db:
        x = db.get(M.Loop, l["id"])
        assert x.fail_reason == "hook too slow" and x.status == "archived" and x.notes[0] == "try a faster open" and [d["version"] for d in x.drafts] == ["A", "B"]
        x.notes = [f"n{i}" for i in range(100)]; db.commit()
    client.patch(f"/loops/{l['id']}", headers=riya, json={"note": "newest"})
    with SessionLocal() as db: n = db.get(M.Loop, l["id"]).notes; assert n[0] == "newest" and len(n) == 100      # capped at 100


def test_row1608_a_silent_loop_sends_no_reaction_notice(client, riya):
    from tests.test_api import join
    from tests.conftest import login
    l = _loop(client, riya, "lp_silent_t"); join(l["id"], "m0"); m0 = login(client, "fan0@demo.vibeloop.app")   # a loop starts with no members
    client.patch(f"/loops/{l['id']}", headers=riya, json={"silent": True})
    assert client.post(f"/loops/{l['id']}/reactions", headers=m0, json={"version": "A", "kind": "share", "text": "nice"}).status_code == 200   # members react for themselves
    with SessionLocal() as db:
        assert not [n for n in db.query(M.Notice).filter_by(user_id="usr_riya", kind="reaction").all() if (n.params or {}).get("id") == l["id"]]


def test_rows1612_1631_publish_needs_the_loops_own_min_score_and_ai_rights(client, riya):
    def tok(p): return client.post("/approvals", headers=riya, json={"action": "publish", "payload": p}).json()["token"]
    from tests.test_api import join
    from tests.conftest import login
    l = _loop(client, riya, "lp_min_t"); join(l["id"], *[f"m{i}" for i in range(5)])
    for i, kind in enumerate(["share"] * 3 + ["skip"] * 2):              # each member reacts for themselves
        assert client.post(f"/loops/{l['id']}/reactions", headers=login(client, f"fan{i}@demo.vibeloop.app"), json={"version": "A", "kind": kind, "text": "x" * 40}).status_code == 200
    rights = {"rights": True, "music": True, "consent": True}
    r = client.post(f"/loops/{l['id']}/publish", headers=riya, json={"visibility": "public", "approvalToken": tok(f"{l['id']}:public"), "rights": rights})
    assert r.status_code == 409 and "90" in r.text                     # 60 < this loop's own 90
    with SessionLocal() as db: x = db.get(M.Loop, l["id"]); x.min_score = 50; x.drafts = [{**x.drafts[0], "synthetic": True}]; db.commit()
    r = client.post(f"/loops/{l['id']}/publish", headers=riya, json={"visibility": "public", "approvalToken": tok(f"{l['id']}:public"), "rights": rights})
    assert r.status_code == 400                                          # AI-made: the synthetic box must be ticked too
    assert client.post(f"/loops/{l['id']}/publish", headers=riya, json={"visibility": "public", "approvalToken": tok(f"{l['id']}:public"), "rights": {**rights, "synthetic": True}}).status_code == 200


def test_row1664_release_visibility_is_one_of_the_three(client, riya):
    def tok(p): return client.post("/approvals", headers=riya, json={"action": "publish", "payload": p}).json()["token"]
    rights = {"rights": True, "music": True, "consent": True}
    for v in ("everyone", "private", "", "PUBLIC"):
        assert client.post("/loops/l1/publish", headers=riya, json={"visibility": v, "approvalToken": tok(f"l1:{v}"), "rights": rights}).status_code == 422, v
    assert client.post("/loops/l1/publish", headers=riya, json={"visibility": "unlisted", "approvalToken": tok("l1:unlisted"), "rights": rights}).status_code == 422   # 0b35857c: public only
    assert client.post("/loops/l1/publish", headers=riya, json={"visibility": "public", "approvalToken": tok("l1:public"), "rights": rights}).status_code == 200


def test_row1666_a_release_names_who_approved_it_and_the_token(client, riya):
    t = client.post("/approvals", headers=riya, json={"action": "publish", "payload": "l1:public"}).json()
    r = client.post("/loops/l1/publish", headers=riya, json={"visibility": "public", "approvalToken": t["token"], "rights": {"rights": True, "music": True, "consent": True}}).json()
    assert r["publish"]["approver"] == "@riya.makes" and r["publish"]["tokenId"] == t["id"]


def test_row1671_a_restricted_persons_comment_waits_for_the_author(client, riya):
    from tests.conftest import login
    u1 = login(client, "u1@demo.vibeloop.app")
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "comments welcome"}).json()["id"]
    assert client.post(f"/posts/{pid}/comments", headers=u1, json={"text": "first!"}).json()["held"] is False
    client.post("/edges/restrict/u1", headers=riya)
    r = client.post(f"/posts/{pid}/comments", headers=u1, json={"text": "second, friendly words"}).json()
    assert r["held"] is False      # L1045 Quiet Restrict: the writer can't tell
    from app.db import SessionLocal; from app import models as M
    with SessionLocal() as db: assert db.get(M.Comment, r["comment"]["id"]).held is True      # but it waits for the author
