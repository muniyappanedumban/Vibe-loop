"""R167-09 VibeEcho: admin OFF = 404; own off; a reply is an ordinary Echo plus a link; minors; erase and export of the link."""
from tests.r167_common import kv, on, own_off, teen, u
from app import models as M, erase_extra as E, export_kv as X
from app.config_resolver import BASE
from app.db import SessionLocal

M4A = b"\x00\x00\x00\x18ftypM4A \x00\x00\x00\x00M4A mp42isom" + b"\x00" * 64


def _setup(c, admin, riya):
    from tests.test_v4 import upload
    on(c, admin, "vibeEcho", echoes=True); one, two = u(c, "u1"), u(c, "u2")
    pid = c.post("/posts", headers=riya, json={"kind": "thought", "text": "say it"}).json()["id"]
    a = upload(c, one, "a.m4a", M4A, durationSec=5)
    e = c.post(f"/posts/{pid}/echoes", headers=one, json={"url": a["url"], "durationSec": 5}); assert e.status_code == 200, e.text
    return pid, e.json()["id"], one, two


def _reply(c, h, eid, name):
    from tests.test_v4 import upload
    b = upload(c, h, name, M4A, durationSec=4)
    return c.post(f"/echoes/{eid}/replies", headers=h, json={"url": b["url"], "durationSec": 4})


def test_off_by_default(client, riya):
    assert BASE["features"]["vibeEcho"] is False
    assert client.get("/echoes/x/chain", headers=riya).status_code == 404


def test_chain_and_erase_and_export(client, admin, riya, dated):
    pid, eid, one, two = _setup(client, admin, riya)
    r = _reply(client, two, eid, "b.m4a"); assert r.status_code == 200, r.text; rid = r.json()["id"]
    ch = client.get(f"/echoes/{eid}/chain", headers=riya).json(); assert [x["id"] for x in ch["replies"]] == [rid]
    assert [x["id"] for x in client.get(f"/echoes/{rid}/chain", headers=riya).json()["answers"]] == [eid]
    with SessionLocal() as db:
        got, _ = X.export(db, "u2"); assert got["echochain"][0]["id"] == f"{eid}:{rid}:u2" and got["echoparent"][0]["parent"] == eid
        E.run(db, "u2"); db.commit()
    assert kv("echochain") == [] and kv("echoparent") == []


def test_own_off_and_minors(client, admin, riya, dated):
    pid, eid, one, two = _setup(client, admin, riya)
    own_off(client, two, "vibeEcho"); assert _reply(client, two, eid, "b.m4a").status_code == 404
    teen("u3")
    assert _reply(client, u(client, "u3"), eid, "c.m4a").status_code in (403, 404)   # a minor never answers an adult stranger
    assert kv("echochain") == []


def test_a_leaving_author_drops_out_of_the_chain(client, admin, riya, dated):
    from tests.r167_common import leaving
    pid, eid, one, two = _setup(client, admin, riya)
    rid = _reply(client, two, eid, "b.m4a").json()["id"]
    leaving("u2")
    assert client.get(f"/echoes/{eid}/chain", headers=riya).json()["replies"] == []
    assert client.get(f"/echoes/{rid}/chain", headers=riya).status_code == 404
