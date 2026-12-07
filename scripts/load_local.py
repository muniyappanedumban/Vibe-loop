#!/usr/bin/env python3
"""Closed-loop HTTP load run against a running API (local by default). Mixed signed-in reads, the way the app opens:
/bootstrap, /feed, /conv, /notices, /me. Prints per-stage throughput, p50/p95/p99, and error counts by status.

  python3 scripts/load_local.py --base http://127.0.0.1:58911 --stages 10,25,50 --secs 30
Uses the seeded demo user. Run the generator on a different machine for capacity numbers; on the same machine the
results are a ceiling-free regression check only (the generator competes for CPU).
"""
import argparse, asyncio, json, random, statistics, time
import httpx

PATHS = ["/bootstrap", "/feed?mode=fresh", "/conv", "/notices", "/me", "/feed?mode=fresh", "/me"]


async def worker(c: httpx.AsyncClient, hdr: dict, until: float, lat: list, codes: dict):
    while time.perf_counter() < until:
        p = random.choice(PATHS); t = time.perf_counter()
        try: r = await c.get(p, headers=hdr); code = r.status_code
        except Exception as e: code = type(e).__name__
        lat.append((time.perf_counter() - t) * 1000); codes[code] = codes.get(code, 0) + 1


def pct(xs, q): return round(statistics.quantiles(xs, n=100)[q - 1], 1) if len(xs) > 2 else None


async def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--base", default="http://127.0.0.1:58911"); ap.add_argument("--stages", default="10,25,50")
    ap.add_argument("--secs", type=int, default=30); ap.add_argument("--json"); a = ap.parse_args()
    async with httpx.AsyncClient(base_url=a.base, timeout=30, limits=httpx.Limits(max_connections=500)) as c:
        tok = (await c.post("/auth/login", json={"email": "riya@vibeloop.app", "password": __import__("os").environ["SEED_PASSWORD"]})).json()["token"]
        hdr = {"Authorization": f"Bearer {tok}"}
        out = []
        for vus in [int(x) for x in a.stages.split(",")]:
            lat, codes = [], {}; t0 = time.perf_counter(); until = t0 + a.secs
            await asyncio.gather(*[worker(c, hdr, until, lat, codes) for _ in range(vus)])
            dur = time.perf_counter() - t0; n = len(lat); bad = sum(v for k, v in codes.items() if not (isinstance(k, int) and k < 400))
            row = {"vus": vus, "secs": round(dur, 1), "requests": n, "rps": round(n / dur, 1), "p50": pct(lat, 50), "p95": pct(lat, 95), "p99": pct(lat, 99),
                   "errors": bad, "errorRate": round(bad / n, 4) if n else None, "codes": {str(k): v for k, v in sorted(codes.items(), key=str)}}
            out.append(row); print(json.dumps(row))
        if a.json: json.dump(out, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    asyncio.run(main())
