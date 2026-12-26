"""The LoopVib letters: one file per script, open to all, and both switches are ON for everybody."""
from app.config_resolver import BASE


def test_files_and_switches(client):
    assert BASE["features"]["loopLook"] is True and BASE["features"]["loopLetters"] is True      # owner 27 Dec: the new look is ON for everybody
    for s in ("latin", "tamil", "devanagari"):
        r = client.get(f"/text-styles/files/anek-{s}-700.ttf"); assert r.status_code == 200 and r.content[:4] == b"\x00\x01\x00\x00" and "immutable" in r.headers["cache-control"]
    assert client.get("/text-styles/files/anek-klingon-500.ttf").status_code == 404
