"""A member of a Loop (not its maker) reaches it from Spaces → Loops: /bootstrap lists own Loops first, then the joined ones, without the maker's code and notes."""
from app import models as M
from app.db import SessionLocal
from app.routes_loop_extras import add_member


def test_joined_loops_come_after_own_and_open(client, riya):
    with SessionLocal() as db:
        u1, r = db.get(M.User, "u1"), db.get(M.User, "usr_riya")
        l = M.Loop(id="lj1", owner_id="u1", title="Aanya's dosa trail", template="Comedy short", opened_at=M.now_ms(), invite={"code": "SECRET1"}, notes=["my own plan"])
        add_member(l, r); db.add(l)
        db.add(M.Loop(id="lj2", owner_id="u1", title="Not mine, not joined", template="Comedy short", opened_at=M.now_ms())); db.commit()
    loops = client.get("/bootstrap", headers=riya).json()["loops"]; ids = [x["id"] for x in loops]
    assert ids[:3] == ["l1", "l2", "l3"] and "lj1" in ids and "lj2" not in ids      # own first, then the joined one, never a stranger's
    j = next(x for x in loops if x["id"] == "lj1"); assert j["ownerId"] == "u1" and j["invite"] is None and j["notes"] == []
    assert client.get("/loops/lj1", headers=riya).status_code == 200 and client.get("/loops/lj2", headers=riya).status_code == 404
