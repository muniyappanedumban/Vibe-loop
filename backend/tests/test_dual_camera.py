"""M15 dual camera (features.dualCamera, OFF): canvas.dual only on the author's own Drop of exactly two photos."""
from app import models as M
from app.db import SessionLocal
from tests.test_signature import u
from tests.test_v5 import set_features

def post(pid, *kinds):
    with SessionLocal() as db: db.add(M.Post(id=pid, author_id="usr_riya", kind="carousel", text="x", audience="public", at=M.now_ms(), media=[{"url": f"/media/{pid}{i}.jpg", "kind": k} for i, k in enumerate(kinds)], canvas={"aspect": "4:5"})); db.commit()

def test_dual(client, riya, admin):
    post("dual_ok", "image", "image"); post("dual_vid", "image", "video"); post("dual_one", "image"); post("dual_three", "image", "image", "image")
    put = lambda p, h=riya: client.put(f"/posts/{p}/dual", headers=h)
    assert put("dual_ok").status_code == 403                                   # OFF until the admin switches it on
    set_features(client, admin, dualCamera=True)
    for p in ("dual_vid", "dual_one", "dual_three"): assert put(p).status_code == 400, p
    assert put("dual_ok", u(client, "u1")).status_code == 404
    r = put("dual_ok"); assert r.status_code == 200, r.text
    assert r.json()["canvas"] == {"aspect": "4:5", "dual": True}
    kept = client.put("/posts/dual_ok/canvas", headers=riya, json={"photos": [{"rotate": 90}]}).json()["canvas"]
    assert kept["dual"] is True                                                # a photo edit keeps it
    side = lambda lay: client.put("/posts/dual_ok/dual", headers=riya, json={"layout": lay})
    assert side("side").status_code == 403                                     # its own switch
    set_features(client, admin, dualCamera=False, dualFrame=True)
    for lay, kept in (("side", "side"), ("stack", "stack"), ("corner", True)): assert side(lay).json()["canvas"]["dual"] == kept
    for lay in ("x", None, ["side"], 1): assert side(lay).status_code == 400, lay
    set_features(client, admin, dualFrame=False)


def test_two_way_look(client, riya, admin):
    """The social engines, 26 Dec: the small picture's shape and size and how often the two swap (features.twoWayPhoto, OFF)."""
    post("dual_way", "image", "image"); set_features(client, admin, dualCamera=True)
    ask = lambda **look: client.put("/posts/dual_way/dual", headers=riya, json={"layout": "corner", "look": look})
    assert "dualLook" not in ask(shape="heart").json()["canvas"]                 # OFF: the look is not kept, the pair is
    set_features(client, admin, dualCamera=True, twoWayPhoto=True)
    try:
        assert ask(shape="heart", size=30, every=0).json()["canvas"]["dualLook"] == {"shape": "heart", "size": 30, "every": 0}
        for bad in ({"shape": "star"}, {"size": 80}, {"every": -1}, {"size": "30"}, {"more": 1}): assert ask(**bad).status_code == 400, bad
        assert "dualLook" not in client.put("/posts/dual_way/dual", headers=riya, json={"layout": "corner"}).json()["canvas"]      # sent again without one: the admin's own values
    finally: set_features(client, admin, dualCamera=False, twoWayPhoto=False)
