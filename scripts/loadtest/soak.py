"""EM-24-030 long-duration stability (soak) test. Steady read traffic + WebSocket reconnects for a long time, sampled
every minute, to catch slow drift that short load tests miss: latency creeping up, errors appearing, server memory
growing without bound.

  backend/.venv/bin/python scripts/loadtest/soak.py --base http://127.0.0.1:8000 --minutes 30 --concurrency 10 \
      --server-pid <uvicorn pid>   # optional: sample server RSS (macOS/Linux `ps`)

Sign-in uses the demo password (dev/staging seed), never OTP spam. Prints one line per minute and a verdict:
  FAIL if any minute has > 1 % errors, if p95 in the last third is > 1.5x the first third, or if server RSS grows
  > 30 % between the first and last third. One generator on one machine: a stability signal, not a capacity number."""
import argparse, asyncio, json, os, statistics, subprocess, time
import httpx, websockets      # httpx: the sign-in only
from one_connection import person

def pct(xs, p): return round(sorted(xs)[min(len(xs) - 1, int(len(xs) * p))] * 1000, 1) if xs else None

def rss_mb(pid: int | None) -> float | None:
    if not pid: return None
    try: return round(int(subprocess.check_output(["ps", "-o", "rss=", "-p", str(pid)]).strip()) / 1024, 1)
    except Exception: return None

async def main(a):
    async with httpx.AsyncClient(base_url=a.base, timeout=30, limits=httpx.Limits(max_connections=a.concurrency * 2)) as c:
        if a.token: tok = a.token     # reuse one sign-in (password sign-in is rate-limited to 10 per window per IP)
        else:
            r = await c.post("/auth/login", json={"email": a.user, "password": a.password}); r.raise_for_status(); tok = r.json()["token"]
        H = {"Authorization": f"Bearer {tok}"}
        end = time.perf_counter() + a.minutes * 60
        cur = {"lat": [], "n": 0, "err": 0}
        rows = []

        async def reader():
            me = person(a.base, H)
            while time.perf_counter() < end:
                for path in ("/bootstrap", "/feed?limit=20", "/app-config", "/conv"):
                    t = time.perf_counter()
                    try: s = await asyncio.wait_for(me.ask(path), 30)
                    except Exception: s = 599; me.close()
                    cur["lat"].append(time.perf_counter() - t); cur["n"] += 1
                    if s >= 500 or s == 599: cur["err"] += 1
                await asyncio.sleep(a.pause)

        async def sock():
            url = a.base.replace("http", "ws", 1) + f"/ws?token={tok}"
            while time.perf_counter() < end:
                try:
                    async with websockets.connect(url) as w:
                        await asyncio.wait_for(w.recv(), 5); await asyncio.sleep(20)
                except Exception: cur["err"] += 1; await asyncio.sleep(2)

        async def sampler():
            minute = 0
            while time.perf_counter() < end:
                await asyncio.sleep(60); minute += 1
                lat, n, err = cur["lat"], cur["n"], cur["err"]; cur.update(lat=[], n=0, err=0)
                row = {"minute": minute, "requests": n, "p50ms": pct(lat, .5), "p95ms": pct(lat, .95), "errors": err,
                       "errorPct": round(100 * err / max(n, 1), 2), "serverRssMb": rss_mb(a.server_pid)}
                rows.append(row); print(json.dumps(row), flush=True)

        await asyncio.gather(*[reader() for _ in range(a.concurrency)], *[sock() for _ in range(max(1, a.concurrency // 5))], sampler())

    third = max(1, len(rows) // 3)
    first, last = rows[:third], rows[-third:]
    p95_first = statistics.median(r["p95ms"] for r in first if r["p95ms"]) if first else None
    p95_last = statistics.median(r["p95ms"] for r in last if r["p95ms"]) if last else None
    rss_first = [r["serverRssMb"] for r in first if r["serverRssMb"]]; rss_last = [r["serverRssMb"] for r in last if r["serverRssMb"]]
    checks = {
        "errorsUnder1PctEveryMinute": all(r["errorPct"] <= 1 for r in rows),
        "p95Stable": None if not (p95_first and p95_last) else p95_last <= 1.5 * p95_first,
        "memoryStable": None if not (rss_first and rss_last) else statistics.median(rss_last) <= 1.3 * statistics.median(rss_first),
    }
    verdict = "PASS" if all(v is not False for v in checks.values()) else "FAIL"
    print(json.dumps({"minutes": len(rows), "requests": sum(r["requests"] for r in rows), "p95FirstThirdMs": p95_first, "p95LastThirdMs": p95_last,
                      "rssFirstMb": statistics.median(rss_first) if rss_first else None, "rssLastMb": statistics.median(rss_last) if rss_last else None,
                      "checks": checks, "verdict": verdict}))
    raise SystemExit(0 if verdict == "PASS" else 1)

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--base", default="http://127.0.0.1:8000"); p.add_argument("--user", default="riya@vibeloop.app")
    p.add_argument("--password", default=os.environ.get("SEED_PASSWORD"), required="SEED_PASSWORD" not in os.environ)
    p.add_argument("--minutes", type=int, default=30); p.add_argument("--concurrency", type=int, default=10)
    p.add_argument("--pause", type=float, default=0.2); p.add_argument("--token", default=os.environ.get("VL_TOKEN")); p.add_argument("--server-pid", type=int, default=None)
    asyncio.run(main(p.parse_args()))
