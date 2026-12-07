"""The call list by kind, and calls older than the last one shown (owner row 670)."""
from app.db import SessionLocal
from app import models as M
from conftest import login


def test_call_list_kinds_and_pages(client, riya):
    other = login(client, "u4@demo.vibeloop.app"); db = SessionLocal(); me = "usr_riya"
    at = M.now_ms() + 10_000       # newer than anything another test left
    rows = [("a", me, "u4", "missed"), ("b", "u4", me, "missed"), ("c", "u4", me, "ended"), ("d", me, "u4", "ended")]
    for i, (k, a, b, s) in enumerate(rows): db.add(M.Call(id=f"call_list_{k}", caller_id=a, callee_id=b, media="audio", status=s, started_at=at + (0 if k in "ab" else i)))
    db.commit(); db.close()
    ids = lambda q="", h=riya: [c["id"][-1] for c in client.get(f"/calls{q}", headers=h).json() if c["id"].startswith("call_list_")]
    assert ids() == ["d", "c", "b", "a"] and ids("?kind=missed") == ["b"] and ids("?kind=in") == ["c", "b"] and ids("?kind=out") == ["d", "a"]
    assert ids("?kind=missed", other) == ["a"]       # a call I made and nobody took is missed for them, not for me
    assert ids("?before=call_list_c") == ["b", "a"] and ids("?before=call_list_b") == ["a"]      # two calls of the same moment: none lost, none twice
    third = login(client, "u5@demo.vibeloop.app")
    assert client.get("/calls?before=call_list_c", headers=third).json() == [] and client.get("/calls?kind=x", headers=riya).status_code == 422
