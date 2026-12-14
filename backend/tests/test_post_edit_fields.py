"""Apps get only the edit fields they read. The walk calls every GET route of the app and looks for the marker everywhere."""
import json
import re
import pytest
from app import models as M, render
from app.config_resolver import BASE
from app.db import SessionLocal
from app.main import VideoEdit, app
from app.post_edit import EDIT_FIELDS, edit_json, job_json, media_json
from tests.conftest import login

MARK, OTHER, POSTER, OUT = "/media/aaaa0000keepme.mp4", "/media/bbbb0000keepme.mp4", "/media/cccc0000poster.jpg", "/media/dddd0000shown.mp4"
RENDERED = {"trimStart": 0, "trimEnd": 0, "speed": 1, "captions": [], "rendered": True, "source": MARK, "poster": POSTER, "render": "done"}


# ---- no database ----
def test_only_listed_fields():
    assert edit_json({**RENDERED, "anything": MARK, "nested": {"x": [MARK]}}) == {k: v for k, v in RENDERED.items() if k != "source"}
    for v in (None, "x", [], 3): assert edit_json(v) is None
    assert edit_json({}) == {} and edit_json({"source": MARK}) == {}

def test_every_edit_field_people_can_set_is_listed():
    assert set(VideoEdit.model_fields) <= set(EDIT_FIELDS) and "coverAt" in EDIT_FIELDS     # coverAt: upload studio branch

def test_duet_clip_only_until_rendered_and_only_as_shown_now():
    e = {"duetOf": "p1", "duetLayout": "side", "duetMediaUrl": OTHER}
    assert edit_json(e, OUT)["duetMediaUrl"] == OUT and "duetMediaUrl" not in edit_json(e) and "duetMediaUrl" not in edit_json({**e, "rendered": True}, OUT)
    assert OTHER not in json.dumps([edit_json(e, OUT), edit_json(e), edit_json({**e, "rendered": True}, OUT)])
    assert "duetMediaUrl" not in edit_json({"trimStart": 1}, OUT)

def test_job_and_media():
    j = {"postId": "p", "status": "done", "src": MARK, "out": OUT, "poster": POSTER, "duet": {"other": OTHER, "layout": "side"}}
    assert job_json(j) == {"postId": "p", "status": "done", "out": OUT, "poster": POSTER, "duet": {"layout": "side"}} and j["src"] == MARK and job_json(None) == {}
    assert media_json([{"url": OUT, "kind": "video", "poster": POSTER, "source": MARK}, "x"]) == [{"url": OUT, "kind": "video", "poster": POSTER}, "x"] and media_json(None) == []

def test_nothing_else_hands_out_the_stored_edit():
    """Read from the source: the raw column may be read, never returned."""
    import pathlib
    for f in pathlib.Path(render.__file__).parent.rglob("*.py"):
        for n, line in enumerate(f.read_text().splitlines(), 1):
            assert not re.search(r"""["']edit["']\s*\]?\s*[:=]\s*\w+\.edit\b""", line), f"{f.name}:{n}"


# ---- with the app ----
def _seed(u_id, duet=False):
    with SessionLocal() as db:
        db.add(M.Post(id="pe_shown", author_id=u_id, kind="motion", text="marker walk #pewalk", media_url=OUT, media_kind="video", audience="public", tags=["#pewalk"], at=M.now_ms(),
                      media=[{"url": OUT, "kind": "video", "poster": POSTER, "source": MARK}], edit=dict(RENDERED)))
        db.add(M.Post(id="pe_duet", author_id=u_id, kind="motion", text="marker duet #pewalk", media_url="/media/eeee0000mine.mp4", media_kind="video", audience="public", tags=["#pewalk"], at=M.now_ms() - 1,
                      edit={"duetOf": "pe_shown", "duetLayout": "side", "duetMediaUrl": OTHER, "render": "queued"}))
        db.merge(M.KV(ns=render.NS, key="pe_shown", value={"postId": "pe_shown", "src": MARK, "status": "done", "out": OUT, "at": M.now_ms()}))
        db.merge(M.KV(ns=render.NS, key="pe_duet", value={"postId": "pe_duet", "src": MARK, "status": "failed", "duet": {"other": OTHER, "layout": "side"}, "at": M.now_ms()}))
        db.commit()

