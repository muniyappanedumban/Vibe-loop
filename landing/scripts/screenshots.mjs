// Capture full-page screenshots of every public route at mobile / tablet / desktop sizes.
// Usage: node scripts/screenshots.mjs --base http://localhost:5289 --label after [--routes /,/features]
// Files: evidence/<label>/<route>__<viewport>__<label>__<timestamp>.png plus manifest.json (route, viewport,
// timestamp, base URL, build label, HTTP status, console errors, horizontal overflow).
import { chromium } from 'playwright';
import { mkdirSync, writeFileSync, existsSync, readFileSync } from 'node:fs';
import { execSync } from 'node:child_process';
import { ROUTES } from './routes.mjs';

const arg = (k, d) => { const i = process.argv.indexOf(`--${k}`); return i > -1 ? process.argv[i + 1] : d; };
const base = arg('base', 'http://localhost:5289').replace(/\/$/, '');
const label = arg('label', 'after');
const routes = (arg('routes', '') || ROUTES.map(r => r.path).join(',')).split(',');
const VIEWPORTS = [
  { name: 'mobile', width: 390, height: 844, isMobile: true, hasTouch: true, deviceScaleFactor: 2 },
  { name: 'tablet', width: 820, height: 1180, isMobile: true, hasTouch: true, deviceScaleFactor: 1 },
  { name: 'desktop', width: 1440, height: 900, deviceScaleFactor: 1 },
];
const stamp = new Date().toISOString().replace(/[-:]/g, '').replace(/\..+/, '').replace('T', '-');
let build = 'no-build-info';
try { build = existsSync('dist/build.json') ? JSON.parse(readFileSync('dist/build.json', 'utf8')).id : build; } catch { /* keep default */ }
try { build = build === 'no-build-info' ? execSync('git rev-parse --short HEAD', { stdio: ['ignore', 'pipe', 'ignore'] }).toString().trim() : build; } catch { /* not a git repo */ }

const out = `evidence/${label}`;
mkdirSync(out, { recursive: true });
const browser = await chromium.launch();
const manifest = [];
for (const vp of VIEWPORTS) {
  const ctx = await browser.newContext({ viewport: { width: vp.width, height: vp.height }, isMobile: vp.isMobile, hasTouch: vp.hasTouch, deviceScaleFactor: vp.deviceScaleFactor, reducedMotion: 'reduce' });
  for (const route of routes) {
    const page = await ctx.newPage();
    const errors = [];
    page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
    page.on('pageerror', e => errors.push(String(e)));
    let status = null;
    try {
      const res = await page.goto(base + route, { waitUntil: 'networkidle', timeout: 30000 });
      status = res ? res.status() : null;
      // Scroll through the page so lazy-loaded images load before the full-page capture.
      await page.evaluate(async () => { for (let y = 0; y < document.body.scrollHeight; y += 600) { window.scrollTo(0, y); await new Promise(r => setTimeout(r, 60)); } window.scrollTo(0, 0); });
      await page.waitForLoadState('networkidle');
      await page.waitForTimeout(300);
    } catch (e) { errors.push('navigation: ' + e.message.split('\n')[0]); }
    // Overflow = page scrolls sideways, or any text/control is cut off at the viewport edge (body uses overflow-x: clip,
    // so scrollWidth alone would hide clipped text).
    const overflow = await page.evaluate(() => {
      const W = window.innerWidth;
      if (document.documentElement.scrollWidth > W + 1) return 'page';
      const bad = [...document.querySelectorAll('h1,h2,h3,p,li,a,button,label,input,select,textarea,summary,dd,dt')]
        .filter(el => { const r = el.getBoundingClientRect(); return r.width > 0 && el.offsetParent !== null && (r.right > W + 1 || r.left < -1) && !el.closest('.phone,.phones,.hp,.tour'); })
        .map(el => el.tagName.toLowerCase() + ':' + (el.textContent || '').trim().slice(0, 30));
      return bad.length ? bad.slice(0, 5).join(' | ') : false;
    }).catch(() => null);
    const slug = route === '/' ? 'home' : route.replace(/^\//, '').replace(/\//g, '_');
    const file = `${out}/${slug}__${vp.name}-${vp.width}x${vp.height}__${label}__${stamp}.png`;
    await page.screenshot({ path: file, fullPage: true }).catch(e => errors.push('screenshot: ' + e.message));
    manifest.push({ route, url: base + route, viewport: `${vp.name} ${vp.width}x${vp.height}`, label, build, timestamp: new Date().toISOString(), status, overflow, consoleErrors: errors, file });
    console.log(`${status ?? 'ERR'} ${vp.name.padEnd(7)} ${route}${overflow ? '  OVERFLOW' : ''}${errors.length ? `  errors:${errors.length}` : ''}`);
    await page.close();
  }
  await ctx.close();
}
await browser.close();
writeFileSync(`${out}/manifest.json`, JSON.stringify({ base, label, build, capturedAt: new Date().toISOString(), shots: manifest }, null, 2));
const bad = manifest.filter(m => m.overflow || m.consoleErrors.length || (m.status && m.status >= 400));
console.log(`\n${manifest.length} screenshots → ${out}/  ·  ${bad.length} with overflow/errors/HTTP>=400`);
