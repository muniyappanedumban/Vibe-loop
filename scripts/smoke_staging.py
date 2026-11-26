#!/usr/bin/env python3
"""End-to-end smoke test of the main VibeLoop API journeys against a deployed server (staging by default).

  python3 scripts/smoke_staging.py                         # https://api-staging.vibeloop.dendoadd.in
  python3 scripts/smoke_staging.py --api http://localhost:8787 --json out.json
  VL_SMOKE_PASSWORD=… python3 scripts/smoke_staging.py      # demo password if the environment changed it

Uses the demo accounts (riya@vibeloop.app as the user, admin@vibeloop.app as staff). Standard library only.
Read-only where possible; everything it creates (post, comment, reaction, chat message, push token) is removed again.
Uploaded test media has no delete API, so the 1 KB test photo stays (reported in the output).
Result per journey: PASS / FAIL / SKIP (SKIP = feature not deployed or switched off: 404/403 "Not enabled").
Exit code 0 when no journey FAILs.
"""
import argparse, json, os, struct, sys, time, uuid, urllib.request, urllib.error

DEFAULT_API = "https://api-staging.vibeloop.dendoadd.in"
USER, ADMIN = "riya@vibeloop.app", "admin@vibeloop.app"
DEMO_PASSWORD = os.environ.get("VL_SMOKE_PASSWORD", "Vibeloop2026")  # seed value (backend/app/seed.py); demo-only


class Skip(Exception): pass


