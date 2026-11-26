// Checks every route at common device widths for sideways scrolling or clipped text/controls.
// Usage: node scripts/responsive-check.mjs [base]
import { chromium } from 'playwright';
import { ROUTES } from './routes.mjs';
const base = (process.argv[2] || 'http://localhost:5289').replace(/\/$/, '');
const WIDTHS = [320, 360, 390, 414, 600, 768, 820, 1024, 1280, 1440, 1920];
const b = await chromium.launch(); let bad = 0, n = 0;
for (const w of WIDTHS) {
  const ctx = await b.newContext({ viewport: { width: w, height: 900 }, isMobile: w < 768, hasTouch: w < 1024 });
  const p = await ctx.newPage();
  for (const r of ROUTES) {
    await p.goto(base + r.path, { waitUntil: 'load' }); n++;
    const issue = await p.evaluate(() => {
      const W = window.innerWidth;
      if (document.documentElement.scrollWidth > W + 1) return 'page scrolls sideways';
      const el = [...document.querySelectorAll('h1,h2,h3,p,li,a,button,label,input,select,textarea,dd,dt,summary')]
        .find(e => { const r = e.getBoundingClientRect(); return r.width > 0 && e.offsetParent !== null && (r.right > W + 1 || r.left < -1) && !e.closest('.phone,.phones,.hp,.tour'); });
      return el ? `${el.tagName}: ${(el.textContent || '').trim().slice(0, 40)}` : null;
    });
    if (issue) { bad++; console.log(`✗ ${w}px ${r.path} — ${issue}`); }
  }
  await ctx.close();
}
await b.close();
console.log(`${n} checks across ${WIDTHS.length} widths · ${bad} problems`);
process.exit(bad ? 1 : 0);
