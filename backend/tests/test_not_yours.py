"""What is somebody else's (reading check, 4 Dec): a private account's add-on posts, a blocked person's enquiry form, a seller's split."""
import pytest
from sqlalchemy import delete
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_addons_b12 import media, u

pytestmark = pytest.mark.usefixtures("dated")   # adults' features; the seed's people have no date
IMG = "/media/nymine1.png"


def private(on: bool):
    with SessionLocal() as db:
        r = db.get(M.User, "usr_riya"); r.profile = {**(r.profile or {}), "social_private": on}; db.commit()

def edge(a, kind, b, on: bool):
    with SessionLocal() as db:
        db.execute(delete(M.Edge).where(M.Edge.user_id == a, M.Edge.kind == kind, M.Edge.target == b))
        if on: db.add(M.Edge(user_id=a, kind=kind, target=b))
        db.commit()


@pytest.fixture()
def mine(client, riya):
    """One of each, made by Riya while public; u3 doesn't follow, u2 does."""
    edge("u3", "follow", "usr_riya", False); edge("u2", "follow", "usr_riya", True); private(False)
    with SessionLocal() as db: there = db.get(M.MediaFile, "nymine1")
    if not there: media("usr_riya", "nymine1")
    post = lambda p, b: client.post(p, headers=riya, json=b)   # noqa: E731
    fit = post("/addons/b12/fits", {"mediaUrl": IMG, "caption": "nymine", "items": ["Scarf"]}); assert fit.status_code == 200, fit.text
    pet = post("/addons/b12/pets", {"name": "Nymine", "species": "dog", "mediaUrl": IMG}); assert pet.status_code == 200, pet.text
    rec = post("/addons/b4/recipes", {"title": "Nymine dosa", "ingredients": ["Rice"], "steps": ["Cook"], "minutes": 20, "servings": 2}); assert rec.status_code == 200, rec.text
    yield {"fits": fit.json()["id"], "pets": pet.json()["id"], "recipes": rec.json()["id"]}
    private(False); edge("u2", "follow", "usr_riya", False)
    for p in (f"/addons/b12/fits/{fit.json()['id']}", f"/addons/b12/pets/{pet.json()['id']}", f"/addons/b4/recipes/{rec.json()['id']}"): client.delete(p, headers=riya)


def sees(client, h, ids) -> list:
    out = []
    for k, i in ids.items():
        base = f"/addons/{'b4' if k == 'recipes' else 'b12'}/{k}"
        out += [client.get(f"{base}/{i}", headers=h).status_code == 200, i in client.get(base, headers=h).text]
    return out


def test_a_private_accounts_addon_posts_are_for_its_followers(client, riya, mine):
    stranger, follower = u(client, "u3"), u(client, "u2")
    assert all(sees(client, stranger, mine)), "public: everybody"
    private(True)
    assert not any(sees(client, stranger, mine)) and all(sees(client, follower, mine)) and all(sees(client, riya, mine))
    assert client.post(f"/addons/b4/recipes/{mine['recipes']}/save", headers=stranger).status_code == 404
    with SessionLocal() as db: cid = M.nid("cv"); db.add(M.Conv(id=cid, title="Cooks", group=True, members=["u2", "u3"], created_by="u3")); db.commit()
    copy = lambda h: client.post(f"/addons/b16/convs/{cid}/recipes", headers=h, json={"recipeId": mine["recipes"]}).status_code   # noqa: E731
    assert (copy(stranger), copy(follower)) == (404, 200), "nor copied into a chat"


def test_a_contest_entry_of_a_private_account_is_for_its_followers(client, riya):
    from app.addons.routes_addons_b2 import Challenge, ChallengeEntry
    with SessionLocal() as db:
        c = Challenge(title="Nymine contest", rules="Be kind", ends_at=M.now_ms() + 3_600_000, created_by="x"); db.add(c); db.flush(); cid = c.id
        e = ChallengeEntry(challenge_id=cid, user_id="usr_riya", text="nymine entry", votes=[]); db.add(e); db.commit(); eid = e.id
    u2, u3 = u(client, "u2"), u(client, "u3"); edge("u2", "follow", "usr_riya", True); edge("u3", "follow", "usr_riya", False); private(True)
    try:
        sees = [eid in client.get(f"/addons/b2/challenges/{cid}", headers=h).text for h in (u2, u3, riya)]; assert sees == [True, False, True]
        assert [client.post(f"/addons/b2/challenges/entries/{eid}/vote", headers=h).status_code for h in (u2, u3)] == [200, 404]
    finally:
        private(False); edge("u2", "follow", "usr_riya", False)
        with SessionLocal() as db: db.delete(db.get(ChallengeEntry, eid)); db.flush(); db.delete(db.get(Challenge, cid)); db.commit()