def get_paths(routes, prefix=""):
    """Every GET path, included routers too: newer FastAPI keeps those nested, so app.routes alone is a small part of the app."""
    for r in routes:
        inner = getattr(r, "original_router", None)
        if inner is not None: yield from get_paths(inner.routes, prefix + (getattr(r.include_context, "prefix", "") or ""))
        elif "GET" in (getattr(r, "methods", None) or ()): yield prefix + r.path

def _bad(text): return [m for m in (MARK, OTHER, MARK.split("/")[-1], OTHER.split("/")[-1]) if m in text]

PARTS = 6   # the walk is long: one part per test, so no single one comes near CI's time limit
def walk_paths() -> list[str]:
    return [p for p in sorted(set(get_paths(app.routes))) if not p.startswith(("/docs", "/openapi", "/redoc"))]
def part_of(paths: list[str], n: int) -> list[str]: return paths[n::PARTS]

def test_unit_the_parts_are_exactly_every_route_once():
    paths = walk_paths(); parts = [part_of(paths, n) for n in range(PARTS)]; got = [p for x in parts for p in x]
    assert len(paths) > 600 and {"/posts/{pid}", "/feed/v2", "/bootstrap"} <= set(paths)
    assert len(got) == len(set(got)) == len(paths) and set(got) == set(paths)
    assert max(map(len, parts)) - min(map(len, parts)) <= 1 and len(paths) >= len(set(get_paths(app.routes))) - 5      # only the documentation pages are left out

@pytest.mark.parametrize("n", range(PARTS))
@pytest.mark.parametrize("who", ["author", "other", "admin", "nobody"])
def test_no_get_route_contains_the_marker(client, riya, admin, who, n, monkeypatch):
    for k in BASE["features"]: monkeypatch.setitem(BASE["features"], k, BASE["features"][k] if isinstance(BASE["features"][k], dict) else True)   # switched-off routes too
    _seed("usr_riya"); h = {"author": riya, "other": login(client, "u1@demo.vibeloop.app"), "admin": admin, "nobody": {}}[who]
    client.raise_server_exceptions = False; bad, ok, seen = [], 0, 0
    val = {"pid": "pe_shown", "post_id": "pe_shown", "uid": "usr_riya", "cid": "usr_riya", "handle": "riya.makes", "tag": "pewalk", "key": "pewalk"}
    for tpl in part_of(walk_paths(), n):
        names = re.findall(r"{(\w+)(?::\w+)?}", tpl)
        for pid in ("pe_shown", "pe_duet") if names else ("",):
            path = re.sub(r"{(\w+)(?::\w+)?}", lambda m: pid if m[1] in ("pid", "post_id", "id", "tid", "key") else val.get(m[1], pid), tpl)
            for q in ("", "?q=pewalk&tag=pewalk&kind=video&mode=foryou&limit=50&lat=13&lng=80"):
                x = client.get(path + q, headers=h); ok += x.status_code == 200
                seen += "pe_shown" in x.text or OUT in x.text
                if _bad(x.text): bad.append(f"{x.status_code} {path}{q}")
    assert not bad, bad
    SEEN[who][n] = (ok, seen)
    if who in ("author", "other"): assert ok > 100 // PARTS // 2, (ok, seen)     # this part really got answers; that the walk met the post is checked below

SEEN: dict = {w: {} for w in ("author", "other", "admin", "nobody")}
AGE_GATES = {"sectionAge", "adultBlock", "signupId", "teenSignup", "idCheck"}
@pytest.mark.parametrize("who", ["author", "other"])
def test_the_whole_walk_met_the_post(client, riya, who, monkeypatch, record_property, capsys):
    """The sums the undivided walk asserted: over 100 answers and the post met at least 5 times. Parts not run in this process (xdist, -k) can't be
    summed; then the routes that matter are asked here, so this never passes on nothing."""
    ran = "the sum of all six parts" if len(SEEN[who]) == PARTS else f"the seven routes instead: only {len(SEEN[who])} of {PARTS} parts ran in this process"
    record_property("checked", ran)
    with capsys.disabled(): print(f"\n[edit walk, {who}] checked {ran}")
    if len(SEEN[who]) == PARTS:
        assert sum(o for o, _ in SEEN[who].values()) > 100 and sum(s for _, s in SEEN[who].values()) >= 5, SEEN[who]; return
    for k in BASE["features"]:      # the R193 age and ID gates stay at their defaults: on, they rightly keep unproven seeded people out
        if k not in AGE_GATES: monkeypatch.setitem(BASE["features"], k, BASE["features"][k] if isinstance(BASE["features"][k], dict) else True)
    _seed("usr_riya"); h = riya if who == "author" else login(client, "u1@demo.vibeloop.app"); seen = 0
    for path in ("/posts/pe_shown", "/bootstrap", "/feed/v2?mode=fresh&limit=50", "/feed/v2?kind=video", "/users/usr_riya/posts", "/search?q=pewalk", "/posts/pe_shown/render"):
        x = client.get(path, headers=h); seen += "pe_shown" in x.text or OUT in x.text; assert not _bad(x.text), path
    assert seen >= 5, seen

