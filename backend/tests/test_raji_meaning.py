"""RAJI finds a person's own notes by other words for the same thing (REST_23 K). A fixed word list, no learned model; OFF by default."""
import pytest
from app import raji_meaning as RM, rji_models
from app.config_resolver import BASE
from app.rji_ai import ENGINES


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("rji", *ENGINES, "rjiTools"): monkeypatch.setitem(BASE["features"], k, True)

def hit(q, note): return RM.score(RM.asked(q), list(RM.families()), note) > 0

@pytest.mark.parametrize("q,note", [
    ("when is the bijli payment", "EB bill 1,240 to be paid by 21 December"), ("மின்சாரம் கட்டணம்", "Electricity fee, house number 4"),
    ("current bill", "EB 1240"), ("doctor", "மருத்துவமனை காலை 10 மணி"), ("गाड़ी", "Bike service at Kumar garage"), ("வீடு", "வீட்டுக்கு வாடகை 12000"),
    ("பணம்", "பணத்தை வங்கியில் கட்டு"), ("shaadi gift", "Wedding of Meena, buy a present"), ("insurence", "Insurance ends in March"), ("school fees", "College tuition fee 20000"), ("movies", "Film on Friday")])
def test_other_words_for_the_same_thing(q, note): assert hit(q, note)

@pytest.mark.parametrize("q,note", [("doctor", "EB bill 1,240"), ("dog food", "Passport is in the blue bag"), ("where is my", "Passport is in the blue bag"),
                                    ("bus", "Business plan for March"), ("cat", "Category list"), ("rent", "Parent meeting on Monday")])
def test_it_does_not_invent_a_match(q, note): assert not hit(q, note)

def test_the_word_list_is_clean():
    fams = RM.families(); assert len(fams) > 60 and all(len(f) > 1 and all(f) for f in fams)

def test_off_by_default_then_my_own_notes_only(client, riya, admin, on, monkeypatch):
    assert BASE["features"]["rajiMeaning"] is False
    ask = lambda q, h=riya: client.post("/rji/tools/research", headers=h, json={"q": q}).json()
    def note(h, **b): r = client.post("/me/notes", headers=h, json=b); assert r.status_code == 200, r.text; return r.json()["id"]
    mem = client.post("/rji/memory", headers=riya, json={"text": "EB bill 1240 due on the 21st"}).json()["id"]
    n1 = note(riya, title="Clinic", body="Dr. Kumar, 10 in the morning"); other = note(admin, title="Hospital", body="Another person's scan")
    assert ask("bijli")["yourNotes"] == []
    monkeypatch.setitem(BASE["features"], "rajiMeaning", True)
    assert mem in [x["id"] for x in ask("bijli")["yourNotes"]]
    got = [x["id"] for x in ask("which doctor")["yourNotes"]]; assert n1 in got and other not in got
    monkeypatch.setitem(BASE["features"], "rjiTools", False)
    assert client.post("/rji/tools/research", headers=riya, json={"q": "bijli"}).status_code == 404

def test_a_private_note_is_shown_to_me_and_goes_no_further(client, riya, on, monkeypatch):
    monkeypatch.setitem(BASE["features"], "rajiMeaning", True); seen = []
    monkeypatch.setattr(rji_models, "generate", lambda db, u, tier, messages, prefer="auto": seen.append(str(messages)) or {"text": "ok", "model": "stub", "source": "server"})
    r = client.post("/me/notes", headers=riya, json={"title": "Passport place", "body": "behind the zebra painting", "private": True}); assert r.status_code == 200, r.text
    client.post("/me/notes", headers=riya, json={"title": "Passport office", "body": "open till five"})
    a = client.post("/rji/tools/research", headers=riya, json={"q": "passport"}).json()
    assert any("zebra" in x["text"] for x in a["yourNotes"]) and seen and "zebra" not in "".join(seen) and "till five" in "".join(seen)
