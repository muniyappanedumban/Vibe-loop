"""What people write for others can be reported, by who may see it, and staff can take it away."""
import pytest
from app import models as M
from app.addons import routes_addons_b3 as B3, routes_addons_b4 as B4, routes_addons_b10 as B10, routes_addons_b13 as B13
from app.db import SessionLocal
from app.report_items import ITEMS
from tests.conftest import login

def put(*rows):
    with SessionLocal() as db:
        for r in rows: db.add(r); db.flush()
        db.commit()
def get(m, i):
    with SessionLocal() as db: return db.get(m, i)
def block(a, b): put(M.Edge(user_id=a, kind="block", target=b))

@pytest.fixture()
def say(client):
    def f(who, i, kind="item"):
        r = client.post("/speakup", headers=login(client, f"{who}@demo.vibeloop.app"), json={"category": "harassment", "targetType": kind, "targetId": i, "details": "please look at this"})
        return r if r.status_code == 200 else r.status_code
    return f
def target(client, admin, r): return client.get(f"/admin/speakup/{r.json()['id']}", headers=admin).json()["target"]
def take_away(client, admin, r): x = client.patch(f"/admin/speakup/{r.json()['id']}", headers=admin, json={"action": "remove_content"}); assert x.status_code == 200, x.text


def test_the_table_names_real_columns():
    for k, (_, m, writer, words, _, emptied) in ITEMS.items():
        assert len(k) <= 19 and {writer, *words.split(), *([emptied] if emptied else [])} <= set(m.__table__.columns.keys()), k


def test_not_ones_own_and_nothing_that_is_not_there(client, admin, say):
    put(B4.B4Gem(id="ri_o", user_id="u2", name="Cafe", area="Hebbal", category="food", why="mean words"))
    assert say("u2", "gem:ri_o") == 404 and say("u3", "gem:nope") == 404 and say("u3", "nope:ri_o") == 404 and say("u3", "gem") == 404
    r = say("u3", "gem:ri_o"); t = target(client, admin, r)
    assert "mean words" in t["label"] and t["userId"] == "u2" and "mean words" not in r.text


def test_a_hood_message_only_by_its_members(client, admin, say):
    put(M.Town(id="ri_t", name="Hood", owner_id="u6"), M.TownChannel(id="ri_ch", town_id="ri_t", name="all"), M.TownMember(town_id="ri_t", user_id="u3"), M.TownMessage(id="ri_m", channel_id="ri_ch", sender="u2", text="mean words"))
    assert say("u4", "hoodmsg:ri_m") == 404
    take_away(client, admin, say("u3", "hoodmsg:ri_m")); assert get(M.TownMessage, "ri_m") is None


def test_the_boards_and_a_block(client, admin, say):
    put(B4.B4Gem(id="ri_g", user_id="u2", name="Cafe", area="Hebbal", category="food", why="mean words"),
        B13.B13Question(id="ri_q", user_id="u3", title="Where?"), B13.B13Answer(id="ri_a", question_id="ri_q", user_id="u2", text="mean words"))
    with SessionLocal() as db: db.get(B13.B13Question, "ri_q").best_answer_id = "ri_a"; db.commit()
    take_away(client, admin, say("u3", "gem:ri_g")); assert get(B4.B4Gem, "ri_g") is None
    r = say("u3", "answer:ri_a"); block("u2", "u4"); assert say("u4", "answer:ri_a") == 404
    take_away(client, admin, r); assert get(B13.B13Answer, "ri_a") is None and get(B13.B13Question, "ri_q").best_answer_id is None


def test_a_request_only_by_who_got_it_also_after_a_block(client, admin, say):
    put(B3.SkillListing(id="ri_s", user_id="u3", teach="art", learn="yoga"), B3.SwapRequest(id="ri_w", listing_id="ri_s", from_id="u2", to_id="u3", message="mean words")); block("u3", "u2")
    assert say("u4", "swap:ri_w") == 404
    take_away(client, admin, say("u3", "swap:ri_w")); assert get(B3.SwapRequest, "ri_w").message == "Removed"


def test_one_line_of_a_relay(client, admin, say):
    put(B10.B10Relay(id="ri_y", owner_id="u1", title="Story", max_links=5), B10.B10RelayLink(id="ri_l", relay_id="ri_y", user_id="u2", position=1, line="mean words"))
    take_away(client, admin, say("u3", "relayline:ri_l")); assert get(B10.B10RelayLink, "ri_l").line == "Removed"


def test_a_nameless_question_stays_nameless_for_who_got_it(client, admin, say):
    put(B3.AskQuestion(id="ri_k", owner_id="u3", asker_id="u2", anon=True, text="mean words"))
    assert say("u4", "ri_k", "ask") == 404 and say("u2", "ri_k", "ask") == 404
    r = say("u3", "ri_k", "ask"); assert "u2" not in r.text.replace(r.json()["id"], "") and target(client, admin, r)["userId"] == "u2"
    take_away(client, admin, r); assert get(B3.AskQuestion, "ri_k") is None


def test_a_service_of_a_profile(client, admin, say):
    with SessionLocal() as db: h = db.get(M.User, "u2").handle.lstrip("@")
    put(M.KV(ns="pro_services", key="u2", value={"items": [{"id": "svc_1", "title": "Coaching", "description": "mean words", "active": True}, {"id": "svc_2", "title": "Other", "active": True}]}))
    assert say("u2", f"{h}:svc_1", "service") == 404 and say("u3", f"{h}:svc_9", "service") == 404
    take_away(client, admin, say("u3", f"{h}:svc_1", "service")); assert [x["id"] for x in get(M.KV, ("pro_services", "u2")).value["items"]] == ["svc_2"]


def test_no_push_from_somebody_muted(client, monkeypatch):
    from app import push
    from app.content_prefs import ContentPref
    put(M.PushToken(token="t_mute", user_id="u3", platform="android", provider="expo"), ContentPref(user_id="u3", module="glow", kind="mute", target_type="author", target="u2", scope="notifications"))
    from app import content_prefs
    asked = []; real = content_prefs.muted_author; monkeypatch.setattr(content_prefs, "muted_author", lambda p, a, s: asked.append((a, r := real(p, a, s))) or r)
    from app import session_end; monkeypatch.setattr(session_end, "live", lambda db, u: [db.get(M.PushToken, "t_mute")])
    monkeypatch.setattr(push, "SessionLocal", SessionLocal)
    assert push._send("u3", "comment", "New comment", "hi", {}, by="u2") == "none" and asked == [("u2", True)]