def test_merch_links_dont_answer_a_blocked_person(client, riya, monkeypatch):
    from app import config; from app.cache import cache; from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear(); monkeypatch.setitem(BASE["features"], "creatorSales", True); monkeypatch.setitem(BASE["features"], "money", True)      # merch links sit behind creatorSales (OFF), a money switch under money
    u3 = u(client, "u3"); assert client.put("/me/merch-links", headers=riya, json=[{"title": "Mugs", "url": "https://shop.example.com/mugs"}]).status_code == 200
    ask = lambda: (client.get("/creators/usr_riya/merch", headers=u3).status_code, client.post("/creators/usr_riya/merch/0/click", headers=u3).status_code)   # noqa: E731
    assert ask() == (200, 200); edge("usr_riya", "block", "u3", True)
    try: assert ask() == (404, 404)
    finally: edge("usr_riya", "block", "u3", False); client.put("/me/merch-links", headers=riya, json=[])


def chat(db, *members): c = M.Conv(id=M.nid("cv"), title="Nymine", group=True, members=list(members), created_by=members[0]); db.add(c); db.flush(); return c.id

@pytest.mark.parametrize("way", ["unsend", "fade"])
def test_a_file_goes_with_its_message(client, riya, way):
    """Opened with the plain address and a sign-in, as a phone keeps it: not after the message is gone, unless another message there has the file."""
    from app import chat_privacy
    from app.routes_chat import grant_media
    from app.routes_media import can_read_private
    u3 = u(client, "u3"); mid = M.nid("ny").replace("_", ""); url = f"/media/{mid}.png"; media("usr_riya", mid)
    with SessionLocal() as db:
        cid = chat(db, "usr_riya", "u3"); grant_media(db, mid, cid); ids = []
        for _ in range(2): m = M.ChatMsg(conv_id=cid, sender="usr_riya", kind="file", text="", attachment={"url": url, "kind": "image", "name": "a.png"}); db.add(m); db.flush(); ids.append(m.id)
        db.commit()
    def opens(h):
        with SessionLocal() as db: return can_read_private(db, db.get(M.MediaFile, mid), f"{mid}.png", h["Authorization"], None, None)
    def go(i):
        if way == "unsend": assert client.delete(f"/messages/{i}", headers=riya).status_code == 200; return
        with SessionLocal() as db: db.get(M.ChatMsg, i).expires_at = 1; db.commit(); chat_privacy.sweep(db)
    assert opens(u3); go(ids[0]); assert opens(u3), "the second message still has it"
    go(ids[1]); assert not opens(u3) and opens(riya)


def test_an_unsent_message_leaves_the_memory_jar(client, riya):
    u3 = u(client, "u3")
    with SessionLocal() as db: cid = chat(db, "usr_riya", "u3"); m = M.ChatMsg(conv_id=cid, sender="usr_riya", kind="text", text="nymine secret"); db.add(m); db.commit(); mid = m.id
    url = f"/addons/b8/convs/{cid}/jar"; assert client.post(url, headers=u3, json={"msgId": mid}).status_code == 200
    assert "nymine secret" in client.get(url, headers=u3).text
    assert client.delete(f"/messages/{mid}", headers=riya).status_code == 200
    r = client.get(url, headers=u3).json(); assert r["items"] == [] and r["total"] == 0


def test_who_left_the_chat_has_no_turn(client, riya):
    u3 = u(client, "u3")
    with SessionLocal() as db: cid = chat(db, "usr_riya", "u4", "u3"); db.commit()
    x = client.post(f"/addons/b7/convs/{cid}/chores", headers=riya, json={"title": "Bins", "everyDays": 2, "rota": ["usr_riya", "u4", "u3"]}).json()
    with SessionLocal() as db: db.get(M.Conv, cid).members = ["usr_riya", "u3"]; db.commit()
    x = client.post(f"/addons/b7/chores/{x['id']}/done", headers=riya).json(); assert x["onDuty"]["id"] == "u3" and "u4" not in [p["id"] for p in x["rota"]]
    assert client.post(f"/addons/b7/chores/{x['id']}/done", headers=u3).json()["onDuty"]["id"] == "usr_riya"


