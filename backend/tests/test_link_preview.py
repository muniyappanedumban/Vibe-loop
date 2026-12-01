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


def test_reads_the_page_words_and_image_address(client):
    with SessionLocal() as db: out = LP.fetch(db, "https://blog.example.com/post", pool=Pool(_Resp(200, H, HTML)))
    assert out == {"title": "Chai & code", "description": "About chai", "image": "https://blog.example.com/img/c.png", "siteName": "Chai Blog",
                   "url": "https://blog.example.com/post", "domain": "blog.example.com"}
    assert LP.parse(b'<title>Only</title><meta property="og:image" content="http://x.example/a.png">', "https://a.example/")["image"] is None   # never a plain-http image


@pytest.mark.parametrize("loc,code", [(b"http://blog.example.com/", 400), (b"https://intranet.local/", 400), (b"https://10.0.0.1/", 400), (b"", 422)])
def test_every_redirect_is_checked_again(client, loc, code):
    with SessionLocal() as db, pytest.raises(HTTPException) as e:
        LP.fetch(db, "https://blog.example.com/", pool=Pool(_Resp(302, [(b"Location", loc)] if loc else [])))
    assert e.value.status_code == code


def test_redirects_are_capped_and_relative_ones_followed(client):
    p = Pool(*[_Resp(301, [(b"Location", b"/next")]) for _ in range(LP.MAX_REDIRECTS + 1)])
    with SessionLocal() as db, pytest.raises(HTTPException) as e: LP.fetch(db, "https://a.example/", pool=p)
    assert e.value.detail == "Too many redirects" and p.urls[1] == "https://a.example/next"


def test_not_html_and_too_big(client):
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


@pytest.mark.parametrize("url", ["https://a.example:8443/", "https://a.example:22/", "https://a.example:6379/x"])
def test_only_web_ports_even_after_a_redirect(client, url):           # vibeloop3 LK1: no port probing through us
    with SessionLocal() as db, pytest.raises(HTTPException) as e: LP.fetch(db, url, pool=Pool())
    assert e.value.status_code == 400
    with SessionLocal() as db, pytest.raises(HTTPException) as e: LP.fetch(db, "https://a.example/", pool=Pool(_Resp(302, [(b"Location", url.encode())])))
    assert e.value.status_code == 400
    with pytest.raises(LP.Refused): LP.CheckedBackend().connect_tcp("a.example", 8443)


def test_cache_key_and_charset_and_slow_pages(client, riya, admin, monkeypatch):
    assert LP.norm("https://A.Example/x#one") == LP.norm("https://a.example/x#two") == "https://a.example/x"
    assert LP.parse("<title>Café</title>".encode("latin-1"), "https://a.example/", "iso8859-1")["title"] == "Café"
    assert LP._charset("text/html; charset=ISO-8859-1") == "iso8859-1" and LP._charset("text/html") == "utf-8" and LP._charset("text/html; charset=nope") == "utf-8"
    set_features(client, admin, linkPreviews=True)
    monkeypatch.setattr(LP, "fetch", lambda db, url, pool=None: (_ for _ in ()).throw(HTTPException(422, "That page took too long")))
    client.get("/link-preview", params={"url": "https://slow.example/"}, headers=riya)
    with SessionLocal() as db:
        import hashlib
        v = db.get(LP.M.KV, (LP.NS, hashlib.sha256(b"https://slow.example/").hexdigest()[:40])).value
        assert v["until"] - LP.M.now_ms() <= LP.SLOW_TTL_MS               # a slow page is tried again within a minute


def test_cache_stays_bounded(client, monkeypatch):
    monkeypatch.setattr(LP, "KEEP_ROWS", 3)
    with SessionLocal() as db:
        for i in range(6): db.add(LP.M.KV(ns=LP.NS, key=f"old{i}", value={"until": 1}))
        db.commit(); LP.prune(db, LP.M.now_ms()); db.commit()
        from sqlalchemy import select, func
        assert db.scalar(select(func.count()).select_from(LP.M.KV).where(LP.M.KV.ns == LP.NS)) == 0
