import numpy as np
from app import studio_more as SM
from app.config_resolver import BASE
from tests.test_magic_edit import upload


def test_pure_parts():
    img = (np.random.default_rng(1).random((120, 160, 3)) * 255).astype("uint8")
    assert SM.restore(img).shape == img.shape and SM.blur_back(img).shape == img.shape
    red, blue = np.zeros((50, 50, 3), np.uint8), np.zeros((50, 50, 3), np.uint8); red[..., 2] = 255; blue[..., 0] = 255
    out = SM.collage([blue, red]); assert out.shape == (400, 800, 3) and out[10, 10, 2] == 255   # red first


def test_routes(client, riya, monkeypatch):
    from app import config; monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    assert client.get("/me/brand-kit", headers=riya).status_code == 404
    for k in ("oldPhotoFix", "photoBlur", "colourCollage", "brandKit", "postTemplate"): monkeypatch.setitem(BASE["features"], k, True)
    a, b = upload(client, riya), upload(client, riya)
    assert client.post("/studio/old-photo", headers=riya, json={"url": a}).status_code == 200
    assert client.post("/studio/blur-back", headers=riya, json={"url": a, "box": [0.1, 0.1, 0.9, 0.9]}).status_code == 200
    assert client.post("/studio/colour-collage", headers=riya, json={"urls": [a, b]}).status_code == 200
    assert client.put("/me/brand-kit", headers=riya, json={"colours": ["red"]}).status_code == 400
    assert client.put("/me/brand-kit", headers=riya, json={"colours": ["#112233"], "font": "Sans"}).json()["font"] == "Sans"
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "secret words"}).json()["id"]
    r = client.get(f"/posts/{pid}/layout", headers=riya); assert r.status_code == 200 and r.json()["kind"] == "thought" and "secret" not in str(r.json())


def test_brand_voice_is_kept_and_an_older_app_does_not_wipe_it(client, riya, monkeypatch):
    """brandVoice (27 Dec): tone and never-words sit in the kit; a PUT without them (older app) keeps them."""
    for k in ("brandKit", "brandVoice"): monkeypatch.setitem(BASE["features"], k, True)
    v = client.put("/me/brand-kit", headers=riya, json={"colours": ["#112233"], "font": "Sans", "tone": "  warm  and short ", "avoid": ["cheap", "cheap", " best ever "]}).json()
    assert v["tone"] == "warm and short" and v["avoid"] == ["cheap", "best ever"]
    v = client.put("/me/brand-kit", headers=riya, json={"colours": ["#112233"], "font": "Serif"}).json()
    assert v["font"] == "Serif" and v["tone"] == "warm and short" and v["avoid"] == ["cheap", "best ever"]
    assert client.get("/me/brand-kit", headers=riya).json()["avoid"] == ["cheap", "best ever"]
