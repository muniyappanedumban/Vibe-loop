"""RAJI knows where a person's own switches for the send effects and the mood set are (vibeloop8, 28 Dec): app steps, no model."""
import json, os
from app.raji_basics import how_to

HERE = os.path.dirname(__file__)


def test_raji_sends_people_to_their_own_effects_and_mood_switches():
    for q in ("how do i turn off effects", "How can I stop the effects people send me", "raji, how to switch off message effects in chats"):
        a = how_to(q); assert a and a["open"] == "HushChats" and "Play effects sent to me" in a["say"], q
    for q in ("how do i turn off mood emoji", "how to hide the mood emoji in chats", "how do I disable mood tabs"):
        a = how_to(q); assert a and a["open"] == "HushChats" and "Mood emoji" in a["say"], q
    assert how_to("how do i send an effect") is None       # sending has its own card; this answer is only about turning them off


def test_the_plain_lines_of_both_switches_name_the_persons_own_switch():
    d = json.load(open(os.path.join(HERE, "..", "app", "data", "switch_lines.json"), encoding="utf-8"))
    for k in ("chatSendFx", "chatMoodSet"): assert "Hush settings, Chats" in d[k]["line"], k
