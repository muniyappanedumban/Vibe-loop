#!/usr/bin/env python3
"""Closed-loop HTTP load run against a running API (local by default). Mixed signed-in reads, the way the app opens:
/bootstrap, /feed, /conv, /notices, /me. Prints per-stage throughput, p50/p95/p99, and error counts by status.

  python3 scripts/load_local.py --base http://127.0.0.1:58911 --stages 10,25,50 --secs 30
Uses the seeded demo user. Run the generator on a different machine for capacity numbers; on the same machine the
results are a ceiling-free regression check only (the generator competes for CPU).
Many people: --tokens <file of backend/scripts/load_people.py> gives every virtual user another person, --paths the
addresses to ask, --raji asks RAJI instead (only what it answers by its own rules), --each asks them one after the other instead of mixed, --pause seconds of rest between two requests.
"""
import argparse, asyncio, json, random, statistics, time
import httpx      # the sign-in only
__import__("sys").path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "loadtest"))
from one_connection import person  # noqa: E402

PATHS = ["/bootstrap", "/feed?mode=fresh", "/conv", "/notices", "/me", "/feed?mode=fresh", "/me"]
RAJI = ["hello", "what is LoopVib", "how do I change my password", "where can I see my orders", "how do I block somebody", "what can you do"]


async def worker(base: str, hdr: dict, until: float, lat: list, codes: dict, paths: list = PATHS, pause: float = 0):
    me = person(base, hdr)
    if pause: await asyncio.sleep(random.random() * pause)
    while time.perf_counter() < until:
        p = random.choice(paths); t = time.perf_counter()
        try: code = await asyncio.wait_for(me.ask(p, body={"text": random.choice(RAJI)} if p == "/raji/ask" else None), 60)
        except Exception as e: code = type(e).__name__; me.close()
        lat.append((time.perf_counter() - t) * 1000); codes[code] = codes.get(code, 0) + 1
        if pause: await asyncio.sleep(pause * (.5 + random.random()))
    me.close()


def pct(xs, q): return round(statistics.quantiles(xs, n=100)[q - 1], 1) if len(xs) > 2 else None


async def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--base", default="http://127.0.0.1:58911"); ap.add_argument("--stages", default="10,25,50")
    ap.add_argument("--secs", type=int, default=30); ap.add_argument("--json")
    ap.add_argument("--tokens"); ap.add_argument("--paths", default=",".join(PATHS)); ap.add_argument("--each", action="store_true"); ap.add_argument("--raji", action="store_true"); ap.add_argument("--pause", type=float, default=0); a = ap.parse_args()
    async with httpx.AsyncClient(base_url=a.base, timeout=30, limits=httpx.Limits(max_connections=2000)) as c:
        if a.tokens: toks = json.load(open(a.tokens)); random.shuffle(toks)
        else: toks = [(await c.post("/auth/login", json={"email": "riya@vibeloop.app", "password": __import__("os").environ["SEED_PASSWORD"]})).json()["token"]]
        hdrs = [{"Authorization": f"Bearer {t}", "X-Forwarded-For": f"10.{i >> 16 & 255}.{i >> 8 & 255}.{i & 255}"} for i, t in enumerate(toks)]; paths = ["/raji/ask"] if a.raji else a.paths.split(",")
        out = []
        for vus, ps in [(int(x), p) for p in ([[p] for p in dict.fromkeys(paths)] if a.each else [paths]) for x in a.stages.split(",")]:
            lat, codes = [], {}; t0 = time.perf_counter(); until = t0 + a.secs
            await asyncio.gather(*[worker(a.base, hdrs[k % len(hdrs)], until, lat, codes, ps, a.pause) for k in range(vus)])
            dur = time.perf_counter() - t0; n = len(lat); bad = sum(v for k, v in codes.items() if not (isinstance(k, int) and k < 400))
            row = {**({"path": ps[0]} if a.each else {}), "vus": vus, "load": round(__import__("os").getloadavg()[0], 1), "secs": round(dur, 1), "requests": n, "rps": round(n / dur, 1), "p50": pct(lat, 50), "p95": pct(lat, 95), "p99": pct(lat, 99),
                   "errors": bad, "errorRate": round(bad / n, 4) if n else None, "codes": {str(k): v for k, v in sorted(codes.items(), key=str)}}
            out.append(row); print(json.dumps(row))
        if a.json: json.dump(out, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    asyncio.run(main())
