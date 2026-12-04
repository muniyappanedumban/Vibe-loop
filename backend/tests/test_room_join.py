"""Only members of the parent group may join, ask to join, or be let into a room, whichever way they come in."""
from types import SimpleNamespace as N
import pytest
from fastapi import HTTPException
from app import models as M, routes_groups as RG, routes_qr as RQ, lead_billing as LB, user_app, v2common, realtime, security, join_alerts

IN, OUT, ADM = "u_in", "u_out", "u_adm"
class DB:
    """Two groups by id; users are whoever is asked for. Remembers commits."""
    def __init__(self, parent=True):
        self.commits = 0
        self.c = {"cv_r": M.Conv(id="cv_r", title="Secret plans", group=True, members=[ADM], created_by=ADM, state={ADM: {}, "_g": {"owner": ADM, "parent": "cv_g"}}),
                  "cv_x": M.Conv(id="cv_x", title="Plain", group=True, members=[ADM], created_by=ADM, state={ADM: {}, "_g": {"owner": ADM}})}
        if parent: self.c["cv_g"] = M.Conv(id="cv_g", title="Group", group=True, members=[ADM, IN], created_by=ADM, state={ADM: {}, IN: {}, "_g": {"owner": ADM, "rooms": ["cv_r"]}})
    def get(self, model, key, **kw):
        if model is M.GroupBan: return None   # nobody here is banned (may_join asks since af09531f)
        return self.c.get(key) if model is M.Conv else user(key)
    def add(self, x): pass
    def flush(self): pass
    def commit(self): self.commits += 1
    def scalars(self, q): return [user(OUT)]
def user(i): return N(id=i, name=f"{i} Name", handle=f"@{i}", suspended=False, settings={})      # gone_for asks settings (erased, leaving)

@pytest.fixture
def quiet(monkeypatch):
    for mod, name, f in [(v2common, "blocked_between", lambda *a: False), (user_app, "setting", lambda *a: 100), (RG, "add_message", lambda *a: None), (RG, "changed", lambda *a: None),
                         (RG, "publish_msg", lambda *a: None), (RG, "out", lambda db, c, u: {"members": c.members}), (RG, "get_conv", lambda db, cid, u: db.c[cid]), (realtime, "publish", lambda *a: None),
                         (RG, "can_message", lambda *a: None), (RG, "prof", lambda t: {"who_can_message": "everyone"}), (RG, "are_friends", lambda *a: True), (RG, "user_json", lambda t: {"id": t.id}),
                         (RQ, "_on", lambda *a: None), (RQ, "_count_use", lambda *a: COUNTED.append(1)), (RQ, "audit", lambda *a: None), (LB, "settings", lambda db: {"joinCaps": {"group": 100}}), (join_alerts, "came", lambda *a: None)]:      # its own tests (test_join_alerts); this stand-in database has no config
        monkeypatch.setattr(mod, name, f)
    COUNTED.clear()
COUNTED = []
def tok(cid, kind): return N(id="q", kind=kind, target_kind="group", target_id=cid, expires_at=9e15)
def form(cid): return N(id="f", spec={"join": {"kind": "group", "refId": cid}})
def code(db, u, cid): return RG._admit(db, user(u), cid)
def qr(db, u, cid): return RQ._use_group(db, tok(cid, "join"), user(u), RQ.UseIn())
def ask(db, u, cid): return RQ._use_group(db, tok(cid, "request"), user(u), RQ.UseIn())
def lead(db, u, cid):
    r = LB.do_join(db, form(cid), user(u), True)
    if r != "joined": raise HTTPException(403, r)
def approve(db, u, cid):
    c = db.c[cid]; RG.save(c, {**c.state["_g"], "requests": [{"uid": u, "note": "", "at": 1}]})
    return RG.decide_request(cid, u, RG.DecideIn(approve=True), user(ADM), db)
def add(db, u, cid): return RG.add_members(cid, RG.AddIn(ids=[u]), user(ADM), db)
WAYS = [code, qr, ask, lead, approve, add]

@pytest.mark.parametrize("way", WAYS)
def test_outsider_refused(way, quiet):
    db = DB()
    with pytest.raises(HTTPException) as e: way(db, OUT, "cv_r")
    assert e.value.status_code in (400, 403) and OUT not in db.c["cv_r"].members and OUT not in db.c["cv_r"].state
    if way is ask: assert not db.c["cv_r"].state["_g"].get("requests")

@pytest.mark.parametrize("way", WAYS)
def test_group_gone_means_nobody(way, quiet):
    db = DB(parent=False)
    with pytest.raises(HTTPException): way(db, IN, "cv_r")
    assert IN not in db.c["cv_r"].members

@pytest.mark.parametrize("way", WAYS)
def test_member_of_the_group_still_gets_in(way, quiet):
    db = DB(); way(db, IN, "cv_r")
    if way is ask: assert db.c["cv_r"].state["_g"]["requests"][0]["uid"] == IN
    else: assert IN in db.c["cv_r"].members
    assert db.c["cv_r"].state["_g"]["parent"] == "cv_g"

@pytest.mark.parametrize("way", WAYS)
def test_ordinary_group_unchanged(way, quiet):
    db = DB(); way(db, OUT, "cv_x")
    assert OUT in db.c["cv_x"].members or db.c["cv_x"].state["_g"]["requests"][0]["uid"] == OUT