class Api:
    def __init__(self, base: str): self.base = base.rstrip("/"); self.token = None
    def req(self, method: str, path: str, body=None, raw: bytes | None = None, ctype: str | None = None, auth=True):
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        h = {"Accept": "application/json", "User-Agent": "vibeloop-smoke/1"}
        if data is not None: h["Content-Type"] = ctype or "application/json"
        if auth and self.token: h["Authorization"] = f"Bearer {self.token}"
        r = urllib.request.Request(self.base + path, data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(r, timeout=30) as res: return res.status, res.read(), res.headers.get("content-type", "")
        except urllib.error.HTTPError as e: return e.code, e.read(), e.headers.get("content-type", "")
    def j(self, method: str, path: str, body=None, ok=(200, 201), **kw):
        st, b, _ = self.req(method, path, body, **kw)
        try: data = json.loads(b or b"null")
        except ValueError: data = {"raw": b[:200].decode("latin-1")}
        if st == 404 and isinstance(data, dict) and data.get("detail") in ("Not Found", None): raise Skip(f"{method} {path}: not deployed (404)")
        if st == 403 and isinstance(data, dict) and ("switched off" in str(data.get("detail", "")).lower() or "not enabled" in str(data.get("detail", "")).lower()):
            raise Skip(f"{method} {path}: switched off ({data.get('detail')})")
        if st not in ok: raise AssertionError(f"{method} {path} → {st} {str(data)[:200]}")
        return data


def login(base: str, email: str) -> Api:
    a = Api(base)
    d = a.j("POST", "/auth/login", {"email": email, "password": DEMO_PASSWORD}, auth=False)
    if not d.get("token"): raise AssertionError("login returned no token (2FA on for this account?)")
    a.token = d["token"]; return a


def jpeg_with_gps() -> bytes:
    """Tiny valid baseline JPEG (1×1) with an EXIF block carrying Orientation and a GPS marker string."""
    tiff = b"II*\x00" + struct.pack("<I", 8) + struct.pack("<H", 1) + struct.pack("<HHIHH", 0x0112, 3, 1, 1, 0) + struct.pack("<I", 0) + b"GPS-SMOKE-12.97N-77.59E"
    exif = b"Exif\x00\x00" + tiff
    app1 = b"\xff\xe1" + struct.pack(">H", len(exif) + 2) + exif
    # 1×1 greyscale JPEG body (SOI stripped), well-known minimal encoding
    body = bytes.fromhex(
        "ffdb004300080606070605080707070909080a0c140d0c0b0b0c1912130f141d1a1f1e1d1a1c1c20242e2720222c231c1c2837292c30313434341f27393d38323c2e333432"
        "ffc0000b080001000101011100ffc4001f0000010501010101010100000000000000000102030405060708090a0bffc400b5100002010303020403050504040000017d"
        "01020300041105122131410613516107227114328191a1082342b1c11552d1f02433627282090a161718191a25262728292a3435363738393a434445464748494a5354"
        "55565758595a636465666768696a737475767778797a838485868788898a92939495969798999aa2a3a4a5a6a7a8a9aab2b3b4b5b6b7b8b9bac2c3c4c5c6c7c8c9cad2"
        "d3d4d5d6d7d8d9dae1e2e3e4e5e6e7e8e9eaf1f2f3f4f5f6f7f8f9faffda0008010100003f00fbd3ffd9")
    return b"\xff\xd8" + app1 + body


def multipart(field: str, filename: str, data: bytes, ctype: str):
    bnd = "smoke" + uuid.uuid4().hex
    body = (f"--{bnd}\r\nContent-Disposition: form-data; name=\"{field}\"; filename=\"{filename}\"\r\nContent-Type: {ctype}\r\n\r\n").encode() + data + f"\r\n--{bnd}--\r\n".encode()
    return body, f"multipart/form-data; boundary={bnd}"


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--api", default=os.environ.get("VL_API", DEFAULT_API)); ap.add_argument("--json", help="write results here")
    args = ap.parse_args(); base = args.api
    results: list[dict] = []; cleanup: list = []; notes: list[str] = []
    ctx: dict = {}

    def journey(name):
        def wrap(fn):
            t0 = time.time()
            try: detail = fn() or ""; status = "PASS"
            except Skip as e: status, detail = "SKIP", str(e)
            except Exception as e: status, detail = "FAIL", f"{type(e).__name__}: {e}"
            results.append({"journey": name, "status": status, "ms": int((time.time() - t0) * 1000), "detail": str(detail)[:300]})
            print(f"{status:4}  {name:28} {int((time.time() - t0) * 1000):6} ms  {str(detail)[:140]}", flush=True)
            return fn
        return wrap

    @journey("health")
    def _():
        st, b, _ = Api(base).req("GET", "/health/ready", auth=False)
        d = json.loads(b); assert st == 200 and d.get("ok"), f"{st} {d}"; return f"db={d.get('db')} redis={d.get('redis')}"

    @journey("sign-in (user + staff)")
    def _():
        ctx["u"] = login(base, USER); ctx["a"] = login(base, ADMIN)
        ctx["me"] = ctx["u"].j("GET", "/me"); return f"user {ctx['me'].get('handle')} · staff {ctx['a'].j('GET', '/me').get('role')}"

    @journey("feed")
    def _():
        d = ctx["u"].j("GET", "/feed?mode=foryou"); items = d.get("items", d if isinstance(d, list) else [])
        return f"{len(items)} posts"

    @journey("post + comment + react")
    def _():
        u = ctx["u"]
        p = u.j("POST", "/posts", {"kind": "thought", "text": f"smoke test {uuid.uuid4().hex[:6]} — will be deleted"}); pid = p["id"]
        cleanup.append(("post", lambda: u.j("DELETE", f"/posts/{pid}", ok=(200, 204, 404))))
        u.j("POST", f"/posts/{pid}/comments", {"text": "smoke comment"})
        u.j("POST", f"/posts/{pid}/react", {"key": "heart"})
        got = u.j("GET", f"/posts/{pid}/comments"); n = len(got.get("items", got if isinstance(got, list) else []))
        assert n >= 1, "comment not listed"; return f"post {pid}, comments={n}"

    @journey("chat send (1:1)")
    def _():
        u = ctx["u"]; convs = u.j("GET", "/conv"); convs = convs.get("items", convs) if isinstance(convs, dict) else convs
        c = next((c for c in convs if not c.get("group") and not c.get("request")), None)
        if not c: raise Skip("no 1:1 conversation for the demo user")
        m = u.j("POST", f"/conv/{c['id']}/messages", {"kind": "text", "text": "smoke ping (unsent automatically)"})
        cleanup.append(("message", lambda: u.j("DELETE", f"/messages/{m['id']}", ok=(200, 204, 404, 409))))
        msgs = u.j("GET", f"/conv/{c['id']}/messages"); msgs = msgs.get("items", msgs) if isinstance(msgs, dict) else msgs
        assert any(x.get("id") == m["id"] for x in msgs), "sent message not in the thread"; return f"conv {c['id']}"

    @journey("upload + EXIF stripped")
    def _():
        u = ctx["u"]; src = jpeg_with_gps(); body, ctype = multipart("file", "smoke.jpg", src, "image/jpeg")
        st, b, _ = u.req("POST", "/media", raw=body, ctype=ctype); assert st in (200, 201), f"upload → {st} {b[:160]!r}"
        d = json.loads(b); notes.append(f"test photo {d.get('id')} stays (no media delete API)")
        st2, got, _ = u.req("GET", d["url"] if d["url"].startswith("/") else "/" + d["url"].split("/", 3)[-1])
        assert st2 == 200, f"fetch → {st2}"
        if b"GPS-SMOKE" in got: raise AssertionError("GPS/EXIF still present in the stored photo")
        return f"{len(src)} B → {len(got)} B, GPS removed"

    @journey("push token register/remove")
    def _():
        u = ctx["u"]; tok = f"ExponentPushToken[smoke-{uuid.uuid4().hex[:12]}]"
        u.j("POST", "/push/token", {"token": tok, "platform": "android", "provider": "expo"})
        u.j("DELETE", "/push/token", {"token": tok}, ok=(200, 204)); return "added + removed"

    @journey("LifeReel")
    def _():
        d = ctx["u"].j("GET", "/me/lifereel"); return f"keys: {', '.join(list(d)[:6])}"

    @journey("places search")
    def _():
        d = ctx["u"].j("GET", "/places/search?q=Coimbatore"); items = d.get("items", d if isinstance(d, list) else [])
        return f"{len(items)} results"

    @journey("orbit status")
    def _():
        d = ctx["u"].j("GET", "/orbit/status"); return f"shares={len(d.get('mine', d.get('shares', [])) or [])}"

    @journey("admin vitals")
    def _():
        d = ctx["a"].j("GET", "/admin/vitals"); return f"keys: {', '.join(list(d)[:6])}"

    @journey("ads slot (feed)")
    def _():
        chat = ctx["u"].j("GET", "/ads/slot?place=chat_list")
        assert chat.get("ad") is None, "Hush chat list must never carry an ad"
        d = ctx["u"].j("GET", "/ads/slot?place=feed")
        return f"feed ad: {'yes' if d.get('ad') else 'none'} · Hush: none"

    @journey("boosts quote")
    def _():
        d = ctx["u"].j("GET", "/boosts/quote?budget=10000"); return f"keys: {', '.join(list(d)[:6])}"

    for kind, fn in reversed(cleanup):
        try: fn()
        except Exception as e: notes.append(f"cleanup {kind} failed: {e}")
    fails = [r for r in results if r["status"] == "FAIL"]
    print(f"\n{len(results)} journeys · {sum(r['status'] == 'PASS' for r in results)} pass · {len(fails)} fail · {sum(r['status'] == 'SKIP' for r in results)} skip  ({base})")
    for n in notes: print("note:", n)
    if args.json:
        with open(args.json, "w") as f: json.dump({"api": base, "at": int(time.time()), "results": results, "notes": notes}, f, indent=2)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
