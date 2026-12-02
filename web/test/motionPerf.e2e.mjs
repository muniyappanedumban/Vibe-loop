// R124 motion standard, web frame check: every motion place switched ON, CPU throttled 4× (until owner test devices exist), each screen
// loaded and watched for 2 s. Fails if the median frame is over 34 ms (< ~30 fps) or more than 10% of frames are over 50 ms.
// Usage: node test/motionPerf.e2e.mjs <preview base>/ads   (needs playwright; one headless browser at a time on this machine)
import { chromium } from 'playwright'; import fs from 'node:fs';
const base = (process.argv[2] || 'http://127.0.0.1:5393/ads').replace(/\/$/, '');
const keys = JSON.parse(fs.readFileSync(new URL('../src/motion/keys.json', import.meta.url), 'utf8')).map(([k]) => k);
const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1280, height: 900 } }); const p = await ctx.newPage();
await p.addInitScript(() => { try { sessionStorage.setItem('vibeloop.adworks.token', 'demo-token'); } catch { } });
await p.route(/:8787\//, r => { const path = new URL(r.request().url()).pathname; const j = x => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(x) });
  if (path === '/app-config') return j({ features: { adsManager: true }, motion: { places: Object.fromEntries(keys.map(k => [k, true])) } });
  if (path === '/business/account') return j({ id: 'a', businessName: 'Demo', status: 'verified', wallet: 100000, at: 0, policy: { minBudget: 1, minTopup: 1, cpmRate: 1, placements: [] } });
  if (path === '/me') return j({ handle: '@d', name: 'D' });
  if (path === '/business/campaigns') return j(Array.from({ length: 12 }, (_, i) => ({ id: 'c' + i, name: 'Campaign ' + i, type: 'profile_promotion', objective: 'reach', status: i % 3 ? 'active' : 'paused', budget: 200000, spent: 50000 * (i % 4), impressions: 1000 * i, clicks: 20 * i, startAt: Date.now() - 864e5, endAt: Date.now() + 864e6, targeting: {}, placements: ['feed'], pricing: 'cpm' })));
  return j([]); });
const cdp = await ctx.newCDPSession(p); await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
let bad = 0;
for (const route of ['/', '/campaigns', '/settings', '/campaigns/new']) {
  await p.goto('about:blank'); await p.goto(base + '/#' + route, { waitUntil: 'networkidle' });
  const f = await p.evaluate(() => new Promise(res => { const t = []; let last = performance.now(); const end = last + 2000;
    const tick = now => { t.push(now - last); last = now; if (now < end) requestAnimationFrame(tick); else res(t); }; requestAnimationFrame(tick); }));
  f.sort((a, c) => a - c); const med = f[Math.floor(f.length / 2)], slow = f.filter(x => x > 50).length / f.length;
  const ok = med <= 34 && slow <= 0.10; if (!ok) bad++;
  console.log(`${ok ? 'PASS' : 'FAIL'} ${route}: ${f.length} frames, median ${med.toFixed(1)} ms, ${(slow * 100).toFixed(1)}% over 50 ms (CPU 4×, all motions ON)`);
}
await b.close(); console.log(bad ? `${bad} screen(s) too slow` : 'all passed'); process.exit(bad ? 1 : 0);
