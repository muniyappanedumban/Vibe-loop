"""What others see of a person, and how they are found (app/profile_parts.py). All switches OFF."""
import pytest
from app import models as M, profile_parts as P
from app.db import SessionLocal
from tests.test_social_more import apart, sw, who  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")


def parts(c, h, **b): return c.put("/me/profile-parts", headers=h, json=b)
def clean(uid):
    with SessionLocal() as db:
        u = db.get(M.User, uid); p = dict(u.profile or {}); p.pop("parts", None); p.pop("moodDrop", None); u.profile = p; db.commit()


def test_off_and_each_person_may_switch_it_off(client, riya):
    from app.config_resolver import BASE
    from app.feature_center import USER_OFF
    assert not any(BASE["features"][k] for k in P.SWITCHES) and set(P.SWITCHES) <= USER_OFF
    assert client.get("/users/me/passed-on", headers=riya).status_code == 404 and client.get("/people/u2/hush", headers=riya).status_code == 404
    assert parts(client, riya, aiPerson=True).status_code == 404 and parts(client, riya, glowInHush=True).status_code == 404


def test_the_person_decides_what_others_see(client, riya, sw):
    h, b = who(client, 2); me = "usr_riya"; apart(me, b); clean(me)
    client.put("/me/mood", headers=riya, json={"moji": 7, "text": "chai or coffee?"}); client.patch("/me/profile", headers=riya, json={"links": ["https://riya.example"]})
    see = lambda x: client.get(f"/users/{me}/posts", headers=x).json()["user"]
    assert see(h)["moodDrop"]["text"] == "chai or coffee?" and see(h)["links"] and isinstance(see(h)["followers"], int)
    parts(client, riya, line="friends", links=False, numbers=False)
    x = see(h); assert x["moodDrop"] is None and x["links"] == [] and x["followers"] is None and x["following"] is None and not x["parts"]["numbers"]
    assert client.get(f"/users/{me}/followers", headers=h).status_code == 403 and client.get(f"/users/{me}/followers", headers=riya).status_code == 200
    own = see(riya); assert own["moodDrop"] and own["links"] and isinstance(own["followers"], int)
    apart(me, b, friends=True); assert see(h)["moodDrop"]
    parts(client, riya, line="nobody"); assert see(h)["moodDrop"] is None and see(riya)["moodDrop"]
    sw("aiPersonLabel", True); parts(client, riya, aiPerson=True, gender="woman"); assert see(h)["aiPerson"] is True and "gender" not in str(see(h))
    sw("aiPersonLabel", False); assert see(h)["aiPerson"] is False
    apart(me, b); clean(me)


def test_passed_on_names_the_first_author_and_only_what_is_allowed(client, riya, sw):
    h, b = who(client, 2); hc, c = who(client, 3); sw("reposts", True); sw("repostsTab", True); apart("usr_riya", b); clean(b)
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "rain in Munnar"}).json()["id"]
    client.put(f"/posts/{pid}/reposts", headers=riya, json={"allow": True})
    assert client.post(f"/posts/{pid}/repost", headers=h, json={"text": "look"}).status_code == 200
    got = client.get(f"/users/{b}/passed-on", headers=hc).json()["items"]
    assert [(x["post"]["id"], x["author"]["id"], x["words"]) for x in got if x["post"]["id"] == pid] == [(pid, "usr_riya", "look")]
    parts(client, h, reposts=False)
    assert client.get(f"/users/{b}/passed-on", headers=hc).json()["items"] == [] and client.get("/users/me/passed-on", headers=h).json()["items"]
    parts(client, h, reposts=True); client.put(f"/posts/{pid}/reposts", headers=riya, json={"allow": False})
    assert not [x for x in client.get(f"/users/{b}/passed-on", headers=hc).json()["items"] if x["post"]["id"] == pid]
    clean(b)


def test_hush_page_and_one_request(client, riya, sw, monkeypatch):
    h, b = who(client, 2); me = "usr_riya"; apart(me, b); clean(me); hh = client.get("/me", headers=h).json()["handle"]
    with SessionLocal() as db: db.query(M.FriendRequest).filter(M.FriendRequest.from_id.in_([me, b]), M.FriendRequest.to_id.in_([me, b])).delete(); db.commit()      # the demo people's own
    ask = lambda t=None, to=hh, x=riya: client.post("/friends/request", headers=x, json={"handle": to, **({"text": t} if t else {})})
    r = ask("hello"); assert r.status_code == 200      # switch off: as before, the words are not kept
    assert client.get("/friends", headers=h).json()["incoming"][0]["text"] == ""; client.post(f"/me/friend-requests/{r.json()['id']}/cancel", headers=riya)
    sw("findRequest", True); sw("hushPerson", True)
    assert ask("see www.win.example").status_code == 400 and ask("meera.com is mine").status_code == 400
    r = ask("Hi, we met at the film club"); assert r.status_code == 200
    assert next(x for x in client.get("/friends", headers=h).json()["incoming"] if x["id"] == r.json()["id"])["text"] == "Hi, we met at the film club"
    page = client.get(f"/people/{me}/hush", headers=h).json()
    assert page["request"]["text"] == "Hi, we met at the film club" and not page["friend"] and page["groups"] == [] and "followers" not in str(page) and not page["glow"]
    client.post(f"/friends/requests/{r.json()['id']}/accept", headers=h)
    with SessionLocal() as db: assert db.get(M.KV, (P.ASK_NS, f"{me}:{r.json()['id']}")) is None
    sw("hushGlowLink", True); assert client.get(f"/people/{me}/hush", headers=h).json()["glow"] is False
    parts(client, riya, glowInHush=True); page = client.get(f"/people/{me}/hush", headers=h).json(); assert page["glow"] and page["friend"] and page["since"]
    client.patch("/me/profile", headers=riya, json={"hidden": True}); apart(me, b)
    assert client.get(f"/people/{me}/hush", headers=h).status_code == 404; client.patch("/me/profile", headers=riya, json={"hidden": False}); clean(me)
    from app import user_app as UA; real = UA.limit; monkeypatch.setattr(UA, "limit", lambda db, path, *a, **k: 2 if path == "limits.friendRequestsDay" else real(db, path, *a, **k))
    assert ask(to="@nobody.here").status_code == 404
    r = ask("again"); assert r.status_code == 200; client.post(f"/me/friend-requests/{r.json()['id']}/cancel", headers=riya)
    with SessionLocal() as db: assert db.get(M.KV, (P.ASK_NS, f"{me}:{r.json()['id']}")) is None      # taken back: the words go too
    assert ask("and again").status_code == 429      # two a day here, the film club one was the first
    apart(me, b)
