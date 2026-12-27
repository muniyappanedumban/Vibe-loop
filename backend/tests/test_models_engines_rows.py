"""28 Dec (vibeloop13): the Models and engines page shows the rows the other pages knew (local files, camera packs, Indian models, voices) once each, still read-only and free."""


def test_every_free_model_and_program_has_one_row(client, admin):
    r = client.get("/admin/models-engines", headers=admin); assert r.status_code == 200, r.text
    items = r.json()["items"]; ids = [x["id"] for x in items]
    assert len(ids) == len(set(ids)), "a model or program is listed twice"
    assert {"qwen-server", "raji-wake-words", "pack-eye", "pack-far", "pack-quiet", "indian-listen", "indian-translate", "piper", "kokoro"} <= set(ids)
    assert "qwen-phone" not in ids and ids.count("whisper-small") == 1 and ids.count("ffmpeg-lgpl") == 1, "the four local files keep their one inventory row"
    assert len([x for x in items if x["group"] == "camera"]) == 12 and len([x for x in items if x["group"] == "indian"]) == 4 and len([x for x in items if x["group"] == "voices"]) == 2
    for x in items:
        assert x["free"] is True and x["licence"] and x["switch"] and x["page"] and isinstance(x["present"], bool) and isinstance(x["on"], bool), x
        assert x["present"] or x["waits"], x
    far = next(x for x in items if x["id"] == "pack-far"); assert far["switch"] == "farBlur" and far["place"] == "server" and "MB" in far["size"]
    wake = next(x for x in items if x["id"] == "raji-wake-words"); assert wake["place"] == "phone" and "rjiWakeWord" in wake["switches"]
    assert "api.openai.com" not in r.text and "anthropic" not in r.text.lower()
