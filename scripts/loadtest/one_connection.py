"""One plain connection for each test person (17 Dec). httpx.AsyncClient keeps one list of connections for everybody and walks through it for every
request: against an empty server that answers in 50 ms it gave 182 requests a second with 10 readers and 49 with 100, p95 6.7 s. That was the
test program, not the server, and it made every step above about 10 readers look slow. This one: 1,267 a second with 500, p95 51 ms."""
import asyncio, json, time
from urllib.parse import urlparse


class Person:
    """hdr: the headers as they go out, each line ending in CRLF. ask() gives the status code; body: a dict sent as JSON (POST)."""
    def __init__(s, host, port, hdr): s.host, s.port, s.hdr, s.r, s.w = host, port, hdr, None, None
    async def ask(s, path, con=None, body=None):
        body = json.dumps(body) if body is not None else ""
        msg = f"{'POST' if body else 'GET'} {path} HTTP/1.1\r\nHost: {s.host}:{s.port}\r\nAccept-Encoding: gzip\r\n{s.hdr}" + (f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\n" if body else "") + "\r\n" + body
        head = ""
        for last in (False, True):
            fresh = s.w is None
            if fresh: t = time.perf_counter(); s.r, s.w = await asyncio.open_connection(s.host, s.port, limit=1 << 22); con is not None and con.append((time.perf_counter() - t) * 1000)
            try:
                s.w.write(msg.encode()); head = (await s.r.readuntil(b"\r\n\r\n")).decode("latin1").lower(); break
            except (asyncio.IncompleteReadError, ConnectionError):
                s.w.close(); s.w = None      # the server closed it while the person rested: once more on a new one
                if last or fresh: raise
        code = int(head.split(" ", 2)[1])
        if "transfer-encoding: chunked" in head:
            while n := int((await s.r.readline()).split(b";")[0], 16): await s.r.readexactly(n + 2)
            await s.r.readline()
        else: await s.r.readexactly(int(head.split("content-length:")[1].split("\r\n")[0]))
        if "connection: close" in head: s.w.close(); s.w = None
        return code
    def close(s):
        if s.w: s.w.close(); s.w = None


def person(base: str, headers: dict) -> Person:
    b = urlparse(base); return Person(b.hostname, b.port or 80, "".join(f"{k}: {v}\r\n" for k, v in headers.items()))