def test_the_routes_that_matter_show_the_post_without_it(client, riya):
    _seed("usr_riya"); u1 = login(client, "u1@demo.vibeloop.app")
    p = client.get("/posts/pe_shown", headers=u1).json(); assert p["edit"]["rendered"] is True and p["edit"]["poster"] == POSTER and p["mediaUrl"] == OUT and not _bad(json.dumps(p))
    d = client.get("/posts/pe_duet", headers=u1).json(); assert d["edit"]["duetMediaUrl"] == OUT and not _bad(json.dumps(d))      # the other clip as shown now
    for path in ("/bootstrap", "/feed/v2?mode=fresh", "/feed/v2?kind=video"):
        x = client.get(path, headers=u1); assert x.status_code != 200 or not _bad(x.text), path
    j = client.get("/posts/pe_duet/render", headers=riya); assert j.status_code == 200 and j.json()["duet"] == {"layout": "side"} and not _bad(j.text)

def test_duet_of_a_hidden_post_loses_the_other_clip(client, riya):
    _seed("usr_riya")
    with SessionLocal() as db: db.get(M.Post, "pe_shown").hidden = True; db.commit()
    assert "duetMediaUrl" not in client.get("/posts/pe_duet", headers=riya).json()["edit"]

@pytest.mark.parametrize("call", [("POST", "/posts/pe_shown/react", {"key": "heart"}), ("POST", "/posts/pe_shown/comments", {"text": "hi"}), ("PATCH", "/posts/pe_shown", {"text": "new words"}),
                                  ("POST", "/admin/render/pe_duet/retry", None), ("POST", "/posts/pe_shown/pin", None), ("PUT", "/posts/pe_shown/canvas", {"stickers": []})])
def test_answers_to_writes_do_not_contain_it_either(client, riya, admin, call):
    _seed("usr_riya"); m, path, body = call
    x = client.request(m, path, headers=admin if path.startswith("/admin") else riya, json=body); assert not _bad(x.text), (path, x.status_code)

def test_the_stored_row_is_untouched(client, riya):
    _seed("usr_riya"); client.get("/posts/pe_shown", headers=riya); client.patch("/posts/pe_shown", headers=riya, json={"text": "x"})
    with SessionLocal() as db: assert db.get(M.Post, "pe_shown").edit["source"] == MARK      # the worker and captions still need it

def test_chat_share_and_notice_frames(client, riya):
    from tests.test_v6 import tok, recv_until, u
    _seed("usr_riya"); a1 = u(client, "u1")
    with client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
        recv_until(ws, "hello"); r = client.post("/bridge/share", headers=riya, json={"convId": "cv_u1", "type": "post", "id": "pe_shown"}); assert r.status_code == 200 and not _bad(r.text)
        assert not _bad(json.dumps(recv_until(ws, "message.new")))

def test_the_admins_reaction_list(client, riya, monkeypatch):
    """defaults.glow.reactions: a quick reaction that is off can't be added, only taken back. The heart is the Like and stays."""
    from app import user_app as UA
    react = lambda k: client.post("/posts/p1/react", headers=riya, json={"key": k}).status_code  # noqa: E731
    real = UA.setting; assert react("fire") == 200
    monkeypatch.setattr(UA, "setting", lambda db, path, *a, **k: ["clap"] if path == "defaults.glow.reactions" else real(db, path, *a, **k))
    assert [react(k) for k in ("boom", "fire", "fire", "clap", "heart", "m42", "wow")] == [403, 200, 403, 200, 200, 200, 400]
    old = {"defaults": {"glow": {"reactions": ["heart", "wow"]}}}      # saved when the setting did nothing
    assert UA.get(old, "defaults.glow.reactions") == UA.REACTIONS and UA.validate(old) is None and UA.validate({"defaults": {"glow": {"reactions": ["gone"]}}})
