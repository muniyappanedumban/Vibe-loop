"""What a model may learn from or read: nothing of somebody under 18 or with AI features off. A voice note's text follows the rules of the note."""
import json
import pytest
from app import ai, ai_abuse, ai_spam, assistant, captions, models as M, render, speech
from app.config_resolver import BASE
from app.db import SessionLocal

ADULT, TEEN, OFF = "ag_adult", "ag_teen", "ag_off"


@pytest.fixture
def people(client):
    with SessionLocal() as db:
        for i, p, s in ((ADULT, {"birthDate": "1990-01-01"}, {}), (TEEN, {"teen": True}, {}), (OFF, {"birthDate": "1990-01-01"}, {"aiEnabled": False})):
            db.merge(M.User(id=i, email=f"{i}@x.test", handle=i, name=i, password_hash="x", profile=p, settings=s))
        db.commit()
    yield
    with SessionLocal() as db:
        for t, c in ((M.ChatMsg, M.ChatMsg.conv_id == "cv_ag"), (M.Conv, M.Conv.id == "cv_ag"), (M.Comment, M.Comment.post_id == "p-ag"), (M.Post, M.Post.id == "p-ag"),
                     (M.KV, M.KV.key.like("asc_ag%")), (M.User, M.User.id.in_([ADULT, TEEN, OFF]))): db.query(t).filter(c).delete(synchronize_session=False)
        db.commit()


def test_who_agrees(people):
    with SessionLocal() as db: assert ai.agreeing(db, [ADULT, TEEN, OFF, "gone"]) == {ADULT}


@pytest.mark.parametrize("mod", [ai_spam, ai_abuse])
def test_comments_of_teens_and_of_people_with_ai_off_never_train(people, mod):
    with SessionLocal() as db:
        db.add(M.Post(id="p-ag", author_id=ADULT, kind="text", text="x", audience="public")); db.flush()
        for i in (ADULT, TEEN, OFF): db.add(M.Comment(id=f"c-{i}", post_id="p-ag", by=i, text=f"words of {i}", at=1))
        db.commit(); a, b = mod.build(db)
    said = json.dumps([a, b]); assert f"words of {ADULT}" in said and TEEN not in said and OFF not in said


def note(sender=ADULT, **kw):
    with SessionLocal() as db:
        if not db.get(M.Conv, "cv_ag"): db.add(M.Conv(id="cv_ag", group=False, members=[ADULT, TEEN, OFF], state={})); db.flush()
        m = M.ChatMsg(conv_id="cv_ag", sender=sender, kind="voice", text="Voice note", attachment={"url": "/media/x.m4a"}, **kw); db.add(m); db.commit(); return m.id


def ask(mid, who=OFF):
    with SessionLocal() as db:
        try: return speech.transcript(mid, db.get(M.User, who), db)
        except Exception as e: return getattr(e, "status_code", repr(e))


@pytest.fixture
def ears(people, monkeypatch):
    monkeypatch.setitem(BASE["features"], "voiceTranscripts", True)
    monkeypatch.setattr("app.realtime.feature", lambda db, u, f: True); monkeypatch.setattr(render, "FFMPEG", "ffmpeg"); monkeypatch.setattr(render, "path_of", lambda u: "x"); monkeypatch.setattr(render, "release", lambda p: None)
    monkeypatch.setattr(captions, "capable", lambda: True); monkeypatch.setattr(captions, "whisper_bin", lambda: "whisper"); monkeypatch.setattr(captions, "whisper_model", lambda: "m")
    runs = []
    def run(cmd, **kw):
        if cmd[0] != "whisper": return
        runs.append(1)
        with open(cmd[cmd.index("-of") + 1] + ".json", "w") as f: json.dump({"transcription": [{"text": " hello", "offsets": {"from": 0, "to": 9}}]}, f)
    monkeypatch.setattr(speech.subprocess, "run", run); return runs


def test_the_text_lives_and_goes_with_the_note(ears):
    mid = note(); assert ask(mid)["text"] == "hello" and ask(mid)["text"] == "hello" and len(ears) == 1
    with SessionLocal() as db:
        m = db.get(M.ChatMsg, mid); assert m.meta["said"]["text"] == "hello"
        m.deleted = True; db.commit(); assert m.meta is None
    assert ask(mid) == 404


def test_notes_that_are_never_read(ears, monkeypatch):
    far = M.now_ms() + 9_000_000
    assert ask(note(TEEN)) == 403 and ask(note(OFF), ADULT) == 403
    assert ask(note(enc={"v": 1})) == 404 and ask(note(expires_at=1)) == 404 and ask(note(send_at=far)) == 404
    from app import private_chats
    monkeypatch.setattr(private_chats, "shut", lambda db, u, c: True)
    assert ask(note()) == 423 and not ears


@pytest.mark.parametrize("text,kind", [("how do I delete my personal data", "help"), ("can I talk to a person", "human"), ("my tickets", "ticket"), ("where is SU-1042", "ticket"), ("management tools", "help")])
def test_saathi_hears_whole_words(text, kind): assert assistant.intent(text) == kind


def test_only_old_talks_are_removed(people):
    with SessionLocal() as db:
        for k, at in (("asc_ag1", 1), ("asc_ag2", M.now_ms())): db.add(M.KV(ns="assistantConv", key=k, value={"user": ADULT, "at": at, "messages": [], "module": "glow", "lang": "en"}))
        db.commit(); assert assistant.purge(db) >= 1
        assert [x["id"] for x in assistant.mine(db.get(M.User, ADULT), db)] == ["asc_ag2"]
        assert assistant.delete_all(db.get(M.User, ADULT), db) == {"deleted": 1}
