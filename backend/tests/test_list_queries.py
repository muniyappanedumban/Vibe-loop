"""Lists ask the database a fixed number of questions, however many rows they show (a row nobody holds is forgotten by SQLAlchemy and asked for again)."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.test_conv_list_perf import count_queries, person

N = 8


def flat(client, h, url, add, shown):
    """As many questions with N more rows as with a few."""
    add(0, 2); client.get(url, headers=h); r = client.get(url, headers=h); assert r.status_code == 200, r.text
    few = count_queries(lambda: client.get(url, headers=h)); add(2, 2 + N); client.get(url, headers=h)
    r = client.get(url, headers=h); assert shown(r.json()) >= 2 + N, r.text[:300]
    many = count_queries(lambda: client.get(url, headers=h)); assert many == few, (url, few, many)


def rows(make):
    def add(a, b):
        with SessionLocal() as db:
            for i in range(a, b): db.add_all(make(i))
            db.commit()
    return add


@pytest.fixture
def people(client):
    for i in range(2 + N): person(f"usr_lq{i}")


def test_hoods(client, riya, people):
    def make(i): return [M.Town(id=f"town_lq{i}", name=f"Lq {i}", open=True, owner_id=f"usr_lq{i}", at=1 + i)]
    flat(client, riya, "/towns", rows(make), lambda r: sum(x["id"].startswith("town_lq") for x in r))
    with SessionLocal() as db:
        db.add_all([M.TownMember(town_id="town_lq0", user_id="usr_lq0", role="owner"), M.TownMember(town_id="town_lq0", user_id="usr_lq1", role="member"), M.TownJoinRequest(town_id="town_lq0", user_id="usr_riya"),
                    M.TownChannel(town_id="town_lq0", name="b"), M.TownChannel(town_id="town_lq0", name="a"), *[M.TownBoard(town_id="town_lq0", text=f"n{i}", at=i) for i in range(25)]]); db.commit()
    t = next(x for x in client.get("/towns", headers=riya).json() if x["id"] == "town_lq0")
    assert (t["members"], t["role"], t["requested"], t["pending"], [c["name"] for c in t["channels"]]) == (2, None, True, None, ["a", "b"])
    assert [b["text"] for b in t["board"]] == [f"n{i}" for i in range(24, 4, -1)]
    assert client.get("/towns/town_lq0", headers=riya).json() == t


def test_moods(client, riya, people):
    def make(i): return [M.Status(id=f"st_lq{i}", user_id=f"usr_lq{i}", kind="text", text=f"lq {i}", audience="public")]
    flat(client, riya, "/status?limit=100", rows(make), lambda r: sum(x["id"].startswith("st_lq") for x in r))


def test_comments_and_feed(client, riya, people):
    def posts(i):
        return [M.MediaFile(id=f"mf_lq{i}", owner_id=f"usr_lq{i}", kind="image", mime="image/jpeg", size=1, name="a.jpg", public=True),
                M.Post(id=f"post_lq{i}", author_id=f"usr_lq{i}", kind="photo", text=f"lq {i}", media_url=f"/media/mf_lq{i}.jpg", audience="public", at=M.now_ms() + 1000 + i)]
    flat(client, riya, "/users/usr_lq0/posts", rows(lambda i: [M.MediaFile(id=f"mf_lqa{i}", owner_id="usr_lq0", kind="image", mime="image/jpeg", size=1, name="a.jpg", public=True),
         M.Post(id=f"post_lqa{i}", author_id="usr_lq0", kind="photo", text="x", media_url=f"/media/mf_lqa{i}.jpg", audience="public")]), lambda r: len(r["items"]))
    rows(posts)(0, 2 + N)
    flat(client, riya, "/posts/post_lq0/comments", rows(lambda i: [M.Comment(post_id="post_lq0", by=f"usr_lq{i}", text="hi")]), lambda r: len(r["items"]))
