"""ONE LIST 191: link previews fetched by the server, SSRF-safe, OFF by default. No real network: the pool is a stub and
DNS is monkeypatched, so every case is deterministic."""
import contextlib, socket
import pytest
from fastapi import HTTPException
from app import link_preview as LP
from app.db import SessionLocal
from tests.test_v5 import set_features


@pytest.mark.parametrize("ip,ok", [("93.184.216.34", True), ("2606:4700::1111", True), ("10.0.0.1", False), ("172.16.5.4", False), ("192.168.1.1", False),
    ("127.0.0.1", False), ("169.254.169.254", False), ("100.64.1.1", False), ("0.0.0.0", False), ("224.0.0.1", False), ("::1", False),
    ("fc00::1", False), ("fe80::1", False), ("::ffff:127.0.0.1", False), ("::ffff:10.1.2.3", False), ("240.0.0.1", False)])
def test_only_public_addresses(ip, ok): assert LP.public_ip(ip) is ok


def _dns(monkeypatch, *ips): monkeypatch.setattr(socket, "getaddrinfo", lambda h, p, **k: [(socket.AF_INET, 1, 6, "", (ip, p)) for ip in ips])


def test_one_private_answer_refuses_the_host_and_nothing_connects(monkeypatch):
    _dns(monkeypatch, "93.184.216.34", "10.0.0.7")
    with pytest.raises(LP.Refused): LP.resolve("rebind.example", 443)
    connected = []
    monkeypatch.setattr(LP.httpcore.SyncBackend, "connect_tcp", lambda self, *a, **k: connected.append(a))
    with pytest.raises(LP.Refused): LP.CheckedBackend().connect_tcp("rebind.example", 443)
    assert connected == []                               # refused before any socket
    _dns(monkeypatch, "93.184.216.34")
    LP.CheckedBackend().connect_tcp("ok.example", 443); assert connected[0][0] == "93.184.216.34"   # connects to the checked number itself


class _Resp:
    def __init__(self, status, headers=(), body=b""): self.status, self.headers, self._b = status, list(headers), body
    def iter_stream(self):
        for i in range(0, len(self._b), 1000): yield self._b[i:i + 1000]


class Pool:
    def __init__(self, *resps): self.resps, self.urls = list(resps), []
    def stream(self, method, url, **k):
        self.urls.append(url); r = self.resps.pop(0)
        return contextlib.nullcontext(r)
    def close(self): pass


HTML = b'<html><head><title> Plain  title </title><meta property="og:title" content="Chai &amp; code"><meta property="og:description" content="About chai">' \
       b'<meta property="og:image" content="/img/c.png"><meta property="og:site_name" content="Chai Blog"></head><body>x</body></html>'
H = [(b"Content-Type", b"text/html; charset=utf-8")]


def test_reads_the_page_words_and_image_address():
    with SessionLocal() as db: out = LP.fetch(db, "https://blog.example.com/post", pool=Pool(_Resp(200, H, HTML)))
    assert out == {"title": "Chai & code", "description": "About chai", "image": "https://blog.example.com/img/c.png", "siteName": "Chai Blog",
                   "url": "https://blog.example.com/post", "domain": "blog.example.com"}
    assert LP.parse(b'<title>Only</title><meta property="og:image" content="http://x.example/a.png">', "https://a.example/")["image"] is None   # never a plain-http image


@pytest.mark.parametrize("loc,code", [(b"http://blog.example.com/", 400), (b"https://intranet.local/", 400), (b"https://10.0.0.1/", 400), (b"", 422)])
def test_every_redirect_is_checked_again(loc, code):
    with SessionLocal() as db, pytest.raises(HTTPException) as e:
        LP.fetch(db, "https://blog.example.com/", pool=Pool(_Resp(302, [(b"Location", loc)] if loc else [])))
    assert e.value.status_code == code


def test_redirects_are_capped_and_relative_ones_followed():
    p = Pool(*[_Resp(301, [(b"Location", b"/next")]) for _ in range(LP.MAX_REDIRECTS + 1)])
    with SessionLocal() as db, pytest.raises(HTTPException) as e: LP.fetch(db, "https://a.example/", pool=p)
    assert e.value.detail == "Too many redirects" and p.urls[1] == "https://a.example/next"


def test_not_html_and_too_big():
    with SessionLocal() as db, pytest.raises(HTTPException) as e: LP.fetch(db, "https://a.example/f.pdf", pool=Pool(_Resp(200, [(b"Content-Type", b"application/pdf")], b"%PDF")))
    assert e.value.status_code == 422
    big = b"<title>Big</title>" + b"x" * (LP.MAX_BYTES * 3)
    with SessionLocal() as db: assert LP.fetch(db, "https://a.example/", pool=Pool(_Resp(200, H, big)))["title"] == "Big"   # read stops at the cap


def test_off_by_default_then_cached(client, riya, admin, monkeypatch):
    assert client.get("/link-preview", params={"url": "https://a.example/"}, headers=riya).status_code == 403
    set_features(client, admin, linkPreviews=True); calls = []
    monkeypatch.setattr(LP, "fetch", lambda db, url, pool=None: calls.append(url) or {"url": url, "domain": "a.example", "title": "A", "description": None, "image": None, "siteName": None})
    for _ in range(3): r = client.get("/link-preview", params={"url": "https://a.example/"}, headers=riya); assert r.status_code == 200 and r.json()["title"] == "A"
    assert calls == ["https://a.example/"]                # fetched once, then from the cache
    monkeypatch.undo()
    r = client.get("/link-preview", params={"url": "http://a.example/"}, headers=riya); assert r.status_code == 400   # https only (clean_link)
    r = client.get("/link-preview", params={"url": "https://10.0.0.1/"}, headers=riya); assert r.status_code == 400   # IP literal refused before any fetch
