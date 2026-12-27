"""27 Dec Models and engines: staff only, one row per free model or program, present or waiting, never a paid one, nothing fetched."""


def test_staff_only(client, admin, riya):
    assert client.get("/admin/models-engines").status_code in (401, 403)
    assert client.get("/admin/models-engines", headers=riya).status_code == 403
    assert client.get("/admin/models-engines", headers=admin).status_code == 200


def test_every_row_is_free_with_licence_switch_and_waits(client, admin):
    r = client.get("/admin/models-engines", headers=admin); assert r.status_code == 200, r.text
    d = r.json(); items = d["items"]; ids = {x["id"] for x in items}
    assert d["paidOpen"] is False and d["total"] == len(items) >= 12
    assert {"whisper-small", "ffmpeg-lgpl", "voiceClone", "lipSync", "people3d", "magic-picture", "magic-change", "multilingual-e5-small", "qwen2.5:1.5b-instruct"} <= ids
    for x in items:
        assert x["free"] is True and x["licence"] and x["switch"] and x["page"] and isinstance(x["present"], bool) and isinstance(x["on"], bool), x
        assert x["present"] or x["waits"], x                      # not here: it says what it waits for
    assert "qwen2.5:3b-instruct" not in ids                         # research-only licence: never a row
    lips = next(x for x in items if x["id"] == "lipSync"); assert lips["business"] is False and lips["present"] is False and "prohibited" in lips["waits"]
    pic = next(x for x in items if x["id"] == "magic-picture"); assert pic["switch"] == "magicPicture" and "paid lock stays closed" in pic["waits"]
    assert "api.openai.com" not in r.text and "anthropic" not in r.text.lower()
    from app import feature_registry as FR
    assert {x["switch"] for x in items} <= FR._known(), {x["switch"] for x in items} - FR._known()      # every switch named is a registered one
