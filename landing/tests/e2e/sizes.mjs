// Every page at 320, 360, 768 and 1280 px: nothing sticks out sideways, no words are cut off or run out of their box, every button and link does
// something, every picture loads, and controls are big enough for a thumb. Against the BUILT site (npm run build && npm run preview).
// Usage: node tests/e2e/sizes.mjs [baseUrl] [/one/page ...]      CHROME=chrome uses the installed Chrome instead of Playwright's own.
// BROWSER=firefox or webkit (Safari's engine, and every browser on an iPhone) opens it there; Chrome's engine is Edge and Android too.
import { chromium, firefox, webkit } from 'playwright';
import { ROUTES } from '../../scripts/routes.mjs';

const [first, ...rest] = process.argv.slice(2);
const base = (first || 'http://localhost:5289').replace(/\/$/, '');
const paths = [...(rest.length ? rest : ROUTES.map(r => r.path)), ...(rest.length ? [] : ['/definitely-missing'])];
const WIDTHS = [360, 320, 768, 1280];
const TOGETHER = 3;

/** Runs inside the page. Returns one short line per fault. */
function look() {
  const out = new Set(); const W = document.documentElement.clientWidth; const phone = W < 500;
  const name = el => { const c = typeof el.className === 'string' && el.className ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.') : ''; const t = (el.innerText || el.getAttribute('aria-label') || '').trim().replace(/\s+/g, ' ').slice(0, 32); return `${el.tagName.toLowerCase()}${c}${t ? ` "${t}"` : ''}`; };
  const over = document.documentElement.scrollWidth - W;
  if (over > 1) out.add(`page is ${over}px wider than the screen`);
  const shown = el => el.checkVisibility({ opacityProperty: true, visibilityProperty: true, contentVisibilityAuto: true }) && !el.closest('[aria-hidden="true"], .sr-only, .visually-hidden, .skip-link');
  const cuts = el => { for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) if (/auto|scroll|hidden|clip/.test(getComputedStyle(p).overflowX)) return p; return null; };
  const clear = c => /rgba\(\d+, \d+, \d+, 0\)|transparent/.test(c);
  for (const el of document.querySelectorAll('body *')) {
    if (el.closest('svg') && el.tagName !== 'svg') continue;
    if (!shown(el)) continue;
    const r = el.getBoundingClientRect(); if (r.width < 1 || r.height < 1) continue;
    const cs = getComputedStyle(el);
    if ((r.right > W + 1 || r.left < -1) && !cuts(el)) out.add(`${name(el)} sticks out of the screen (${Math.round(r.left)} to ${Math.round(r.right)} of ${W})`);
    const words = [...el.childNodes].filter(n => n.nodeType === 3 && n.textContent.trim());
    if (words.length) {
      if (/hidden|clip/.test(cs.overflowX) && el.scrollWidth > el.clientWidth + 1) out.add(`${name(el)} words cut off at the side`);
      if (/hidden|clip/.test(cs.overflowY) && el.scrollHeight > el.clientHeight + 3) out.add(`${name(el)} words cut off at the bottom`);
      let box = el; while (box && box !== document.body) { const b = getComputedStyle(box); if (!clear(b.backgroundColor) || b.backgroundImage !== 'none' || (parseFloat(b.borderLeftWidth) && !clear(b.borderLeftColor))) break; box = box.parentElement; }
      if (box && box !== document.body && box !== document.documentElement) {
        const b = box.getBoundingClientRect(); const range = document.createRange();
        for (const n of words) { range.selectNodeContents(n); for (const t of range.getClientRects()) if (t.width > 1 && (t.right > b.right + 1.5 || t.left < b.left - 1.5)) out.add(`${name(el)} words run out of ${name(box).split(' "')[0]}`); }
      }
      if (phone && parseFloat(cs.fontSize) < 11) out.add(`${name(el)} is only ${cs.fontSize} high on a phone`);
    }
    if (el.tagName === 'IMG' && el.complete && !el.naturalWidth) out.add(`picture did not load: ${el.getAttribute('src')}`);
    if (el.matches('a, button, input:not([type=hidden]), select, textarea, summary, [role=button], [role=tab]')) {
      const props = el[Object.keys(el).find(k => k.startsWith('__reactProps$'))] || {};
      const acts = Object.keys(props).some(k => /^on[A-Z]/.test(k)) || (el.form && /submit|reset/.test(el.type)) || el.disabled;
      if (el.tagName === 'BUTTON' && !acts) out.add(`${name(el)} does nothing when pressed`);
      if (el.tagName === 'A' && !(el.getAttribute('href') || '').replace(/^#$/, '')) out.add(`${name(el)} is a link to nowhere`);
      if (!(el.innerText || '').trim() && !el.getAttribute('aria-label') && !el.getAttribute('aria-labelledby') && !el.labels?.length && !el.querySelector('img[alt]:not([alt=""]), svg title')) out.add(`${name(el)} has no name for a screen reader`);
      const inline = cs.display === 'inline' || el.closest('p, li, dd, td, label');
      const need = el.matches('button, .btn, input:not([type=checkbox], [type=radio]), select, textarea, summary') ? 44 : 32;      // a button or a box, or a plain link in a list
      if (phone && !inline && !el.matches('[type=checkbox], [type=radio]') && (r.height < need - 0.5 || r.width < Math.min(need, 40))) out.add(`${name(el)} is small for a thumb (${Math.round(r.width)}×${Math.round(r.height)})`);
    }
  }
  return [...out];
}

const started = Date.now(); const faults = new Map(); const errors = new Set(); let done = 0;
const browser = await ({ firefox, webkit }[process.env.BROWSER] ?? chromium).launch(process.env.CHROME ? { channel: process.env.CHROME } : {});
const queue = [...paths];
await Promise.all(Array.from({ length: TOGETHER }, async () => {
  const ctx = await browser.newContext({ reducedMotion: 'reduce', viewport: { width: WIDTHS[0], height: 800 } });
  const page = await ctx.newPage(); let at = '';
  page.on('pageerror', e => errors.add(`${at}: ${e.message.split('\n')[0]}`));
  for (;;) {
    const path = queue.shift(); if (!path) break; at = path;
    await page.setViewportSize({ width: WIDTHS[0], height: 800 });
    await page.goto(base + path, { waitUntil: 'load' });
    await page.evaluate(async () => { await document.fonts.ready; for (const i of document.images) i.loading = 'eager'; await Promise.all([...document.images].map(i => i.complete || new Promise(d => { i.onload = i.onerror = d; }))); });
    if (process.env.SETTLE) await page.waitForTimeout(+process.env.SETTLE);      // a site with its app behind it: what the admin switched on comes after the page
    for (const width of WIDTHS) {
      await page.setViewportSize({ width, height: 800 });
      await page.evaluate(() => new Promise(d => requestAnimationFrame(() => requestAnimationFrame(d))));
      for (const f of await page.evaluate(look)) { const k = `${width}px ${f}`; faults.set(k, [...(faults.get(k) || []), path]); }
    }
    done++;
  }
  await ctx.close();
}));
await browser.close();
for (const [f, where] of [...faults].sort((a, b) => b[1].length - a[1].length)) console.log(`FAULT ${f} — ${where.slice(0, 3).join(' ')}${where.length > 3 ? ` and ${where.length - 3} more pages` : ''}`);
for (const e of errors) console.log(`FAULT script error ${e}`);
console.log(`\n${done} pages at ${[...WIDTHS].sort((a, b) => a - b).join(', ')} px in ${Math.round((Date.now() - started) / 1000)} s: ${faults.size + errors.size} faults`);
process.exit(faults.size + errors.size ? 1 : 0);