def test_a_refused_scan_uses_nothing_up(quiet):
    for way in (qr, ask):
        with pytest.raises(HTTPException): way(DB(), OUT, "cv_r")
    assert COUNTED == []

def test_a_refused_approval_keeps_the_request_and_declining_works(quiet):
    db = DB()
    with pytest.raises(HTTPException): approve(db, OUT, "cv_r")
    assert db.c["cv_r"].state["_g"]["requests"][0]["uid"] == OUT and db.commits == 0
    RG.decide_request("cv_r", OUT, RG.DecideIn(approve=False), user(ADM), db)
    assert not db.c["cv_r"].state["_g"]["requests"] and db.commits == 1

def test_preview_tells_an_outsider_nothing(quiet, monkeypatch):
    monkeypatch.setattr(RQ, "_live", lambda db, t: tok("cv_r", "join"))
    with pytest.raises(HTTPException) as e: RQ.preview("t", user(OUT), DB())
    assert e.value.status_code == 403 and "Secret" not in str(e.value.detail)
    assert RQ.preview("t", user(IN), DB())["target"]["name"] == "Secret plans"

def test_people_already_inside_stay_and_are_listed_for_admins_only(quiet):
    db = DB(); db.c["cv_r"].members = [ADM, OUT, IN]; db.c["cv_r"].state = {**db.c["cv_r"].state, OUT: {}, IN: {}}
    row = RG.list_rooms("cv_g", user(ADM), db)[0]
    assert row["outsiders"] == [{"id": OUT}] and OUT in db.c["cv_r"].members
    assert "outsiders" not in RG.list_rooms("cv_g", user(IN), db)[0]
    db.c["cv_r"].members = [ADM, IN]; assert RG.list_rooms("cv_g", user(ADM), db)[0]["outsiders"] == []


def test_invites_skip_outsiders(quiet):
    from app.lead_invites import _target_ok
    j = {"kind": "group", "refId": "cv_r"}
    assert [_target_ok(DB(), j, OUT), _target_ok(DB(), j, IN), _target_ok(DB(), j, ADM), _target_ok(DB(parent=False), j, IN), _target_ok(DB(), {**j, "refId": "cv_x"}, OUT)] == ["blocked", None, "already_member", "blocked", None]

def test_no_new_way_in():
    """A new place that adds people to a conversation must ask may_join; then count it here. (join_room needs no check: it requires an admin of the group.)"""
    import pathlib, re
    hits = [f"{p.name}" for p in pathlib.Path(RG.__file__).parent.rglob("*.py") for l in p.read_text().splitlines() if re.search(r"\b(c|r|conv)\.members = \[\*", l)]
    assert sorted(hits) == ["lead_billing.py", "public_groups.py"] + ["routes_groups.py"] * 4 + ["routes_qr.py"]   # public_groups.join asks may_join (af09531f)


# ---- HTTP (need a database)
def _room(client, riya):
    from tests.test_addons_b7 import group_conv, hdr, outsider
    cid, (a, b) = group_conv(client, riya); rid = client.post(f"/conv/{cid}/rooms", headers=riya, json={"title": "Plans"}).json()["id"]
    roles = client.get(f"/conv/{cid}/group", headers=riya).json()["roles"]; o = next(x for x in ("u2", "u3", "u4", "u5", "u6", "u1") if x not in roles)
    return cid, rid, hdr(client, a), a, hdr(client, o), o

def test_http_code(client, riya):
    cid, rid, ua, a, uo, o = _room(client, riya)
    c = client.post("/codes", headers=riya, json={"scope": "group_admission", "targetId": rid, "uses": 1}).json()["code"]
    j = {"scope": "group_admission", "targetId": rid, "code": c}
    assert client.post("/codes/redeem", headers=uo, json=j).status_code == 403
    assert client.get(f"/conv/{rid}/group", headers=uo).status_code == 404
    assert client.post("/codes/redeem", headers=ua, json=j).status_code == 200      # the refused try used nothing up

def test_http_qr(client, riya, admin):
    from tests.test_qr_tokens import on
    on(client, admin); cid, rid, ua, a, uo, o = _room(client, riya)
    for kind in ("join", "request"):
        t = client.post("/qr", headers=riya, json={"kind": kind, "targetKind": "group", "targetId": rid, "maxUses": 1}).json()["token"]
        assert client.get(f"/qr/scan/{t}", headers=uo).status_code == 403 and client.post(f"/qr/scan/{t}", headers=uo).status_code == 403
        assert client.post(f"/qr/scan/{t}", headers=ua).status_code == 200
        if kind == "join": client.post(f"/conv/{rid}/leave", headers=ua)
    assert client.post(f"/conv/{rid}/requests/{a}", headers=riya, json={"approve": True}).json()["roles"][a] == "member"

def test_http_outsiders_listed(client, riya):
    from app.db import SessionLocal
    cid, rid, ua, a, uo, o = _room(client, riya)
    with SessionLocal() as db:
        r = db.get(M.Conv, rid); r.members = [*r.members, o, a]; r.state = {**r.state, o: {}, a: {}}; db.commit()
    assert [x["id"] for x in client.get(f"/conv/{cid}/rooms", headers=riya).json()[0]["outsiders"]] == [o]
    assert "outsiders" not in client.get(f"/conv/{cid}/rooms", headers=ua).json()[0]
    assert client.get(f"/conv/{rid}/group", headers=uo).status_code == 200