def test_a_blocked_person_gets_no_services_and_no_enquiry_form(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "brandEnquiries", True)
    u3 = u(client, "u3")
    with SessionLocal() as db: db.merge(M.KV(ns="pro_verify", key="usr_riya", value={"status": "verified"})); h = db.get(M.User, "usr_riya").handle; db.commit()
    paths = (f"/users/{h}/services", "/users/usr_riya/enquiry-form")
    before = [client.get(p, headers=u3).status_code for p in paths]; assert before == [200, 200]
    edge("usr_riya", "block", "u3", True)
    try: assert client.get(paths[0], headers=u3).status_code == 404 and client.get(paths[1], headers=u3).status_code == 404
    finally: edge("usr_riya", "block", "u3", False)
    assert client.get(paths[0], headers=riya).status_code == 200


def test_a_split_is_between_its_people(client, riya):
    with SessionLocal() as db:
        p = M.Product(creator_id="usr_riya", title="Split test", price=10000); db.add(p); db.flush(); pid = p.id
        db.add(M.KV(ns="creator", key=f"split:usr_riya:{pid}", value=[{"userId": "u4", "bps": 2500, "accepted": False}])); db.commit()
    url = f"/store/products/{pid}/split"
    try: assert [client.get(url, headers=h).status_code for h in (riya, u(client, "u4"), u(client, "u3"))] == [200, 200, 404]
    finally:
        with SessionLocal() as db: db.query(M.KV).filter(M.KV.key == f"split:usr_riya:{pid}").delete(); db.delete(db.get(M.Product, pid)); db.commit()


def test_a_shared_collection_stops_at_a_block(client, riya):
    from app.routes_micro import _set_members
    u3 = u(client, "u3"); cid = M.nid("col")
    with SessionLocal() as db: db.add(M.Collection(id=cid, owner_id="usr_riya", name="Nymine list")); db.flush(); _set_members(db, cid, ["u3"]); db.commit()
    there = lambda: (cid in client.get("/collections", headers=u3).text, client.delete(f"/collections/{cid}/items/none", headers=u3).status_code)   # noqa: E731
    assert there() == (True, 200); edge("usr_riya", "block", "u3", True)
    try: assert there() == (False, 404)
    finally: edge("usr_riya", "block", "u3", False)
    assert there() == (True, 200) and client.delete(f"/collections/{cid}/members/u3", headers=u3).json() == {"left": True} and there() == (False, 404)


def test_a_meetup_doesnt_name_who_blocked_me(client, riya):
    """Who comes, where and when: not for somebody they blocked."""
    u2, u3 = u(client, "u2"), u(client, "u3")
    m = client.post("/addons/b4/meetups", headers=u(client, "u4"), json={"title": "Nymine walk", "place": "Park gate", "startsAt": M.now_ms() + 2 * 3_600_000, "capacity": 5}); assert m.status_code == 200, m.text
    url = f"/addons/b4/meetups/{m.json()['id']}"; assert client.post(url + "/rsvp", headers=u2).status_code == 200
    sees = lambda: "u2" in [p["id"] for p in client.get(url, headers=u3).json()["attendees"]]   # noqa: E731
    assert sees(); edge("u2", "block", "u3", True)
    try: assert not sees()
    finally: edge("u2", "block", "u3", False); client.post(url + "/cancel", headers=u(client, "u4"))


def test_nobody_is_looked_for_by_trying_areas(client, riya):
    put = lambda i: client.put("/addons/b10/nod/area", headers=u(client, "u4"), json={"area": f"Nymine {i}"}).status_code   # noqa: E731
    got = [put(i) for i in range(4)]; assert got == [200, 200, 200, 429]
    client.delete("/addons/b10/nod/area", headers=u(client, "u4")); assert put("again") == 429, "leaving first doesn't help"


def test_a_local_pulse_update_doesnt_list_me_for_nods(client, riya):
    """Only who joined Neighbour Nod with that area is on its list."""
    u2, u3 = u(client, "u2"), u(client, "u3"); area = "Nymine pulse"
    r = client.post("/addons/b3/pulse", headers=u2, json={"area": area, "text": "Power is back"}); assert r.status_code == 200, r.text
    near = lambda: [n["user"]["id"] for n in client.put("/addons/b10/nod/area", headers=u3, json={"area": area}).json()["neighbours"]]   # noqa: E731
    assert near() == []
    client.put("/addons/b10/nod/area", headers=u2, json={"area": area}); assert near() == ["u2"]
    for h in (u2, u3): client.delete("/addons/b10/nod/area", headers=h)
