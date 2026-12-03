"""B/24: a document goes through the virus scanner before anybody can open it; no verdict is never "clean"."""
import contextlib, socket, struct, threading
import pytest
from app import virus_scan as VS

PDF = b"%PDF-1.4\n" + b"x" * 200_000


@contextlib.contextmanager
def clamd(monkeypatch, says: bytes):
    """A scanner that speaks clamd's INSTREAM and gives one answer."""
    srv = socket.create_server(("127.0.0.1", 0)); got = []
    def run():
        with contextlib.suppress(OSError):
            while True:
                c, _ = srv.accept()
                with c, c.makefile("rb") as f:
                    assert f.read(10) == b"zINSTREAM\0"; data = b""
                    while n := struct.unpack("!I", f.read(4))[0]: data += f.read(n)
                    got.append(data); c.sendall(says)
    threading.Thread(target=run, daemon=True).start()
    monkeypatch.setenv("CLAMD_ADDR", f"127.0.0.1:{srv.getsockname()[1]}")
    try: yield got
    finally: srv.close()


def send(client, h, name="a.pdf", data=PDF):
    sid = client.post("/uploads", headers=h, json={"filename": name, "size": len(data)}).json()["uploadId"]
    assert client.put(f"/uploads/{sid}/chunk?offset=0", headers=h, content=data).status_code == 200
    return sid, client.post(f"/uploads/{sid}/complete", headers=h)


@pytest.mark.parametrize("said,out", [(b"stream: OK\0", None), (b"stream: Eicar-Test-Signature FOUND\0", "Eicar-Test-Signature")])
def test_verdicts(monkeypatch, tmp_path, said, out):
    f = tmp_path / "f"; f.write_bytes(PDF)
    with clamd(monkeypatch, said) as got: assert VS.scan(str(f)) == out and got == [PDF]


@pytest.mark.parametrize("said", [b"", b"INSTREAM size limit exceeded. ERROR\0", b"stream: OK but ERROR\0"])
def test_anything_else_is_no_verdict(monkeypatch, tmp_path, said):
    f = tmp_path / "f"; f.write_bytes(PDF)
    with clamd(monkeypatch, said), pytest.raises(VS.Unavailable): VS.scan(str(f))


def test_at_most_four_at_a_time(monkeypatch, tmp_path):
    f = tmp_path / "f"; f.write_bytes(PDF)
    with clamd(monkeypatch, b"stream: OK\0") as got:
        for _ in range(4): assert VS.SLOTS.acquire(blocking=False)
        try:
            with pytest.raises(VS.Unavailable, match="busy"): VS.scan(str(f))
        finally:
            for _ in range(4): VS.SLOTS.release()
        assert got == [] and VS.scan(str(f)) is None


def test_off_by_default(client, riya, monkeypatch):
    monkeypatch.delenv("CLAMD_ADDR", raising=False); assert VS.address() is None and send(client, riya)[1].status_code == 200


def test_found_is_refused_and_gone(client, riya, monkeypatch):
    with clamd(monkeypatch, b"stream: Bad.Pdf FOUND\0"):
        sid, r = send(client, riya); assert r.status_code == 422 and "Bad.Pdf" not in r.text
    assert client.get(f"/uploads/{sid}", headers=riya).status_code == 404


def test_scanner_down_keeps_the_upload(client, riya, monkeypatch):
    monkeypatch.setenv("CLAMD_ADDR", "127.0.0.1:1"); sid, r = send(client, riya)      # nobody listens there
    assert r.status_code == 429 and "maint" not in r.text.lower()
    with clamd(monkeypatch, b"stream: OK\0"): assert client.post(f"/uploads/{sid}/complete", headers=riya).status_code == 200


def test_above_the_limit_it_is_written_down(client, riya, monkeypatch):
    monkeypatch.setenv("CLAMD_MAX_MB", "0"); monkeypatch.setattr(VS, "scan", lambda p: 1 / 0)
    monkeypatch.setenv("CLAMD_ADDR", "127.0.0.1:1"); assert send(client, riya)[1].status_code == 200
